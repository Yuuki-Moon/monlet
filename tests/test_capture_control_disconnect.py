"""capture/control.py — the disconnect signal (opt-in on_disconnect).

Split out from test_capture_control.py/_errors.py (already 165/147 lines,
no room under the 200-line cap). Covers the new keep-open behaviour: when
on_disconnect is provided, the /control WebSocket stays open after the
size-report reply and on_disconnect() fires exactly once when the client
closes it. When on_disconnect is NOT provided, behaviour must be byte-for-
byte the old one (socket closes right after the reply) — that's the
regression guard for every existing caller.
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


def test_on_disconnect_fires_once_when_client_closes_after_report():
    disconnects = []

    async def scenario():
        server = await web.start(
            host="127.0.0.1",
            port=0,
            pin=PIN,
            remember_device=True,
            on_client_report=lambda w, h, d: {"ok": True},
            on_disconnect=lambda: disconnects.append(1),
        )
        try:
            url = f"http://127.0.0.1:{server.port}/control?pin={PIN}"
            async with aiohttp.ClientSession() as session:
                async with session.ws_connect(url) as ws:
                    await ws.send_json(
                        {"width": 1280, "height": 800, "devicePixelRatio": 2.0}
                    )
                    reply = await ws.receive_json()
                    assert reply == {"ok": True}
                    # Client closes here (context manager exit) instead of
                    # the server closing it immediately, unlike the old
                    # behaviour tested in test_capture_control.py.
            # Give the server's handler a moment to observe the close and
            # call on_disconnect() before the test asserts on it.
            await asyncio.sleep(0.05)
        finally:
            await web.stop(server)

    asyncio.run(scenario())

    assert disconnects == [1]


def test_on_disconnect_not_called_when_not_provided():
    """Regression guard: omitting on_disconnect must behave exactly like
    before this change — server closes right after the reply, and there is
    no on_disconnect to call in the first place, so nothing can leak."""

    async def scenario():
        server = await web.start(
            host="127.0.0.1",
            port=0,
            pin=PIN,
            remember_device=True,
            on_client_report=lambda w, h, d: {"ok": True},
        )
        try:
            url = f"http://127.0.0.1:{server.port}/control?pin={PIN}"
            async with aiohttp.ClientSession() as session:
                async with session.ws_connect(url) as ws:
                    await ws.send_json(
                        {"width": 1280, "height": 800, "devicePixelRatio": 2.0}
                    )
                    reply = await ws.receive_json()
                    assert reply == {"ok": True}
                    # Server should already be closing its end now.
                    msg = await ws.receive()
                    assert msg.type in (
                        aiohttp.WSMsgType.CLOSE,
                        aiohttp.WSMsgType.CLOSED,
                    )
        finally:
            await web.stop(server)

    asyncio.run(scenario())


def test_on_disconnect_not_called_on_unauthenticated_request():
    disconnects = []

    async def scenario():
        server = await web.start(
            host="127.0.0.1",
            port=0,
            pin=PIN,
            remember_device=True,
            on_client_report=lambda w, h, d: {"ok": True},
            on_disconnect=lambda: disconnects.append(1),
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
    assert disconnects == []


def test_on_disconnect_not_called_on_malformed_json():
    disconnects = []

    async def scenario():
        server = await web.start(
            host="127.0.0.1",
            port=0,
            pin=PIN,
            remember_device=True,
            on_client_report=lambda w, h, d: {"ok": True},
            on_disconnect=lambda: disconnects.append(1),
        )
        try:
            url = f"http://127.0.0.1:{server.port}/control?pin={PIN}"
            async with aiohttp.ClientSession() as session:
                async with session.ws_connect(url) as ws:
                    await ws.send_str("this is not json")
                    reply = await ws.receive_json()
                    assert reply["ok"] is False
        finally:
            await web.stop(server)

    asyncio.run(scenario())
    assert disconnects == []
