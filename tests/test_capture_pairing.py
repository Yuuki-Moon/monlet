"""capture/pairing.py — the PIN/cookie gate in front of vnc_lite.html.

This is the piece that makes auth.py's PIN and device-token primitives
actually mean something (docs/ROADMAP.md M6): the QR code and the PIN
display from earlier M6 sessions were cosmetic until this landed. Every
test here drives a REAL aiohttp server bound to port 0 (same pattern as
test_capture_web.py) rather than calling the handler function directly --
cookies and query params are HTTP concepts, so this is the only way to
prove the wiring actually works over a real request/response cycle.

Every XDG path is redirected into tmp_path (same pattern as test_auth.py)
so auth.store_token()/load_token() never touch a real home directory.
"""

from __future__ import annotations

import asyncio

import aiohttp
import pytest

from monlet import auth
from monlet.capture import web

PIN = "1234"


@pytest.fixture(autouse=True)
def redirect_xdg_dirs(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(tmp_path / "run"))


async def _get(url, *, cookies=None):
    async with aiohttp.ClientSession(cookies=cookies) as session:
        async with session.get(url) as resp:
            return resp.status, await resp.text(), resp.cookies


def test_correct_pin_admits_and_sets_a_device_token_cookie():
    async def scenario():
        server = await web.start(
            host="127.0.0.1", port=0, pin=PIN, remember_device=True
        )
        try:
            url = f"http://127.0.0.1:{server.port}/vnc_lite.html?pin={PIN}"
            status, body, cookies = await _get(url)
            assert status == 200
            assert "noVNC" in body
            assert "monlet_device_token" in cookies
            # The token was actually stored, not just handed to the browser.
            assert auth.load_token() == cookies["monlet_device_token"].value
        finally:
            await web.stop(server)

    asyncio.run(scenario())


def test_wrong_pin_serves_the_entry_form_not_the_real_page():
    async def scenario():
        server = await web.start(
            host="127.0.0.1", port=0, pin=PIN, remember_device=True
        )
        try:
            url = f"http://127.0.0.1:{server.port}/vnc_lite.html?pin=9999"
            status, body, cookies = await _get(url)
            assert status == 200  # a page, not an HTTP error -- just not THE page
            assert "noVNC" not in body
            assert "monlet_device_token" not in cookies
        finally:
            await web.stop(server)

    asyncio.run(scenario())


def test_no_pin_and_no_cookie_serves_the_entry_form():
    # The manual-URL-entry path (docs/BRIEF.md Sec5.6): "Manual URL entry
    # prompts for the PIN."
    async def scenario():
        server = await web.start(
            host="127.0.0.1", port=0, pin=PIN, remember_device=True
        )
        try:
            url = f"http://127.0.0.1:{server.port}/vnc_lite.html"
            status, body, _cookies = await _get(url)
            assert status == 200
            assert "noVNC" not in body
            # A real, usable form -- not just an error string.
            assert "<form" in body.lower()
        finally:
            await web.stop(server)

    asyncio.run(scenario())


def test_existing_valid_cookie_admits_with_no_pin_needed():
    # The remembered-device path (docs/BRIEF.md Sec5.6): "the client is
    # admitted immediately -- no PIN prompt, no QR."
    async def scenario():
        server = await web.start(
            host="127.0.0.1", port=0, pin=PIN, remember_device=True
        )
        try:
            pair_url = f"http://127.0.0.1:{server.port}/vnc_lite.html?pin={PIN}"
            _status, _body, cookies = await _get(pair_url)
            token = cookies["monlet_device_token"].value

            # A second, separate "visit" presenting only the cookie, no PIN.
            plain_url = f"http://127.0.0.1:{server.port}/vnc_lite.html"
            status, body, _cookies = await _get(
                plain_url, cookies={"monlet_device_token": token}
            )
            assert status == 200
            assert "noVNC" in body
        finally:
            await web.stop(server)

    asyncio.run(scenario())


def test_correct_pin_does_not_set_a_cookie_when_remember_device_is_off():
    async def scenario():
        server = await web.start(
            host="127.0.0.1", port=0, pin=PIN, remember_device=False
        )
        try:
            url = f"http://127.0.0.1:{server.port}/vnc_lite.html?pin={PIN}"
            status, body, cookies = await _get(url)
            assert status == 200
            assert "noVNC" in body  # PIN still admits...
            assert "monlet_device_token" not in cookies  # ...just isn't remembered
            assert auth.load_token() is None
        finally:
            await web.stop(server)

    asyncio.run(scenario())
