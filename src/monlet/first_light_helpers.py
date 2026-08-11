"""first_light_helpers — pure functions shared by first_light.py and its callers.

Split out of first_light.py purely to keep that file under the 200-line cap
once create-on-connect (M6) grew the run() function.
"""

from __future__ import annotations

import secrets
import socket
from collections.abc import Callable

from .display import kde_windows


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
      1. Abort cleanly if the initial create-on-connect has not finished yet
         (current_size empty, bridge_ref empty) — replying an error rather
         than racing the connect path.
      2. Compute the target resolution via sizing.target_resolution().
      3. No-op if the target matches the current size.
      4. Otherwise stop bridge, destroy backend, create at new size, restart
         bridge, update current_size + bridge_ref.

    Spike result (2026-08-10): kscreen-doctor set_mode() does NOT cause
    krfb-virtualmonitor to update its VNC framebuffer, so the only working
    path is destroy + recreate — the same create-on-connect sequence.

    Logs every step to paths.log_file() via the daemon's basicConfig. None
    of this prints to stdout — first_light.run() is detached from any
    terminal the user can see by the time a resize can arrive.
    """
    import logging

    from . import sizing

    def handler(cw: int, ch: int, dpr: float) -> dict:
        # If the initial create-on-connect has not finished, refuse so the
        # race (resize arrives before first create) cannot destroy a
        # backend that was never built. Using .get avoids a KeyError on a
        # still-empty dict (a bug discovered while investigating the
        # initial iOS rotation failure — bracket access crashed on {}).
        cur_w = current_size.get("width")
        cur_h = current_size.get("height")
        if cur_w is None or cur_h is None or not bridge_ref:
            logging.warning(
                "resize report %dx%d@dpr=%s arrived before initial "
                "create finished (current_size=%s, bridge_ref=%s)",
                cw,
                ch,
                dpr,
                current_size,
                bool(bridge_ref),
            )
            return {"ok": False, "error": "monitor not yet created"}

        target_w, target_h = sizing.target_resolution(
            client_width=cw,
            client_height=ch,
            device_pixel_ratio=dpr,
        )

        if target_w == cur_w and target_h == cur_h:
            logging.info(
                "resize report %dx%d -> target %dx%d, same as current, no-op",
                cw,
                ch,
                target_w,
                target_h,
            )
            return {"ok": True, "bridgePort": bridge_port}

        logging.info(
            "resize report %dx%d -> rebuilding at %dx%d (was %dx%d)",
            cw,
            ch,
            target_w,
            target_h,
            cur_w,
            cur_h,
        )

        # Bug #2 fix (D38): capture which windows are on the virtual
        # monitor BEFORE destroy() removes it — KWin reassigns every
        # window on the destroyed output to the primary, and once moved
        # they can no longer be distinguished from "windows the user
        # wanted on the primary" by output alone. internalId is stable
        # across the gap (spike v2), so it is what we record.
        output_name = backend.get_output_name()
        internal_ids = kde_windows.capture_placement(runner, output_name)

        bridge_module.stop(bridge_ref[0])
        backend.destroy()
        backend.create(target_w, target_h)
        # Restore moved windows back to the new output. backend.create()
        # only returns after kde_outputs.confirm_started()'s poll — i.e.
        # the new output exists by this point, so sendClientToScreen can
        # safely target it. Best-effort: failure is logged inside
        # kde_windows and rotation completes regardless.
        kde_windows.restore_placement(runner, output_name, internal_ids)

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

        logging.info(
            "resize complete: backend recreated at %dx%d, bridge restarted",
            target_w,
            target_h,
        )
        return {"ok": True, "bridgePort": bridge_port}

    return handler
