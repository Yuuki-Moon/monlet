"""web — the small web server that serves the vendored noVNC client page.

Just static files: vnc_lite.html and everything under novnc/. It does not
know about the VNC bridge (capture/bridge.py) or the display backend at all
-- those are separate processes/objects that first_light.py wires together.
Kept that way on purpose: a static file server has nothing to get wrong
about a live display, so it is safe to start before anything else exists.

TODO(M6): this gets replaced by a real aiohttp app with routes for PIN
pairing, device tokens and reporting client screen size. For now it is
exactly the one thing First Light needs -- serve the page -- nothing more.
"""

from __future__ import annotations

from dataclasses import dataclass

from aiohttp import web as aiohttp_web

from . import assets


@dataclass
class Server:
    """A running web server. Returned by start(), passed back to stop()."""

    port: int
    _runner: aiohttp_web.AppRunner


async def start(*, host: str = "127.0.0.1", port: int = 0) -> Server:
    """Start serving novnc/ and return a handle to the running server.

    port=0 means "let the OS pick a free one" -- used by tests to avoid
    hardcoding a port that might collide with something already running.
    First Light itself passes the real configured port (config.py).
    """
    app = aiohttp_web.Application()
    # add_static serves the whole novnc_dir() tree, so vnc_lite.html's own
    # relative imports (./core/rfb.js, etc.) work unmodified.
    app.router.add_static("/", str(assets.novnc_dir()))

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
