"""first_light — M4.5's one-command, foreground, no-daemon end-to-end path.

Originally "no daemon, no tray, no QR, no PIN, no polish" (docs/ROADMAP.md
M4.5) -- correcting that in place now that it's stale three times over: the
QR code landed in M6 (D26), this file prints a PIN, and (as of this
session) that PIN is no longer cosmetic -- capture/pairing.py actually
checks it. What's still true from the original description: no daemon, no
tray, no polish. One foreground command that creates the monitor, serves
the client page, prints a URL, and tears everything down on Ctrl+C.
Everything here gets replaced or absorbed by M5 (the daemon) and M6 (the
real web server) -- it exists only to prove the whole chain works
end-to-end before building the polished version on top of it.

ORDER MATTERS, and mirrors kde_wayland.py's own safety rule at one level up:
  1. Check the backend is available -- before touching ANYTHING.
  2. Print the D7 warning (the raw VNC port is LAN-reachable; see below).
  3. Generate this run's PIN -- before the web server starts, since
     capture/pairing.py's gate needs it from the moment the server is
     reachable at all.
  4. Start the web server -- no display mutation yet.
  5. backend.create() -- writes its own snapshot before mutating (D19).
  6. Start the bridge.
  7. Print the URL, wait for Ctrl+C.
  8. ALWAYS tear down in reverse: bridge, then backend, then web server --
     in a finally block, so a failure partway through still cleans up
     everything that did start.

docs/DECISIONS.md D7 (not yet fixed, tracked as a known gap): krfb-
virtualmonitor has no bind-address option and always listens on 0.0.0.0 --
reachable from the whole LAN, protected only by the 8-char VNC password
(D8). First Light prints an explicit warning naming the port rather than
silently proceeding. The real fix is scoped to M6.

The pieces that wire this to a REAL backend, REAL Runner and SIGINT --
cmd_first_light(), called from cli.py -- live in first_light_cli.py, split
out purely to keep this file under the project's 200-line cap. The fixed,
printed warning/hint strings (d7_warning, firewall_hint) live in
messages.py, split out for the same reason once PIN display pushed this
file over the cap (docs/ROADMAP.md M6). This file holds only what's
directly unit-tested: the pure helpers and the run()
orchestrator, which takes everything as injected arguments so it never has
to know whether it's talking to a real backend or a fake one.
"""

from __future__ import annotations

import asyncio
import secrets
import socket

from . import auth, qr
from .capture import assets
from .capture import web as web_module
from .display.base import DisplayBackend
from .messages import d7_warning, firewall_hint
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
    on_ready=None,
) -> None:
    """Run First Light until stop_event is set. Always tears down cleanly.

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

    server = await web_module.start(
        host="0.0.0.0", port=web_port, pin=pin, remember_device=remember_device
    )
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
            pin=pin,
        )

        print(f"Open this on your tablet: {url}")
        # Pulled forward from M7 (D26) -- typing this URL on a tablet's
        # on-screen keyboard is annoying enough it wasn't worth waiting.
        # A scanned QR code skips the PIN entirely (the pin= above); typing
        # the bare URL by hand lands on capture/pairing.py's entry form.
        print(qr.render(url))
        print(f"PIN: {pin}")
        print(firewall_hint(web_port=server.port))
        print("Press Ctrl+C to stop.")

        if on_ready is not None:
            on_ready(url, pin)

        await stop_event.wait()
    finally:
        bridge_module.stop(bridge_handle)
        backend.destroy()
        await web_module.stop(server)
