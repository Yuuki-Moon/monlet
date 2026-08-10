"""capture/pairing.py — the PIN form must preserve every connection param.

Found live 2026-08-10: typing the bare URL by hand, then entering the PIN,
gave a grey screen.  Root cause was NOT auth and NOT the bridge race (D32)
-- it was that the PIN entry form submitted only the fields it carried, so
`scale` and `view_only` were dropped from the resulting URL.

vnc_lite.html reads both with a `false` default:
    rfb.scaleViewport = readQueryVariable('scale', false);
    rfb.viewOnly      = readQueryVariable('view_only', false);

Dropping `scale` renders the full framebuffer 1:1 inside a phone-sized div
-- you see the empty top-left corner of the desktop, i.e. a grey screen.
Dropping `view_only` is worse: it silently breaks the project's hard
"viewport only, never sends input back" constraint (AGENTS.md).

So the form must round-trip EVERY param it was given, not just the ones
someone remembered to add a hidden field for.

Password-shaped values are named CHANGEME* per docs/DECISIONS.md D15 --
the privacy-guard plugin blocks anything else that looks like a secret.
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
    """Every <input name=... value=...> in the served form, crudely parsed.

    Deliberately not a real HTML parser -- the form is a fixed string in
    pairing.py, so a dependency-free split is enough here.
    """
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


def _client_query() -> str:
    """The query string assets.client_url() really produces."""
    return f"port=6080&password={CHANGEME_PW}&view_only=true&scale=true"


def test_form_preserves_scale_and_view_only():
    """The params that control viewport behaviour must survive PIN entry."""

    async def scenario():
        server = await web.start(
            host="127.0.0.1", port=0, pin=PIN, remember_device=True
        )
        try:
            url = (
                f"http://127.0.0.1:{server.port}/vnc_lite.html?{_client_query()}"
            )
            async with aiohttp.ClientSession() as session:
                async with session.get(url) as resp:
                    html = await resp.text()

            fields = _form_fields(html)
            assert fields.get("scale") == "true", (
                "scale dropped by the PIN form -- framebuffer renders 1:1 "
                "and the user sees a grey screen"
            )
            assert fields.get("view_only") == "true", (
                "view_only dropped by the PIN form -- breaks the "
                "viewport-only guarantee"
            )
            assert fields.get("port") == "6080"
            assert fields.get("password") == CHANGEME_PW
        finally:
            await web.stop(server)

    asyncio.run(scenario())


def test_submitting_the_form_yields_a_complete_url():
    """End to end: the URL the form produces must carry every param the
    original client URL had, plus the pin."""

    async def scenario():
        server = await web.start(
            host="127.0.0.1", port=0, pin=PIN, remember_device=True
        )
        try:
            base = f"http://127.0.0.1:{server.port}/vnc_lite.html"
            async with aiohttp.ClientSession() as session:
                async with session.get(f"{base}?{_client_query()}") as resp:
                    html = await resp.text()

                fields = _form_fields(html)
                fields["pin"] = PIN  # what the user types
                submitted = f"{base}?" + "&".join(
                    f"{k}={v}" for k, v in fields.items() if v
                )

                async with session.get(submitted) as resp:
                    assert resp.status == 200
                    body = await resp.text()
                    # The real page, not the form again.
                    assert "noVNC" in body or "rfb.js" in body

            q = parse_qs(urlparse(submitted).query)
            assert q["scale"] == ["true"]
            assert q["view_only"] == ["true"]
            assert q["port"] == ["6080"]
        finally:
            await web.stop(server)

    asyncio.run(scenario())


def test_bare_url_with_no_params_still_serves_a_usable_form():
    """No params at all (a truly hand-typed URL) must not crash, and must
    still produce a form the user can submit."""

    async def scenario():
        server = await web.start(
            host="127.0.0.1", port=0, pin=PIN, remember_device=True
        )
        try:
            url = f"http://127.0.0.1:{server.port}/vnc_lite.html"
            async with aiohttp.ClientSession() as session:
                async with session.get(url) as resp:
                    assert resp.status == 200
                    html = await resp.text()
            assert 'name="pin"' in html
        finally:
            await web.stop(server)

    asyncio.run(scenario())
