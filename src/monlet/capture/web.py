"""web — the small web server that serves the vendored noVNC client page.

Static files under novnc/, plus one gated route: vnc_lite.html itself goes
through capture/pairing.py's PIN/cookie check first (docs/BRIEF.md Sec5.6)
-- everything else (rfb.js, CSS) stays plain static, ungated, since those
files are useless on their own without the VNC port+password embedded in
vnc_lite.html's query string. It does not know about the VNC bridge
(capture/bridge.py) or the display backend at all -- those are separate
processes/objects that first_light.py wires together. Kept that way on
purpose: this server has nothing to get wrong about a live display.

TODO(M6): reporting the client's screen size (create-on-connect) is still
not built here -- that is separate, larger follow-up work.
"""

from __future__ import annotations

from dataclasses import dataclass

from aiohttp import web as aiohttp_web

from . import assets, pairing


@dataclass
class Server:
    """A running web server. Returned by start(), passed back to stop()."""

    port: int
    _runner: aiohttp_web.AppRunner


async def start(
    *, host: str = "127.0.0.1", port: int = 0, pin: str, remember_device: bool
) -> Server:
    """Start serving novnc/ and return a handle to the running server.

    port=0 means "let the OS pick a free one" -- used by tests to avoid
    hardcoding a port that might collide with something already running.
    First Light itself passes the real configured port (config.py).

    pin/remember_device: this run's pairing PIN and whether a successful
    pairing should mint a durable device token (docs/BRIEF.md Sec5.6).
    Required, no default -- every caller must be explicit about them, same
    as CHANGEME_password already is in first_light.py.
    """
    app = aiohttp_web.Application()
    novnc_dir = assets.novnc_dir()
    # Registered BEFORE add_static below: aiohttp matches routes in
    # registration order, so this specific route wins for exactly this one
    # path, and add_static's catch-all handles everything else unauthenticated.
    app.router.add_get(
        "/vnc_lite.html",
        pairing.make_handler(
            pin=pin, remember_device=remember_device, novnc_dir=novnc_dir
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
