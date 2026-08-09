"""capture/bridge.py — the websockify process bridging VNC to WebSockets.

All FakeRunner, same as tests/test_kde_wayland.py -- no real websockify
process is ever spawned by this file. Two things live-verified by hand
before writing this (see the M4.5 commit message, not asserted here since
a real process can't run from a test -- .opencode/skills/display-safety):

- websockify with no --token-plugin ignores the URL path entirely (it
  proxies unconditionally), so nothing here needs a matching `path=`.
- A port collision makes websockify exit almost immediately with a message
  on stderr -- the same "silent failure, check is_running() after a short
  wait" shape kde_wayland.py already handles for krfb-virtualmonitor.

grace_seconds=0 everywhere below: FakeSpawned.is_running() is correct
instantly, with no real process behind it to race against, so paying the
real STARTUP_GRACE_SECONDS delay in every test would only slow the suite
down for no benefit.
"""

from __future__ import annotations

import pytest

from monlet.capture import bridge
from monlet.capture.bridge import BridgeError
from monlet.runner import FakeRunner


def test_start_spawns_websockify_with_the_right_ports():
    fake = FakeRunner(installed={"websockify"})

    bridge.start(fake, bridge_port=6080, vnc_port=5905, grace_seconds=0)

    assert fake.spawns == [["websockify", "6080", "127.0.0.1:5905"]]


def test_start_binds_the_bridge_to_localhost_only_on_the_target_side():
    # The target (VNC) side is deliberately 127.0.0.1, not the bridge's own
    # listening side -- krfb-virtualmonitor's raw VNC port has no bind
    # option and listens on 0.0.0.0 (D7), but the websockify->VNC hop never
    # needs to leave this machine, so it stays loopback-only regardless.
    fake = FakeRunner(installed={"websockify"})

    bridge.start(fake, bridge_port=6080, vnc_port=5905, grace_seconds=0)

    target = fake.spawns[0][2]
    assert target == "127.0.0.1:5905"


def test_start_returns_a_handle_with_the_bridge_port():
    fake = FakeRunner(installed={"websockify"})

    handle = bridge.start(fake, bridge_port=6080, vnc_port=5905, grace_seconds=0)

    assert handle.port == 6080


def test_start_raises_when_the_process_dies_immediately():
    # Mirrors kde_wayland.py's _confirm_started: a spawned process that
    # exits right away (e.g. the bridge_port was already in use, measured
    # by hand) must be reported, not silently returned as if it worked.
    fake = FakeRunner(installed={"websockify"}, spawn_fails=True)

    with pytest.raises(BridgeError, match="exited immediately"):
        bridge.start(fake, bridge_port=6080, vnc_port=5905, grace_seconds=0)


def test_stop_terminates_the_process():
    fake = FakeRunner(installed={"websockify"})
    handle = bridge.start(fake, bridge_port=6080, vnc_port=5905, grace_seconds=0)

    result = bridge.stop(handle)

    assert result is True
    # FakeSpawned.terminate() flips running to False -- checking through
    # the same is_running() the real Spawned exposes, not a private field.
    assert not handle._process.is_running()


def test_stop_is_safe_when_never_started():
    # Mirrors DisplayBackend.destroy()'s contract: safe to call on the
    # error path, where the state might not be what's expected.
    assert bridge.stop(None) is True


def test_default_grace_seconds_is_short_but_nonzero():
    # A regression guard on the constant itself -- 0 would defeat the whole
    # point (see module docstring / bridge.py's STARTUP_GRACE_SECONDS
    # comment), and something absurdly large would make every real `on`
    # feel like it hung.
    assert 0 < bridge.STARTUP_GRACE_SECONDS <= 1.0
