"""first_light_helpers — pure functions shared by first_light.py and its callers.

Split out of first_light.py purely to keep that file under the 200-line cap
once create-on-connect (M6) grew the run() function.
"""

from __future__ import annotations

import secrets
import socket
from collections.abc import Callable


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


def announce(
    *,
    url: str,
    pin: str,
    web_port: int,
    on_ready=None,
    _on_server_ready=None,
) -> None:
    """Print the URL, QR, PIN, and firewall hint; fire callbacks.

    Extracted from first_light.run() to keep that file under the 200-line
    cap. Called each time run() has a URL to report — once at startup
    (D30) and conceptually could be called again post-reconnect.
    """
    from . import qr
    from .messages import firewall_hint

    print(f"Open this on your tablet: {url}")
    print(qr.render(url))
    print(f"PIN: {pin}")
    print(firewall_hint(web_port=web_port))

    if on_ready is not None:
        on_ready(url, pin)

    if _on_server_ready is not None:
        _on_server_ready(web_port, pin)


def make_resize_handler(
    *,
    backend,
    bridge_module,
    runner,
    bridge_port: int,
    vnc_port: int,
    current_size: dict[str, int],
    bridge_ref: list,
) -> Callable[[int, int, float], dict]:
    """Return a callback that handles a rotation-driven resize report.

    Each call:
      1. Computes a new target resolution via sizing.target_resolution().
      2. If unchanged from current_size: no-op, replies {"ok": true}.
      3. If changed: stop bridge, destroy backend, create backend at new
         size, restart bridge, update current_size + bridge_ref, reply.

    Spike result (2026-08-10): kscreen-doctor set_mode() does NOT cause
    krfb-virtualmonitor to update its VNC framebuffer, so the only working
    path is destroy + recreate — the same create-on-connect sequence.
    """
    from . import sizing

    def handler(cw: int, ch: int, dpr: float) -> dict:
        target_w, target_h = sizing.target_resolution(
            client_width=cw,
            client_height=ch,
            device_pixel_ratio=dpr,
        )
        if target_w == current_size["width"] and target_h == current_size["height"]:
            return {"ok": True, "bridgePort": bridge_port}

        if bridge_ref:
            bridge_module.stop(bridge_ref[0])
        backend.destroy()
        backend.create(target_w, target_h)
        bridge_ref.clear()
        bridge_ref.append(
            bridge_module.start(
                runner,
                bridge_port=bridge_port,
                vnc_port=vnc_port,
            )
        )
        current_size["width"] = target_w
        current_size["height"] = target_h
        return {"ok": True, "bridgePort": bridge_port}

    return handler
