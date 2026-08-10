"""capture/control.py — on_resize: subsequent size reports over the open socket.

When on_resize is provided the /control WebSocket reads every message after
the first report: valid JSON calls on_resize(cw, ch, dpr), sends the returned
dict back.  Malformed messages are ignored without killing the connection.
on_disconnect still fires on close regardless of how many resizes happened.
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


async def _size_report_then_resize(ws, report, resize):
    """Send the initial report, read reply, send resize, return both replies."""
    await ws.send_json(report)
    first = await ws.receive_json()
    await ws.send_json(resize)
    second = await ws.receive_json()
    return first, second


def test_on_resize_called_with_correct_values():
    resizes = []

    def on_resize(cw, ch, dpr):
        resizes.append((cw, ch, dpr))
        return {"ok": True}

    async def scenario():
        server = await web.start(
            host="127.0.0.1",
            port=0,
            pin=PIN,
            remember_device=True,
            on_client_report=lambda w, h, d: {"ok": True},
            on_resize=on_resize,
        )
        try:
            url = f"http://127.0.0.1:{server.port}/control?pin={PIN}"
            async with aiohttp.ClientSession() as session:
                async with session.ws_connect(url) as ws:
                    _, second = await _size_report_then_resize(
                        ws,
                        {"width": 1280, "height": 800, "devicePixelRatio": 2.0},
                        {"width": 800, "height": 1280, "devicePixelRatio": 2.0},
                    )
                    assert second == {"ok": True}
            await asyncio.sleep(0.05)
        finally:
            await web.stop(server)

    asyncio.run(scenario())
    assert resizes == [(800, 1280, 2.0)]


def test_on_resize_reply_reflects_the_callback_return_value():
    async def scenario():
        server = await web.start(
            host="127.0.0.1",
            port=0,
            pin=PIN,
            remember_device=True,
            on_client_report=lambda w, h, d: {"ok": True},
            on_resize=lambda w, h, d: {"width": w, "height": h},
        )
        try:
            url = f"http://127.0.0.1:{server.port}/control?pin={PIN}"
            async with aiohttp.ClientSession() as session:
                async with session.ws_connect(url) as ws:
                    _, second = await _size_report_then_resize(
                        ws,
                        {"width": 1920, "height": 1080, "devicePixelRatio": 1.0},
                        {"width": 1080, "height": 1920, "devicePixelRatio": 3.0},
                    )
                    assert second == {"width": 1080, "height": 1920}
        finally:
            await web.stop(server)

    asyncio.run(scenario())


def test_malformed_subsequent_message_is_ignored_socket_stays_open():
    resizes = []

    def on_resize(cw, ch, dpr):
        resizes.append((cw, ch, dpr))
        return {"ok": True}

    async def scenario():
        server = await web.start(
            host="127.0.0.1",
            port=0,
            pin=PIN,
            remember_device=True,
            on_client_report=lambda w, h, d: {"ok": True},
            on_resize=on_resize,
        )
        try:
            url = f"http://127.0.0.1:{server.port}/control?pin={PIN}"
            async with aiohttp.ClientSession() as session:
                async with session.ws_connect(url) as ws:
                    await ws.send_json(
                        {"width": 1280, "height": 800, "devicePixelRatio": 2.0}
                    )
                    await ws.receive_json()

                    # Not JSON — must not kill the socket.
                    # The server reports the error, then the socket
                    # stays open.
                    await ws.send_str("not json")
                    await asyncio.sleep(0.05)

                    # Consume the error reply for the bad message.
                    err = await ws.receive_json()
                    assert err["ok"] is False

                    # A valid resize right after should still work.
                    await ws.send_json(
                        {"width": 800, "height": 1280, "devicePixelRatio": 2.0}
                    )
                    reply = await ws.receive_json()
                    assert reply == {"ok": True}
            await asyncio.sleep(0.05)
        finally:
            await web.stop(server)

    asyncio.run(scenario())
    assert resizes == [(800, 1280, 2.0)]


def test_on_disconnect_fires_after_resize_messages():
    disconnects = []
    resizes = []

    def on_resize(cw, ch, dpr):
        resizes.append((cw, ch, dpr))
        return {"ok": True}

    async def scenario():
        server = await web.start(
            host="127.0.0.1",
            port=0,
            pin=PIN,
            remember_device=True,
            on_client_report=lambda w, h, d: {"ok": True},
            on_resize=on_resize,
            on_disconnect=lambda: disconnects.append(1),
        )
        try:
            url = f"http://127.0.0.1:{server.port}/control?pin={PIN}"
            async with aiohttp.ClientSession() as session:
                async with session.ws_connect(url) as ws:
                    await ws.send_json(
                        {"width": 1280, "height": 800, "devicePixelRatio": 2.0}
                    )
                    await ws.receive_json()
                    await ws.send_json(
                        {"width": 800, "height": 1280, "devicePixelRatio": 2.0}
                    )
                    await ws.receive_json()
            await asyncio.sleep(0.05)
        finally:
            await web.stop(server)

    asyncio.run(scenario())
    assert resizes == [(800, 1280, 2.0)]
    assert disconnects == [1]


def test_callback_exception_reported_as_error():
    async def scenario():
        server = await web.start(
            host="127.0.0.1",
            port=0,
            pin=PIN,
            remember_device=True,
            on_client_report=lambda w, h, d: {"ok": True},
            on_resize=lambda w, h, d: (_ for _ in ()).throw(
                RuntimeError("resize failed for a reason")
            ),
        )
        try:
            url = f"http://127.0.0.1:{server.port}/control?pin={PIN}"
            async with aiohttp.ClientSession() as session:
                async with session.ws_connect(url) as ws:
                    _, second = await _size_report_then_resize(
                        ws,
                        {"width": 1280, "height": 800, "devicePixelRatio": 2.0},
                        {"width": 800, "height": 1280, "devicePixelRatio": 2.0},
                    )
                    assert second["ok"] is False
                    assert "resize failed" in second["error"]
        finally:
            await web.stop(server)

    asyncio.run(scenario())


def test_missing_dimension_reported_as_error():
    async def scenario():
        server = await web.start(
            host="127.0.0.1",
            port=0,
            pin=PIN,
            remember_device=True,
            on_client_report=lambda w, h, d: {"ok": True},
            on_resize=lambda w, h, d: {"ok": True},
        )
        try:
            url = f"http://127.0.0.1:{server.port}/control?pin={PIN}"
            async with aiohttp.ClientSession() as session:
                async with session.ws_connect(url) as ws:
                    await ws.send_json(
                        {"width": 1280, "height": 800, "devicePixelRatio": 2.0}
                    )
                    await ws.receive_json()

                    await ws.send_json({"height": 1280, "devicePixelRatio": 2.0})
                    reply = await ws.receive_json()
                    assert reply["ok"] is False
                    assert "width" in reply["error"]
        finally:
            await web.stop(server)

    asyncio.run(scenario())


def test_multiple_consecutive_resizes_all_land():
    resizes = []

    def on_resize(cw, ch, dpr):
        resizes.append((cw, ch, dpr))
        return {"ok": True}

    async def scenario():
        server = await web.start(
            host="127.0.0.1",
            port=0,
            pin=PIN,
            remember_device=True,
            on_client_report=lambda w, h, d: {"ok": True},
            on_resize=on_resize,
        )
        try:
            url = f"http://127.0.0.1:{server.port}/control?pin={PIN}"
            async with aiohttp.ClientSession() as session:
                async with session.ws_connect(url) as ws:
                    await ws.send_json(
                        {"width": 1920, "height": 1080, "devicePixelRatio": 1.0}
                    )
                    await ws.receive_json()

                    for w, h in [(1080, 1920), (1920, 1080), (1280, 720)]:
                        await ws.send_json(
                            {"width": w, "height": h, "devicePixelRatio": 1.0}
                        )
                        await ws.receive_json()
            await asyncio.sleep(0.05)
        finally:
            await web.stop(server)

    asyncio.run(scenario())
    assert len(resizes) == 3
