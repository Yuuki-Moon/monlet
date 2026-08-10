"""capture/pairing.py — a BARE hand-typed URL must still end up usable.

Measured 2026-08-10 against the running server, not assumed:

    GET /vnc_lite.html                 -> form with only `pin`
    GET /vnc_lite.html?pin=<correct>   -> the REAL noVNC page (200)

So the server is not re-serving the form after a correct PIN.  The problem
is what the real page then has to work with: with only `?pin=`, the page
resolves

    password  -> undefined   (noVNC then calls prompt() for credentials)
    scale     -> false       (framebuffer renders 1:1)
    view_only -> false       (breaks the viewport-only guarantee)

tests/test_capture_pairing_params.py covers the case where the URL already
carried those params and the form must round-trip them.  This file covers
the case that round-tripping cannot help: there was nothing to carry, so
the SERVER must supply them, because only the server knows the VNC
password and the intended viewport defaults.

Password-shaped values are named CHANGEME* per docs/DECISIONS.md D15.
"""

from __future__ import annotations

import asyncio
from urllib.parse import parse_qs, urlparse

import aiohttp
import pytest

from monlet.capture import web

PIN = "1234"
CHANGEME_PW = "CHANGEME1"


@pytest.fixture(autouse=True)
def _redirect_xdg_dirs(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(tmp_path / "run"))


def _form_fields(html: str) -> dict[str, str]:
    fields = {}
    for chunk in html.split("<input")[1:]:
        chunk = chunk.split(">")[0]
        name = value = None
        if 'name="' in chunk:
            name = chunk.split('name="')[1].split('"')[0]
        if 'value="' in chunk:
            value = chunk.split('value="')[1].split('"')[0]
        if name:
            fields[name] = value or ""
    return fields


def test_bare_url_form_supplies_the_connection_params_itself():
    """A form served for a BARE url must still carry password/scale/
    view_only, because the URL had none to round-trip."""

    async def scenario():
        server = await web.start(
            host="127.0.0.1",
            port=0,
            pin=PIN,
            remember_device=True,
            vnc_password=CHANGEME_PW,
            bridge_port=6080,
        )
        try:
            url = f"http://127.0.0.1:{server.port}/vnc_lite.html"
            async with aiohttp.ClientSession() as session:
                async with session.get(url) as resp:
                    html = await resp.text()

            fields = _form_fields(html)
            assert fields.get("password") == CHANGEME_PW, (
                "bare-url form has no password -- noVNC will prompt() for "
                "credentials, which is invisible on mobile"
            )
            assert fields.get("scale") == "true", (
                "bare-url form has no scale -- framebuffer renders 1:1 "
                "and the user sees a grey screen"
            )
            assert fields.get("view_only") == "true", (
                "bare-url form has no view_only -- breaks the "
                "viewport-only guarantee"
            )
            assert fields.get("port") == "6080"
        finally:
            await web.stop(server)

    asyncio.run(scenario())


def test_submitting_the_bare_url_form_reaches_a_fully_parameterised_page():
    """End to end for the hand-typed path: type bare url, enter pin, and
    the resulting URL must have everything vnc_lite.html needs."""

    async def scenario():
        server = await web.start(
            host="127.0.0.1",
            port=0,
            pin=PIN,
            remember_device=True,
            vnc_password=CHANGEME_PW,
            bridge_port=6080,
        )
        try:
            base = f"http://127.0.0.1:{server.port}/vnc_lite.html"
            async with aiohttp.ClientSession() as session:
                async with session.get(base) as resp:
                    html = await resp.text()

                fields = _form_fields(html)
                fields["pin"] = PIN
                submitted = f"{base}?" + "&".join(
                    f"{k}={v}" for k, v in fields.items() if v
                )

                async with session.get(submitted) as resp:
                    assert resp.status == 200
                    body = await resp.text()
                    assert 'name="pin"' not in body, "got the form again"

            q = parse_qs(urlparse(submitted).query)
            assert q["password"] == [CHANGEME_PW]
            assert q["scale"] == ["true"]
            assert q["view_only"] == ["true"]
        finally:
            await web.stop(server)

    asyncio.run(scenario())


def test_url_supplied_params_win_over_server_defaults():
    """If the URL DID carry params, those must be preserved rather than
    overwritten by the server's defaults."""

    async def scenario():
        server = await web.start(
            host="127.0.0.1",
            port=0,
            pin=PIN,
            remember_device=True,
            vnc_password=CHANGEME_PW,
            bridge_port=6080,
        )
        try:
            url = (
                f"http://127.0.0.1:{server.port}/vnc_lite.html"
                "?port=9999&scale=false"
            )
            async with aiohttp.ClientSession() as session:
                async with session.get(url) as resp:
                    html = await resp.text()

            fields = _form_fields(html)
            assert fields.get("port") == "9999"
            assert fields.get("scale") == "false"
        finally:
            await web.stop(server)

    asyncio.run(scenario())
