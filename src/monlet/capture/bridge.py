"""bridge — the websockify process that bridges VNC to WebSockets.

krfb-virtualmonitor speaks plain VNC. Browsers can't open a raw TCP socket,
only WebSockets. websockify sits in between, translating one to the other,
so noVNC in the browser can talk to it. See docs/BRIEF.md §3.4 (Path A).

Confirmed by hand before writing this (a real process can't run from a
test, .opencode/skills/display-safety/SKILL.md):
  - With no --token-plugin configured, websockify ignores the URL path
    entirely and just proxies -- so the client never needs to send a
    matching `path=` value.
  - A port collision makes it exit almost immediately with a message on
    stderr -- the same silent-failure shape kde_wayland.py already handles
    for krfb-virtualmonitor, so start() checks for it the same way.
"""

from __future__ import annotations

import time
from dataclasses import dataclass

from ..runner import Runner, Spawned

BRIDGE_CMD = "websockify"

# How long to give the process to prove it's still alive before believing
# it started successfully. Not a real "is it accepting connections yet"
# check -- just "did it not exit immediately", the same signal
# kde_wayland.py's _confirm_started() relies on for krfb-virtualmonitor,
# which also prints nothing useful to stdout/stderr on success.
STARTUP_GRACE_SECONDS = 0.3


class BridgeError(Exception):
    """Raised when websockify started but did not stay running.

    "Not installed" is deliberately NOT this type -- Runner.spawn() already
    raises the distinct CommandNotFound for that (see runner.py), and
    first_light.py checks is_available()-style before ever getting here,
    matching kde_wayland.py's existing pattern for krfb-virtualmonitor.
    """


@dataclass
class Bridge:
    """A running websockify bridge. Returned by start(), passed to stop()."""

    port: int
    _process: Spawned


def start(
    runner: Runner,
    *,
    bridge_port: int,
    vnc_port: int,
    grace_seconds: float = STARTUP_GRACE_SECONDS,
) -> Bridge:
    """Start websockify, bridging bridge_port (WebSocket) to vnc_port (VNC).

    The VNC target is always 127.0.0.1 -- that hop never leaves this
    machine, regardless of krfb-virtualmonitor's own 0.0.0.0 exposure (D7,
    a separate and still-open concern about the raw VNC port itself).

    grace_seconds is a keyword so tests can pass 0 -- FakeSpawned reports
    is_running() instantly and correctly with no real process behind it, so
    a real sleep in a unit test would only slow the suite down for nothing.
    """
    command = [BRIDGE_CMD, str(bridge_port), f"127.0.0.1:{vnc_port}"]

    # CommandNotFound (websockify missing entirely) is allowed to propagate
    # unchanged -- it's already a distinct, clear error type from runner.py,
    # and first_light.py is expected to check availability before calling
    # this, the same way kde_wayland.py's callers check is_available() first
    # rather than every backend method re-wrapping the same error.
    process = runner.spawn(command)

    # Unlike kde_wayland.py's equivalent check, there's no separate polling
    # step (like find_virtual_output()) to naturally absorb a race here --
    # so a short explicit sleep is needed before poll(), or a websockify
    # that dies in the first few milliseconds (measured: a port collision
    # does, see module docstring) could still read as "running" by pure
    # timing luck.
    if grace_seconds:
        time.sleep(grace_seconds)

    if not process.is_running():
        raise BridgeError(
            f"{BRIDGE_CMD} exited immediately -- check journalctl or that "
            f"port {bridge_port} isn't already in use."
        )

    return Bridge(port=bridge_port, _process=process)


def stop(bridge: Bridge | None) -> bool:
    """Stop the bridge. True once it is gone. Safe to call with None.

    Mirrors DisplayBackend.destroy()'s contract: safe on the error path,
    where whether anything was ever started is not known.
    """
    if bridge is None:
        return True
    return bridge._process.terminate()
