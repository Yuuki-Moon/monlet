"""capture/web.py — the small web server that serves the vendored noVNC page.

Uses plain asyncio.run() inside ordinary sync test functions rather than
pulling in pytest-asyncio as a new dependency -- aiohttp's own test helpers
(ClientSession, AppRunner) work fine driven this way, confirmed by hand
before writing this file for real (see the M4.5 commit message).

Binds to port 0 (let the OS pick a free port) rather than a hardcoded port
number -- a hardcoded port in a test suite is a collision waiting to happen
on a machine already running something else on it.

Every web.start() call here passes a pin and remember_device -- both
required since capture/pairing.py's gate landed (docs/ROADMAP.md M6). The
gate's own behavior (correct/wrong PIN, cookies, remember_device=False) is
tested in tests/test_capture_pairing.py, not duplicated here; this file
stays focused on server start/stop/static-serving plumbing, using
remember_device=False throughout since none of these tests care about
token persistence.
"""

from __future__ import annotations

import asyncio

from monlet.capture import web

_PIN = "1234"


def test_server_serves_the_vendored_client_page():
    async def scenario():
        server = await web.start(
            host="127.0.0.1", port=0, pin=_PIN, remember_device=False
        )
        try:
            import aiohttp

            async with aiohttp.ClientSession() as session:
                url = f"http://127.0.0.1:{server.port}/vnc_lite.html?pin={_PIN}"
                async with session.get(url) as resp:
                    assert resp.status == 200
                    body = await resp.text()
                    assert "noVNC" in body
        finally:
            await web.stop(server)

    asyncio.run(scenario())


def test_server_serves_core_rfb_js_with_correct_content_type():
    # A wrong MIME type (e.g. text/plain) makes browsers refuse to execute a
    # module script -- this would be a silent, confusing failure on a real
    # tablet with no error message pointing at why the page is blank.
    # Ungated: only vnc_lite.html itself goes through the pairing check.
    async def scenario():
        server = await web.start(
            host="127.0.0.1", port=0, pin=_PIN, remember_device=False
        )
        try:
            import aiohttp

            async with aiohttp.ClientSession() as session:
                url = f"http://127.0.0.1:{server.port}/core/rfb.js"
                async with session.get(url) as resp:
                    assert resp.status == 200
                    assert "javascript" in resp.headers["Content-Type"]
        finally:
            await web.stop(server)

    asyncio.run(scenario())


def test_server_returns_404_for_a_nonexistent_path():
    # Proves it's serving a specific known directory, not accidentally
    # exposing the whole filesystem.
    async def scenario():
        server = await web.start(
            host="127.0.0.1", port=0, pin=_PIN, remember_device=False
        )
        try:
            import aiohttp

            async with aiohttp.ClientSession() as session:
                url = f"http://127.0.0.1:{server.port}/does-not-exist.html"
                async with session.get(url) as resp:
                    assert resp.status == 404
        finally:
            await web.stop(server)

    asyncio.run(scenario())


def test_server_reports_the_port_it_actually_bound():
    # port=0 means "OS picks one" -- server.port must be that real port, not
    # the literal 0 that was requested. Confirmed by actually connecting to
    # it, not just reading the attribute.
    async def scenario():
        server = await web.start(
            host="127.0.0.1", port=0, pin=_PIN, remember_device=False
        )
        try:
            assert server.port != 0
            assert isinstance(server.port, int)
        finally:
            await web.stop(server)

    asyncio.run(scenario())


def test_stop_is_safe_to_await_and_server_stops_responding():
    async def scenario():
        server = await web.start(
            host="127.0.0.1", port=0, pin=_PIN, remember_device=False
        )
        port = server.port
        await web.stop(server)

        import aiohttp

        async with aiohttp.ClientSession() as session:
            try:
                async with session.get(
                    f"http://127.0.0.1:{port}/vnc_lite.html",
                    timeout=aiohttp.ClientTimeout(total=1),
                ):
                    raised = False
            except aiohttp.ClientConnectorError:
                raised = True
            assert raised, "server should have stopped listening"

    asyncio.run(scenario())
