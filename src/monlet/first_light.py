"""first_light — M4.5's one-command, foreground, no-daemon end-to-end path.

No daemon, no tray, no QR, no PIN, no polish (docs/ROADMAP.md M4.5). One
foreground command that creates the monitor, serves the client page, prints
a URL, and tears everything down on Ctrl+C. Everything here gets replaced or
absorbed by M5 (the daemon) and M6 (the real web server) -- it exists only
to prove the whole chain works end-to-end before building the polished
version on top of it.

ORDER MATTERS, and mirrors kde_wayland.py's own safety rule at one level up:
  1. Check the backend is available -- before touching ANYTHING.
  2. Print the D7 warning (the raw VNC port is LAN-reachable; see below).
  3. Start the web server -- no display mutation yet.
  4. backend.create() -- writes its own snapshot before mutating (D19).
  5. Start the bridge.
  6. Print the URL, wait for Ctrl+C.
  7. ALWAYS tear down in reverse: bridge, then backend, then web server --
     in a finally block, so a failure partway through still cleans up
     everything that did start.

docs/DECISIONS.md D7 (not yet fixed, tracked as a known gap): krfb-
virtualmonitor has no bind-address option and always listens on 0.0.0.0 --
reachable from the whole LAN, protected only by the 8-char VNC password
(D8). First Light prints an explicit warning naming the port rather than
silently proceeding. The real fix is scoped to M6.

The pieces that wire this to a REAL backend, REAL Runner and SIGINT --
cmd_first_light(), called from cli.py -- live in first_light_cli.py, split
out purely to keep this file under the project's 200-line cap. This file
holds only what's directly unit-tested: the pure helpers and the run()
orchestrator, which takes everything as injected arguments so it never has
to know whether it's talking to a real backend or a fake one.
"""

from __future__ import annotations

import asyncio
import secrets
import socket

from . import qr
from .capture import assets
from .capture import web as web_module
from .display.base import DisplayBackend
from .runner import Runner


class FirstLightError(Exception):
    """Raised when First Light cannot start at all. Never raised mid-run."""


def lan_ip() -> str:
    """This machine's LAN-facing IP address, for the URL a tablet opens.

    127.0.0.1 (used everywhere else in this codebase for loopback-only
    hops) is useless here -- the tablet is a different device and needs an
    address it can actually route to.

    The UDP "connect" trick: connecting a UDP socket never actually sends a
    packet, it just asks the kernel to pick which local interface WOULD be
    used to reach that address, and getsockname() reports it. 8.8.8.8 is
    just a stable, always-routable address for this purpose -- nothing is
    ever sent to it. Falls back to loopback if there's no route at all
    (e.g. no network interface up), which at least fails obviously rather
    than crashing First Light entirely.
    """
    try:
        probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            probe.connect(("8.8.8.8", 80))
            return probe.getsockname()[0]
        finally:
            probe.close()
    except OSError:
        return "127.0.0.1"


def generate_password() -> str:
    """A random, throwaway VNC password. Capped at 8 chars -- see D8.

    Generated fresh every run, never shown as if it were a real secret the
    user should remember (D8: it is an internal implementation detail, and
    VNC's classic auth silently truncates past 8 characters regardless of
    how long a value is generated).
    """
    return secrets.token_urlsafe(8)[:8]


def d7_warning(*, vnc_port: int) -> str:
    """The security warning printed before anything starts. See D7.

    Deliberately says "the virtual monitor's VNC server" rather than naming
    krfb-virtualmonitor directly -- this file lives outside display/, and
    display/kde_*.py is the only place that name is allowed to appear
    (tests/test_leak.py). The warning is just as clear to a user either way.
    """
    return (
        f"WARNING: the VNC port ({vnc_port}) has no bind-address option in "
        f"the virtual monitor's VNC server and listens on ALL network "
        f"interfaces, not just this machine. Anyone on your LAN who "
        f"guesses or captures the VNC password could connect directly, "
        f"bypassing this tool's own page entirely. Only the VNC password "
        f"(shown below, 8 characters, generated fresh this run) protects "
        f"it. This is a known gap, tracked in docs/DECISIONS.md D7, not "
        f"yet fixed."
    )


def firewall_hint(*, web_port: int) -> str:
    """A printed suggestion if the tablet can't connect. See D24.

    Deliberately does NOT try to detect which firewall is active or whether
    the port is actually blocked -- docs/DECISIONS.md D22 already weighed
    that for the VNC port and rejected it as its own rabbit hole across
    ufw/firewalld/nftables, with a false "you're fine" being worse than an
    unconditional hint. `ufw` is named as a concrete example command since
    it's what this project has actually hit (D24), not because it's
    guaranteed to be what any given machine uses.
    """
    return (
        f"If your tablet can't connect, a firewall may be blocking port "
        f"{web_port} (the page it needs to load first). Try:\n"
        f"  sudo ufw allow {web_port}/tcp\n"
        f"(or the equivalent command for your firewall, if not ufw)."
    )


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
    on_ready=None,
) -> None:
    """Run First Light until stop_event is set. Always tears down cleanly.

    bridge_module is capture.bridge in real use, and a fake in tests (see
    tests/test_first_light.py) -- injected rather than imported directly so
    the ordering can be tested without spawning a real websockify.

    stop_event is injected rather than this function wiring its own SIGINT
    handler, so tests can simulate "Ctrl+C already happened" by pre-setting
    it. The real signal handler lives in cli.py's first-light path; the
    daemon (M5, daemon.py) sets it when an `off` command arrives over IPC.

    on_ready(url) is an optional callback, invoked once the client URL is
    known, right before waiting on stop_event. `first-light` itself doesn't
    need it -- printing is enough there. daemon.py DOES: an IPC `status`
    reply has to report the URL to a CLI process that never saw this
    function's stdout, so it needs the value handed to it directly rather
    than scraped from a print(). None (the default) keeps every existing
    caller and test unchanged.
    """
    if not backend.is_available():
        raise FirstLightError(
            "This environment does not support monlet. Run `monlet` with "
            "no arguments for details, or see docs/RESEARCH.md."
        )

    print(d7_warning(vnc_port=vnc_port))

    server = await web_module.start(host="0.0.0.0", port=web_port)
    bridge_handle = None
    try:
        backend.create(width, height)

        bridge_handle = bridge_module.start(
            runner, bridge_port=bridge_port, vnc_port=vnc_port
        )

        url = assets.client_url(
            host=lan_ip(),
            web_port=server.port,
            bridge_port=bridge_handle.port,
            password=CHANGEME_password,
        )
        print(f"Open this on your tablet: {url}")
        # Pulled forward from M7 (D26) -- typing this URL on a tablet's
        # on-screen keyboard is annoying enough it wasn't worth waiting.
        # No PIN yet (that seam doesn't exist), so this only saves typing.
        print(qr.render(url))
        print(firewall_hint(web_port=server.port))
        print("Press Ctrl+C to stop.")

        if on_ready is not None:
            on_ready(url)

        await stop_event.wait()
    finally:
        bridge_module.stop(bridge_handle)
        backend.destroy()
        await web_module.stop(server)
