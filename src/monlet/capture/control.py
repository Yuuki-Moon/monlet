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

Why a WebSocket and not a plain POST: the same connection stays open
after the size report, which gives the daemon a live "browser is still
here" signal for the reconnect-timeout logic (docs/BRIEF.md §5.7). The
WebSocket closing means the browser tab closed or the tablet went to
sleep, and the daemon needs to know that. That wiring is next session's
work; this module only owns the on-connect size report.

vnc_lite.html is NOT edited yet -- that edit and the first_light.py/
daemon.py rewiring are deliberately deferred to the next session. This
module is fully testable in isolation, and nothing in the current `monlet
on`/`first-light` flow is affected until a caller opts in by passing
on_client_report to capture/web.py start().
"""

from __future__ import annotations

import json
from collections.abc import Callable

from aiohttp import web

from . import pairing


def make_handler(*, pin: str, on_client_report: Callable[[int, int, float], dict]):
    """Build the aiohttp WebSocket handler for GET /control.

    pin: this run's pairing PIN -- reused from the same source
    first_light.run() already generates and passes to capture/web.py and
    capture/pairing.py, so the /control and /vnc_lite.html routes both
    check the same PIN.

    on_client_report(width, height, devicePixelRatio) -> dict: the
    callback that actually creates the virtual monitor (or whatever the
    caller wants to do with the reported size). Its return value is sent
    back to the browser verbatim. If it raises, the exception message is
    sent back as {"ok": false, "error": ...} and the WebSocket is closed
    cleanly.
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
        await ws.send_json(result)
        await ws.close()
        return ws

    return handle_control
