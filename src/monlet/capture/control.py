"""control — the create-on-connect size-report WebSocket channel (docs/BRIEF.md Sec5.5).

One route, GET /control, that upgrades to a WebSocket. After the browser
successfully authenticates on /vnc_lite.html, it opens this channel and
sends exactly one JSON message reporting its screen size:

  {"width": <int>, "height": <int>, "devicePixelRatio": <float>}

The server validates it, calls the injected on_client_report callback
(which is how the browser's size report reaches first_light.run() without
capture/web.py ever knowing about the display backend), and sends the
callback's return value back to the browser. The browser then proceeds to
connect the real RFB stream.

Why a WebSocket and not a plain POST: the same connection can stay open
after the size report, which gives the daemon a live "browser is still
here" signal for the reconnect-timeout logic (docs/BRIEF.md §5.7). That
signal is opt-in via on_disconnect (see make_handler below) -- built and
tested this session, but first_light.py/daemon.py do not consume it yet.
The WebSocket closing means the browser tab closed or the tablet went to
sleep; turning that into an actual reconnect state machine (tear down
after config.reconnect_timeout, allow a fresh create-on-connect after) is
still a dedicated future session's work.

vnc_lite.html now keeps its end of the socket open too (this session), so
the signal is real end-to-end, not just unit-tested. This module is fully
testable in isolation either way, and nothing in the current `monlet
on`/`first-light` flow is affected until a caller opts in by passing
on_client_report (and optionally on_disconnect) to capture/web.py start().
"""

from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import Callable

from aiohttp import web

from . import pairing


