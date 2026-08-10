"""capture/control.py — error-path tests for the create-on-connect channel.

Malformed JSON, wrong message schema, and callback explosions — the server
must never crash and the callback must never fire on bad input. Auth tests
(test_capture_control.py) and these are separate files to stay under the
project's 200-line cap.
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


async def _start_and_get_ws(*, pin, on_client_report):
    server = await web.start(
        host="127.0.0.1",
        port=0,
        pin=pin,
        remember_device=True,
        on_client_report=on_client_report,
    )
    url = f"http://127.0.0.1:{server.port}/control?pin={pin}"
    return server, url


def test_malformed_json_sends_error_and_does_not_call_callback():
    calls = []

    async def scenario():
        server, url = await _start_and_get_ws(
            pin=PIN,
            on_client_report=lambda w, h, d: calls.append(1),
        )
        try:
            async with aiohttp.ClientSession() as session:
                async with session.ws_connect(url) as ws:
                    await ws.send_str("this is not json")
                    reply = await ws.receive_json()
                    assert reply["ok"] is False
                    assert "error" in reply
        finally:
            await web.stop(server)

    asyncio.run(scenario())
    assert len(calls) == 0


def test_missing_field_sends_error_and_does_not_call_callback():
    calls = []

    async def scenario():
        server, url = await _start_and_get_ws(
            pin=PIN,
            on_client_report=lambda w, h, d: calls.append(1),
        )
        try:
            async with aiohttp.ClientSession() as session:
                async with session.ws_connect(url) as ws:
                    await ws.send_json({"width": 1280, "height": 800})
                    reply = await ws.receive_json()
                    assert reply["ok"] is False
        finally:
            await web.stop(server)

    asyncio.run(scenario())
    assert len(calls) == 0


def test_negative_width_sends_error_and_does_not_call_callback():
    calls = []

    async def scenario():
        server, url = await _start_and_get_ws(
            pin=PIN,
            on_client_report=lambda w, h, d: calls.append(1),
        )
        try:
            async with aiohttp.ClientSession() as session:
                async with session.ws_connect(url) as ws:
                    await ws.send_json(
                        {
                            "width": -100,
                            "height": 800,
                            "devicePixelRatio": 1.0,
                        }
                    )
                    reply = await ws.receive_json()
                    assert reply["ok"] is False
        finally:
            await web.stop(server)

    asyncio.run(scenario())
    assert len(calls) == 0


def test_callback_raising_does_not_crash_the_server():
    def explode(w, h, d):
        raise RuntimeError("simulated failure inside callback")

    async def scenario():
        server, url = await _start_and_get_ws(
            pin=PIN,
            on_client_report=explode,
        )
        try:
            async with aiohttp.ClientSession() as session:
                # First connection: hit the exploding callback.
                async with session.ws_connect(url) as ws:
                    await ws.send_json(
                        {
                            "width": 640,
                            "height": 480,
                            "devicePixelRatio": 1.0,
                        }
                    )
                    reply = await ws.receive_json()
                    assert reply["ok"] is False
                    assert "simulated failure" in reply["error"]
                # Second connection: server is still alive.
                async with session.ws_connect(url) as ws:
                    await ws.send_json(
                        {
                            "width": 640,
                            "height": 480,
                            "devicePixelRatio": 1.0,
                        }
                    )
                    reply2 = await ws.receive_json()
                    assert reply2["ok"] is False
                    assert "simulated failure" in reply2["error"]
        finally:
            await web.stop(server)

    asyncio.run(scenario())
