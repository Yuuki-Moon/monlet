"""first_light — the create-on-connect orchestrator (M6, formerly M4.5).

Eager creation (M4.5/M5) is gone. `run()` now waits for a browser to
report its screen size over /control (capture/control.py) BEFORE calling
backend.create() -- the virtual monitor is sized to the tablet's actual
screen via sizing.py, not created at a fixed fallback resolution.

ORDER MATTERS, mirrors kde_wayland.py's safety rule:
  1. Backend availability check -- before touching ANYTHING.
  2. D7 warning (raw VNC port).
  3. Generate PIN -- before web server starts.
  4. Start web server (including /control with injected callback).
  5. Wait for client report OR stop_event OR connect_timeout (D31).
  6. If client reports: sizing.py → backend.create() → bridge →
     await stop_event. If stop_event first: return immediately.
  7. ALWAYS tear down in reverse: bridge, then backend, then web server.

Helpers (lan_ip, generate_password, announce) live in
first_light_helpers.py to keep this file under the 200-line cap.
"""

from __future__ import annotations

import asyncio

from . import auth, sizing
from .capture import assets
from .capture import web as web_module
from .display.base import DisplayBackend
from .first_light_helpers import (
    announce,
    generate_password,  # noqa: F401 — re-exported for first_light_cli.py
    lan_ip,
    make_resize_handler,
)
from .messages import d7_warning
from .runner import Runner


class FirstLightError(Exception):
    """Raised when First Light cannot start at all. Never raised mid-run."""


