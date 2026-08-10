"""web — the small web server that serves the vendored noVNC client page.

Static files under novnc/, plus two gated routes: vnc_lite.html itself goes
through capture/pairing.py's PIN/cookie check first (docs/BRIEF.md Sec5.6),
and /control (WebSocket upgrade) through capture/control.py's size-report
handler (docs/BRIEF.md Sec5.5, M6 create-on-connect). Everything else
(rfb.js, CSS) stays plain static, ungated. This server still does not know
about the VNC bridge (capture/bridge.py) or the display backend —
first_light.py wires them together, and the /control route only calls an
injected callback that first_light.py owns. Same boundary as pairing.py's
closure pattern: this file knows nothing about what on_client_report does.
"""

from __future__ import annotations

from dataclasses import dataclass

from aiohttp import web as aiohttp_web

from . import assets, control, pairing


@dataclass
class Server:
    """A running web server. Returned by start(), passed back to stop()."""

    port: int
    _runner: aiohttp_web.AppRunner


async def start(
    *,
    host: str = "127.0.0.1",
    port: int = 0,
    pin: str,
    remember_device: bool,
    on_client_report=None,
    on_resize=None,
    on_disconnect=None,
    bridge_port: int | None = None,
    stream_ready=None,
    stream_ready_timeout: float = 15.0,
    vnc_password: str = "",
) -> Server:
    """Start serving novnc/ and return a handle to the running server.

    port=0 means "let the OS pick a free one" -- used by tests to avoid
    hardcoding a port that might collide with something already running.
    First Light itself passes the real configured port (config.py).

    pin/remember_device: this run's pairing PIN and whether a successful
    pairing should mint a durable device token (docs/BRIEF.md Sec5.6).
    Required, no default -- every caller must be explicit about them, same
    as CHANGEME_password already is in first_light.py.

    on_client_report(width, height, devicePixelRatio) -> dict: optional.
    When provided, a /control WebSocket route is registered alongside the
    existing /vnc_lite.html gate. This is the create-on-connect
    size-report channel (docs/BRIEF.md Sec5.5, M6). When None (the default
    and every existing caller's current value), the route is not registered
    at all -- the web server behaves exactly as it did before this
    parameter existed, zero change to any existing flow.

    on_resize(width, height, devicePixelRatio) -> dict: optional, only
    meaningful alongside on_client_report. Subsequent size reports over the
    same /control WebSocket — each one means the device rotated. Passed
    straight through to control.make_handler().

    on_disconnect() -> None: optional, only meaningful when on_client_report
    is also provided (there is no /control route to keep open otherwise).
    Passed straight through to control.make_handler() -- see that
    docstring for what it does and when it fires.

    bridge_port: when provided alongside on_client_report (D30), passed
    through to control.make_handler() so the /control reply tells the
    browser where to connect its RFB stream. Optional and backwards-
    compatible: None means the old behaviour (no bridgePort in reply).
    """
    app = aiohttp_web.Application()
    novnc_dir = assets.novnc_dir()
    # Registered BEFORE add_static below: aiohttp matches routes in
    # registration order, so this specific route wins for exactly this one
    # path, and add_static's catch-all handles everything else unauthenticated.
    app.router.add_get(
        "/vnc_lite.html",
        pairing.make_handler(
            pin=pin,
            remember_device=remember_device,
            novnc_dir=novnc_dir,
            vnc_password=vnc_password,
            bridge_port=bridge_port,
        ),
    )
    if on_client_report is not None:
        app.router.add_get(
            "/control",
            control.make_handler(
                pin=pin,
                on_client_report=on_client_report,
                on_resize=on_resize,
                on_disconnect=on_disconnect,
                bridge_port=bridge_port,
                stream_ready=stream_ready,
                stream_ready_timeout=stream_ready_timeout,
            ),
        )
    # add_static serves the whole novnc_dir() tree, so vnc_lite.html's own
    # relative imports (./core/rfb.js, etc.) work unmodified.
    app.router.add_static("/", str(novnc_dir))

    runner = aiohttp_web.AppRunner(app)
    await runner.setup()
    site = aiohttp_web.TCPSite(runner, host, port)
    await site.start()

    # runner.addresses is where aiohttp reports what it ACTUALLY bound to --
    # needed because port=0 above means the real port isn't known until
    # after start(). See docs.aiohttp.org, BaseRunner.addresses.
    _bound_host, real_port = runner.addresses[0]
    return Server(port=real_port, _runner=runner)


async def stop(server: Server) -> None:
    """Stop serving. Safe to call once; not designed to be called twice."""
    await server._runner.cleanup()
