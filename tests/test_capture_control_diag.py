"""capture/control.py — diagnostic messages ({"diag": true, ...}).

Rotation diagnostic: the client sends these on every resize/orientationchange
for live observability. The server logs them and replies with {"ok": true,
"diag": true}, never dispatching them to on_resize (they must not trigger a
destroy+recreate cycle).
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


def test_diag_message_logged_and_acked_no_resize_call():
    resizes = []

    async def scenario():
        server = await web.start(
            host="127.0.0.1",
            port=0,
            pin=PIN,
            remember_device=True,
            on_client_report=lambda w, h, d: {"ok": True},
            on_resize=lambda w, h, d: resizes.append((w, h, d)) or {"ok": True},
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
                        {
                            "diag": True,
                            "reason": "resize",
                            "screenW": 393,
                            "screenH": 852,
                            "innerW": 852,
                            "innerH": 393,
                        }
                    )
                    reply = await ws.receive_json()
                    assert reply == {"ok": True, "diag": True}
            await asyncio.sleep(0.05)
        finally:
            await web.stop(server)

    asyncio.run(scenario())
    assert resizes == [], "diag message must NOT trigger on_resize"


def test_diag_with_resize_fields_still_does_not_resize():
    resizes = []

    async def scenario():
        server = await web.start(
            host="127.0.0.1",
            port=0,
            pin=PIN,
            remember_device=True,
            on_client_report=lambda w, h, d: {"ok": True},
            on_resize=lambda w, h, d: resizes.append((w, h, d)) or {"ok": True},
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
                        {
                            "diag": True,
                            "width": 999,
                            "height": 999,
                            "devicePixelRatio": 9.9,
                        }
                    )
                    reply = await ws.receive_json()
                    assert reply == {"ok": True, "diag": True}
            await asyncio.sleep(0.05)
        finally:
            await web.stop(server)

    asyncio.run(scenario())
    assert resizes == [], "diag with width/height fields must still skip on_resize"


def test_diag_then_resize_still_works():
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

                    await ws.send_json({"diag": True, "orient": "landscape"})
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
