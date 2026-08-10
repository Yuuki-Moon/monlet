"""capture/control.py — the create-on-connect size-report WebSocket channel.

Auth and happy-path tests: unauthenticated rejection, PIN-based entry, cookie-
based entry, and callback-reply round-tripping. Error-path tests
(malformed JSON, missing fields, callback explosions) are in
test_capture_control_errors.py, split out to keep both under the 200-line cap.

Real aiohttp server on port 0 drives every test (same pattern as
test_capture_pairing.py). XDG dirs redirected into tmp_path so
auth.store_token()/load_token() never touch a real home directory.
"""

from __future__ import annotations

import asyncio

import aiohttp
import pytest

from monlet.capture import web

PIN = "1234"


@pytest.fixture(autouse=True)
def _redirect_xdg_dirs(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(tmp_path / "run"))


async def _start_and_get_ws(*, pin, on_client_report, bridge_port=None):
    server = await web.start(
        host="127.0.0.1",
        port=0,
        pin=pin,
        remember_device=True,
        on_client_report=on_client_report,
        bridge_port=bridge_port,
    )
    url = f"http://127.0.0.1:{server.port}/control?pin={pin}"
    return server, url


def test_unauthenticated_request_closes_the_web_socket_without_calling_the_callback():
    called = False

    async def scenario():
        server = await web.start(
            host="127.0.0.1",
            port=0,
            pin=PIN,
            remember_device=True,
            on_client_report=lambda w, h, d: setattr(scenario, "called", True),
        )
        try:
            url = f"http://127.0.0.1:{server.port}/control"
            async with aiohttp.ClientSession() as session:
                async with session.ws_connect(url) as ws:
                    msg = await ws.receive()
                    assert msg.type in (
                        aiohttp.WSMsgType.CLOSE,
                        aiohttp.WSMsgType.CLOSED,
                    )
        finally:
            await web.stop(server)

    asyncio.run(scenario())
    assert not called


def test_valid_pin_calls_on_client_report_with_correct_values():
    calls = []

    def record(width, height, device_pixel_ratio):
        calls.append((width, height, device_pixel_ratio))
        return {"ok": True}

    async def scenario():
        server, url = await _start_and_get_ws(pin=PIN, on_client_report=record)
        try:
            async with aiohttp.ClientSession() as session:
                async with session.ws_connect(url) as ws:
                    await ws.send_json(
                        {
                            "width": 1280,
                            "height": 800,
                            "devicePixelRatio": 2.0,
                        }
                    )
                    reply = await ws.receive_json()
                    assert reply == {"ok": True}
        finally:
            await web.stop(server)

    asyncio.run(scenario())

    assert len(calls) == 1
    assert calls[0] == (1280, 800, 2.0)


def test_callback_reply_is_sent_back_to_client_verbatim():
    async def scenario():
        def cb(w, h, d):
            return {"created": True, "resolution": f"{w}x{h}"}

        server, url = await _start_and_get_ws(pin=PIN, on_client_report=cb)
        try:
            async with aiohttp.ClientSession() as session:
                async with session.ws_connect(url) as ws:
                    await ws.send_json(
                        {
                            "width": 1920,
                            "height": 1080,
                            "devicePixelRatio": 1.0,
                        }
                    )
                    reply = await ws.receive_json()
                    assert reply == {"created": True, "resolution": "1920x1080"}
        finally:
            await web.stop(server)

    asyncio.run(scenario())


def test_existing_token_cookie_admits_without_a_pin():
    calls = []

    def record(width, height, device_pixel_ratio):
        calls.append((width, height, device_pixel_ratio))
        return {"ok": True}

    async def scenario():
        server = await web.start(
            host="127.0.0.1",
            port=0,
            pin=PIN,
            remember_device=True,
            on_client_report=record,
        )
        try:
            # Pair first via /vnc_lite.html to get a token cookie.
            pair_url = f"http://127.0.0.1:{server.port}/vnc_lite.html?pin={PIN}"
            async with aiohttp.ClientSession() as session:
                async with session.get(pair_url) as resp:
                    cookies = resp.cookies

            # Now /control with only the cookie, no pin= query param.
            ctrl_url = f"http://127.0.0.1:{server.port}/control"
            async with aiohttp.ClientSession(cookies=cookies) as session:
                async with session.ws_connect(ctrl_url) as ws:
                    await ws.send_json(
                        {
                            "width": 1024,
                            "height": 768,
                            "devicePixelRatio": 1.5,
                        }
                    )
                    reply = await ws.receive_json()
                    assert reply == {"ok": True}
        finally:
            await web.stop(server)

    asyncio.run(scenario())

    assert len(calls) == 1
    assert calls[0] == (1024, 768, 1.5)


def test_bridge_port_appears_in_the_reply_when_provided():
    async def scenario():
        def cb(w, h, d):
            return {"ok": True}

        server, url = await _start_and_get_ws(
            pin=PIN, on_client_report=cb, bridge_port=6080
        )
        try:
            async with aiohttp.ClientSession() as session:
                async with session.ws_connect(url) as ws:
                    await ws.send_json(
                        {
                            "width": 1920,
                            "height": 1080,
                            "devicePixelRatio": 1.0,
                        }
                    )
                    reply = await ws.receive_json()
                    assert reply == {"ok": True, "bridgePort": 6080}
        finally:
            await web.stop(server)

    asyncio.run(scenario())
