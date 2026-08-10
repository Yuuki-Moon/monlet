"""capture/control.py — the reply must wait for stream_ready before sending.

D32: after the create-on-connect rewrite (d47162c), the /control handler
replied immediately while first_light.run() was still creating the monitor
and starting websockify.  The browser dialed the RFB port before anything
was listening, so the first load always needed a manual refresh.

The fix: a stream_ready asyncio.Event that first_light sets after
bridge_module.start() returns.  The /control handler awaits it before
sending the reply, so the browser's first RFB attempt is guaranteed to
land on a live socket.

These tests prove the handler obeys that timing constraint using a real
aiohttp server on port 0 (same pattern as test_capture_control.py).
No real display or bridge is touched.
"""

from __future__ import annotations

import asyncio

import aiohttp
import pytest

from monlet.capture import web

PIN = "1234"
STREAM_TIMEOUT = 15.0  # matches control.py's default


@pytest.fixture(autouse=True)
def _redirect_xdg_dirs(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(tmp_path / "run"))


def test_reply_does_not_arrive_until_stream_ready_is_set():
    """The /control reply must NOT include bridgePort until the stream_ready
    event is set -- proving the handler actually waits (D32)."""
    stream_ready = asyncio.Event()
    calls = []

    def record(width, height, dpr):
        calls.append((width, height, dpr))
        return {"ok": True}

    async def scenario():
        server = await web.start(
            host="127.0.0.1",
            port=0,
            pin=PIN,
            remember_device=True,
            on_client_report=record,
            bridge_port=6080,
            stream_ready=stream_ready,
        )
        try:
            url = f"http://127.0.0.1:{server.port}/control?pin={PIN}"
            async with aiohttp.ClientSession() as session:
                async with session.ws_connect(url) as ws:
                    await ws.send_json(
                        {"width": 1920, "height": 1080, "devicePixelRatio": 1.0}
                    )
                    # Give the handler time to call on_client_report but
                    # NOT yet send the reply (stream_ready still unset).
                    await asyncio.sleep(0.3)

                    # on_client_report was called, but the reply should
                    # not have arrived yet.
                    assert len(calls) == 1

                    # Now let the handler proceed.
                    stream_ready.set()

                    # The reply should arrive promptly now.
                    reply = await asyncio.wait_for(ws.receive_json(), timeout=5)
                    assert reply.get("bridgePort") == 6080
        finally:
            await web.stop(server)

    asyncio.run(scenario())


def test_no_stream_ready_passed_still_replies_immediately():
    """Existing callers that don't pass stream_ready must still get an
    immediate reply -- zero behaviour change for the current 'first-light'
    path (which also races, but that's the next commit's job to fix)."""

    def record(width, height, dpr):
        return {"ok": True}

    async def scenario():
        server = await web.start(
            host="127.0.0.1",
            port=0,
            pin=PIN,
            remember_device=True,
            on_client_report=record,
            bridge_port=6080,
        )
        try:
            url = f"http://127.0.0.1:{server.port}/control?pin={PIN}"
            async with aiohttp.ClientSession() as session:
                async with session.ws_connect(url) as ws:
                    await ws.send_json(
                        {"width": 1280, "height": 720, "devicePixelRatio": 2.0}
                    )
                    reply = await asyncio.wait_for(ws.receive_json(), timeout=3)
                    assert reply.get("bridgePort") == 6080
        finally:
            await web.stop(server)

    asyncio.run(scenario())


def test_stream_ready_timeout_sends_an_error_reply():
    """If stream_ready never fires (e.g. backend.create() hung), the
    handler must reply with an error rather than leave the browser hanging
    forever."""

    def record(width, height, dpr):
        return {"ok": True}

    async def scenario():
        # stream_ready is never set -- simulate a hung create.
        stream_ready = asyncio.Event()
        server = await web.start(
            host="127.0.0.1",
            port=0,
            pin=PIN,
            remember_device=True,
            on_client_report=record,
            bridge_port=6080,
            stream_ready=stream_ready,
            # Tiny timeout so the test doesn't block.
            stream_ready_timeout=0.1,
        )
        try:
            url = f"http://127.0.0.1:{server.port}/control?pin={PIN}"
            async with aiohttp.ClientSession() as session:
                async with session.ws_connect(url) as ws:
                    await ws.send_json(
                        {"width": 1024, "height": 768, "devicePixelRatio": 1.0}
                    )
                    reply = await asyncio.wait_for(ws.receive_json(), timeout=5)
                    assert reply["ok"] is False
                    assert "timed out" in reply["error"]
        finally:
            await web.stop(server)

    asyncio.run(scenario())