async def run(
    *,
    backend: DisplayBackend,
    runner: Runner,
    bridge_module,
    width: int,
    height: int,
    web_port: int,
    bridge_port: int,
    vnc_port: int,
    CHANGEME_password: str,
    stop_event: asyncio.Event,
    remember_device: bool,
    connect_timeout: int = 300,
    on_ready=None,
    _on_server_ready=None,
) -> None:
    """Run First Light until stop_event is set, or until no client connects.

    Creates the virtual monitor ONLY after a browser reports its screen size
    over the /control WebSocket (docs/BRIEF.md §5.5 — create-on-connect).
    If no client connects before connect_timeout seconds, the function
    returns cleanly without ever calling backend.create().

    width/height are the fallback resolution, used only when a client does
    report and sizing.target_resolution() needs a default (the actual
    sizing math lives in sizing.py, not here). The function itself never
    creates a monitor at the fallback resolution — it either sizes to the
    client's report or exits before touching the display at all.

    bridge_module is capture.bridge in real use, and a fake in tests (see
    tests/test_first_light_run.py) -- injected rather than imported
    directly so the ordering can be tested without spawning a real
    websockify.

    stop_event is injected rather than this function wiring its own SIGINT
    handler, so tests can simulate "Ctrl+C already happened" by pre-setting
    it. The real signal handler lives in cli.py's first-light path; the
    daemon (M5, daemon.py) sets it when an `off` command arrives over IPC.

    remember_device: whether a successful PIN pairing should mint a durable
    device token (docs/BRIEF.md Sec5.6) -- required, no default, same as
    CHANGEME_password. Callers pass config.load().remember_device.

    connect_timeout: seconds to wait for a client to report its screen size
    before giving up (docs/BRIEF.md §5.7). Default matches config.py's
    connect_timeout. Callers (daemon_cli.py, first_light_cli.py) pass the
    configured value.

    on_ready(url, pin) is an optional callback, invoked once the client URL
    and pairing PIN are known, right before waiting on stop_event.
    `first-light` itself doesn't need it -- printing is enough there.
    daemon.py DOES: an IPC `status` reply has to report both to a CLI
    process that never saw this function's stdout, so they need to be
    handed over directly rather than scraped from a print(). None (the
    default) keeps every existing caller and test unchanged.
    """
    if not backend.is_available():
        raise FirstLightError(
            "This environment does not support monlet. Run `monlet` with "
            "no arguments for details, or see docs/RESEARCH.md."
        )

    print(d7_warning(vnc_port=vnc_port))

    # Generated before the web server starts (unlike the M6-session-before-
    # last version of this function) -- capture/pairing.py's gate needs to
    # know the PIN to check requests against from the moment the server is
    # reachable at all, docs/ROADMAP.md M6.
    pin = auth.generate_pin()

    # The /control WebSocket (capture/control.py) calls _on_client_report
    # when a browser sends its screen size. client_ready signals this
    # function that it is time to create the monitor.
    client_ready = asyncio.Event()
    client_size: dict[str, int | float] = {}

    def _on_client_report(cw: int, ch: int, dpr: float) -> dict:
        client_size["width"] = cw
        client_size["height"] = ch
        client_size["dpr"] = dpr
        client_ready.set()
        return {"ok": True}

    # stream_ready tells the /control handler (capture/control.py) that the
    # bridge is actually up, so it can send the reply (D32). Without this,
    # the browser dials the RFB port before websockify is listening and the
    # first load always needs a manual refresh.
    stream_ready = asyncio.Event()

    server = await web_module.start(
        host="0.0.0.0",
        port=web_port,
        pin=pin,
        remember_device=remember_device,
        on_client_report=_on_client_report,
        bridge_port=bridge_port,
        stream_ready=stream_ready,
        vnc_password=CHANGEME_password,
    )

    # Build the URL now, before waiting for a client, so the daemon can
    # report it over IPC and `monlet on` prints it immediately (D30).
    # bridge_port is known up front -- websockify has not started yet, but
    # it will bind to this exact port once the client reports its size.
    # vnc_lite.html gets the bridge port from the /control reply; the
    # query-param copy here is a fallback for old clients or when /control
    # is unreachable.
    url = assets.client_url(
        host=lan_ip(),
        web_port=server.port,
        bridge_port=bridge_port,
        password=CHANGEME_password,
        pin=pin,
    )
    announce(
        url=url,
        pin=pin,
        web_port=server.port,
        on_ready=on_ready,
        _on_server_ready=_on_server_ready,
    )

    bridge_handle: list = []  # [0] = Bridge | empty
    current_size: dict[str, int] = {}  # populated after first create

    on_resize = make_resize_handler(
        backend=backend,
        bridge_module=bridge_module,
        runner=runner,
        bridge_port=bridge_port,
        vnc_port=vnc_port,
        current_size=current_size,
        bridge_ref=bridge_handle,
    )

    server = await web_module.start(
        host="0.0.0.0",
        port=web_port,
        pin=pin,
        remember_device=remember_device,
        on_client_report=_on_client_report,
        on_resize=on_resize,
        on_disconnect=lambda: None,
        bridge_port=bridge_port,
        stream_ready=stream_ready,
        vnc_password=CHANGEME_password,
    )

    try:
        # Wait for either a client report or a stop command — whichever
        # arrives first (D31). A stop before any client connects must
        # return now, not block for connect_timeout.
        client = asyncio.ensure_future(client_ready.wait())
        stopper = asyncio.ensure_future(stop_event.wait())
        done, pending = await asyncio.wait(
            {client, stopper},
            timeout=connect_timeout,
            return_when=asyncio.FIRST_COMPLETED,
        )
        for p in pending:
            p.cancel()

        if stopper in done:
            # stop_event arrived before any client — nothing was created.
            # The finally block below still runs (bridge=None → no-op,
            # backend.destroy() → no-op, web_module.stop() → clean).
            return

        if not done:
            # Neither arrived before the timeout.
            raise TimeoutError

        # Client arrived first: normal create-on-connect path unchanged
        # from here to the end of the try block.
        target_w, target_h = sizing.target_resolution(
            client_width=client_size["width"],
            client_height=client_size["height"],
            device_pixel_ratio=client_size["dpr"],
        )
        backend.create(target_w, target_h)

        current_size["width"] = target_w
        current_size["height"] = target_h
        bridge_handle.append(
            bridge_module.start(runner, bridge_port=bridge_port, vnc_port=vnc_port)
        )
        stream_ready.set()
        print("Client connected -- streaming.  Press Ctrl+C to stop.")

        await stop_event.wait()
    finally:
        if bridge_handle:
            bridge_module.stop(bridge_handle[0])
        backend.destroy()
        await web_module.stop(server)