def make_handler(
    *,
    pin: str,
    on_client_report: Callable[[int, int, float], dict],
    on_resize: Callable[[int, int, float], dict] | None = None,
    on_disconnect: Callable[[], None] | None = None,
    bridge_port: int | None = None,
    stream_ready: asyncio.Event | None = None,
    stream_ready_timeout: float = 15.0,
):
    """Build the aiohttp WebSocket handler for GET /control.

    pin: this run's pairing PIN -- reused from the same source
    first_light.run() already generates and passes to capture/web.py and
    capture/pairing.py, so the /control and /vnc_lite.html routes both
    check the same PIN.

    on_client_report(width, height, devicePixelRatio) -> dict: the
    callback that actually creates the virtual monitor (or whatever the
    caller wants to do with the reported size). Its return value is sent
    back to the browser. If it raises, the exception message is sent back
    as {"ok": false, "error": ...} and the WebSocket is closed cleanly.
    bridge_port, when provided (D30), is appended to the reply dict so
    the browser knows where to open its RFB connection after the size
    report -- the bridge port lives in /control's reply rather than the
    printed URL's query string, so the pre-connect URL (with bridge_port
    only as a fallback) works before websockify itself has started.

    stream_ready, when provided (D32), the handler awaits it BEFORE
    sending the reply. This lets first_light.run() finish creating the
    monitor and starting websockify before the browser tries to connect
    -- without this, the browser dials the RFB port before anything is
    listening (first load always needed a manual refresh). When None
    (the default, and every caller before D32), replies immediately as
    before -- zero behaviour change.

    stream_ready_timeout: if stream_ready is provided but never fires
    (e.g. backend.create() hung), reply with an error after this many
    seconds rather than leaving the browser hanging.

    on_resize(width, height, devicePixelRatio) -> dict: optional.
    After the initial report, the socket stays open for subsequent
    size reports — each one means the device rotated. Return value
    is the reply. Malformed message reported as error but does NOT
    close the socket. None = no-op default.
    on_disconnect() -> None: optional, no arguments -- this session's job
    is only to say "the client is gone", not why (clean tab close vs.
    network drop are not distinguished; a future session can add that if
    something actually needs it). When None (the default, and every
    caller before this session), the socket closes immediately after the
    reply, exactly as before -- zero behavior change. When provided, the
    socket is kept open after the reply and on_disconnect() fires exactly
    once when the client closes it (or the connection drops). Never called
    on the error paths above (bad auth, bad JSON, bad schema, callback
    exception) -- those close before this parameter is ever consulted.
    """

    async def handle_control(request: web.Request) -> web.WebSocketResponse:
        ws = web.WebSocketResponse()
        await ws.prepare(request)

        if not pairing.is_authenticated(request, pin):
            await ws.close(code=4001, message=b"authentication required")
            return ws

        try:
            msg = await ws.receive(30.0)
        except ConnectionError:
            return ws

        if msg.type != web.WSMsgType.TEXT:
            await ws.send_json({"ok": False, "error": "expected a JSON text message"})
            await ws.close()
            return ws

        try:
            data = json.loads(msg.data)
        except json.JSONDecodeError:
            await ws.send_json({"ok": False, "error": "message is not valid JSON"})
            await ws.close()
            return ws

        # Validate the schema -- all three fields required, width/height
        # must be positive integers (a screen with zero width does not
        # exist), devicePixelRatio must be positive.
        try:
            cw = data["width"]
            ch = data["height"]
            dpr = data["devicePixelRatio"]
            if not (isinstance(cw, int) and cw > 0):
                raise ValueError("width must be a positive integer")
            if not (isinstance(ch, int) and ch > 0):
                raise ValueError("height must be a positive integer")
            if not (isinstance(dpr, (int, float)) and dpr > 0):
                raise ValueError("devicePixelRatio must be a positive number")
        except (KeyError, ValueError) as exc:
            await ws.send_json({"ok": False, "error": str(exc)})
            await ws.close()
            return ws

        try:
            result = on_client_report(cw, ch, float(dpr))
        except Exception as exc:
            await ws.send_json({"ok": False, "error": str(exc)})
            await ws.close()
            return ws

        if not isinstance(result, dict):
            result = {"ok": True}
        if bridge_port is not None:
            result["bridgePort"] = bridge_port

        if stream_ready is not None:
            # Wait for the bridge to actually start before replying (D32).
            # Without this, the browser dials the RFB port before
            # websockify is listening -- first load always needs a refresh.
            try:
                await asyncio.wait_for(
                    stream_ready.wait(), timeout=stream_ready_timeout
                )
            except TimeoutError:
                await ws.send_json(
                    {"ok": False, "error": "the virtual monitor timed out"}
                )
                await ws.close()
                return ws

        await ws.send_json(result)

        # Keep the socket open if any post-reply callback needs it.
        # on_resize receives subsequent size reports that mean the
        # device rotated; on_disconnect fires when the client leaves.
        if on_resize is None and on_disconnect is None:
            await ws.close()
            return ws

        # Loop on every message the client sends after the initial
        # report. Diagnostic payloads ({"diag": true, ...}) are logged
        # and acknowledged without dispatching to on_resize — the
        # rotation diagnostic uses these.
        async for _msg in ws:
            if _msg.type != web.WSMsgType.TEXT:
                continue

            try:
                data = json.loads(_msg.data)
            except json.JSONDecodeError as exc:
                logging.warning("post-reply bad JSON: %s", exc)
                try:
                    await ws.send_json({"ok": False, "error": str(exc)})
                except ConnectionError:
                    break
                continue

            if data.get("diag"):
                logging.info("diag: %s", json.dumps(data))
                try:
                    await ws.send_json({"ok": True, "diag": True})
                except ConnectionError:
                    break
                continue

            if on_resize is None:
                continue

            try:
                cw = data["width"]
                ch = data["height"]
                dpr = data["devicePixelRatio"]
                if not (isinstance(cw, int) and cw > 0):
                    raise ValueError("width must be a positive integer")
                if not (isinstance(ch, int) and ch > 0):
                    raise ValueError("height must be a positive integer")
                if not (isinstance(dpr, (int, float)) and dpr > 0):
                    raise ValueError("devicePixelRatio must be a positive number")
            except (KeyError, ValueError) as exc:
                logging.warning("post-reply bad schema: %s", exc)
                try:
                    await ws.send_json({"ok": False, "error": str(exc)})
                except ConnectionError:
                    break
                continue

            logging.info("resize report received: %dx%d@dpr=%s", cw, ch, dpr)

            try:
                reply = on_resize(cw, ch, float(dpr))
            except Exception as exc:
                logging.error("on_resize raised: %s", exc, exc_info=True)
                try:
                    await ws.send_json({"ok": False, "error": str(exc)})
                except ConnectionError:
                    break
                continue

            if not isinstance(reply, dict):
                reply = {"ok": True}
            try:
                await ws.send_json(reply)
            except ConnectionError:
                break

        if on_disconnect is not None:
            on_disconnect()
        return ws

    return handle_control
