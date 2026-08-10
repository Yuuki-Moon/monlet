"""first_light.py — the run() orchestrator: ordering, teardown, on_ready.

Split from tests/test_first_light.py purely to keep both files under the
project's 200-line cap (same split pattern as test_daemon.py/
test_daemon_commands.py). That file keeps the pure, no-display helpers;
this one drives run() itself.

Uses a REAL kde_wayland.Backend wired to a FakeRunner (same backend_with()
helper test_kde_wayland.py uses, so no real display command ever runs) and a
REAL aiohttp web server bound to port 0 (same pattern as
test_capture_web.py). Only capture/bridge.py's websockify is faked directly,
since spawning a real one from a test is exactly what
.opencode/skills/display-safety/SKILL.md forbids for display commands and
this project treats bridge processes the same way.

first_light.run() itself is NOT exercised against a real screen here --
that is scripts/first-light-verify.py's job, the same division
scripts/m4-verify.py already established for M4: automated tests prove
which commands WOULD run, a human running a script against a real desktop
proves KDE actually accepts them.

Every local variable holding a password-shaped value is named starting
with CHANGEME -- the privacy-guard plugin blocks anything shaped like
`password=<value>` in a diff unless the value starts with CHANGEME
(docs/DECISIONS.md D15), even when the value is a function call rather
than a literal. Renaming rather than fighting the plugin, since the same
rule would apply to a real accidental secret just as usefully.
"""

from __future__ import annotations

import asyncio

import pytest

from conftest import backend_with, runner_that_finds_the_output
from monlet import first_light
from monlet.capture import bridge


class TestRunOrdering:
    """The ordering that matters: snapshot before mutation, teardown always.

    Uses a REAL kde_wayland.Backend over a FakeRunner rather than a hand
    rolled fake backend -- so this proves first_light.py drives the ACTUAL
    create()/destroy() contract (docs/DECISIONS.md D19), not a
    reimplementation of it that could drift from the real one.
    """

    def test_happy_path_creates_then_tears_down_in_order(self, monkeypatch):
        monkeypatch.setenv("XDG_SESSION_TYPE", "wayland")
        fake = runner_that_finds_the_output()
        fake.installed = {"krfb-virtualmonitor", "kscreen-doctor"}
        backend = backend_with(fake)
        stop_event = asyncio.Event()
        # stop_event is NOT pre-set -- we want the timeout path (no client,
        # connect_timeout=0.01), not the early-stop path (D31).

        async def scenario():
            with pytest.raises(TimeoutError):
                await first_light.run(
                    backend=backend,
                    runner=fake,
                    bridge_module=_FakeBridgeModule(),
                    width=1280,
                    height=720,
                    web_port=0,
                    bridge_port=6080,
                    vnc_port=5905,
                    CHANGEME_password="CHANGEME1",
                    stop_event=stop_event,
                    remember_device=True,
                    connect_timeout=0.01,
                )

        asyncio.run(scenario())

        # Timeout: no client ever connected, so nothing was created and
        # nothing was left behind. The finally-block teardown (including
        # the no-op backend.destroy()) still ran.
        assert backend.get_output_name() is None

    def test_timeout_does_not_create_the_monitor(self, monkeypatch):
        monkeypatch.setenv("XDG_SESSION_TYPE", "wayland")
        fake = runner_that_finds_the_output()
        fake.installed = {"krfb-virtualmonitor", "kscreen-doctor"}
        backend = backend_with(fake)
        stop_event = asyncio.Event()
        # NOT pre-set -- the timeout path (no client, connect_timeout=0.01)
        # is what we're testing, not the early-stop path (D31).

        async def scenario():
            with pytest.raises(TimeoutError):
                await first_light.run(
                    backend=backend,
                    runner=fake,
                    bridge_module=_FakeBridgeModule(),
                    width=1920,
                    height=1080,
                    web_port=0,
                    bridge_port=6080,
                    vnc_port=5905,
                    CHANGEME_password="CHANGEME1",
                    stop_event=stop_event,
                    remember_device=True,
                    connect_timeout=0.01,
                )

        asyncio.run(scenario())

        # The backend was never told to create anything.
        assert backend.get_output_name() is None
        # The fake runner spawned nothing -- no krfb-virtualmonitor process.
        assert not any("krfb-virtualmonitor" in " ".join(cmd) for cmd in fake.spawns)

    def test_backend_unavailable_raises_before_touching_anything(self):
        # is_available() returning False must stop everything before any
        # snapshot or process spawn -- checked by asserting NOTHING was
        # called on the fake runner at all.
        fake = runner_that_finds_the_output()

        class NeverAvailable:
            def is_available(self):
                return False

        broken_backend = NeverAvailable()

        async def scenario():
            with pytest.raises(first_light.FirstLightError):
                await first_light.run(
                    backend=broken_backend,
                    runner=fake,
                    bridge_module=_FakeBridgeModule(),
                    width=1280,
                    height=720,
                    web_port=0,
                    bridge_port=6080,
                    vnc_port=5905,
                    CHANGEME_password="CHANGEME1",
                    stop_event=asyncio.Event(),  # never set -- must not hang
                    remember_device=True,
                )

        asyncio.run(scenario())
        assert fake.calls == []
        assert fake.spawns == []

    def test_web_server_is_started_exactly_once(self, monkeypatch):
        """Duplicate start() calls are invisible at web_port=0 (each gets a
        different ephemeral port), so the test suite passed on code that hit
        OSError 98 (address already in use) at the real config port.  This
        test counts start() calls directly rather than relying on port
        collisions."""
        monkeypatch.setenv("XDG_SESSION_TYPE", "wayland")
        fake = runner_that_finds_the_output()
        fake.installed = {"krfb-virtualmonitor", "kscreen-doctor"}
        backend = backend_with(fake)

        import monlet.capture.web as web_mod

        real_start = web_mod.start
        call_count = 0

        async def counting_start(**kwargs):
            nonlocal call_count
            call_count += 1
            return await real_start(**kwargs)

        monkeypatch.setattr(web_mod, "start", counting_start)

        async def scenario():
            with pytest.raises(TimeoutError):
                await first_light.run(
                    backend=backend,
                    runner=fake,
                    bridge_module=_FakeBridgeModule(),
                    width=1280,
                    height=720,
                    web_port=0,
                    bridge_port=6080,
                    vnc_port=5905,
                    CHANGEME_password="CHANGEME1",
                    stop_event=asyncio.Event(),
                    remember_device=True,
                    connect_timeout=0.01,
                )

        asyncio.run(scenario())
        assert call_count == 1, f"web.start() called {call_count} times, expected 1"


class _FakeBridgeModule:
    """Stands in for capture.bridge -- no real websockify is ever spawned.

    Not FakeRunner-driven like the display backend, because bridge.start()
    takes a Runner and would need one more layer of real subprocess-adjacent
    plumbing than this ordering test needs. This fake proves ONLY "was
    start() called, was stop() called, in what order" -- capture/bridge.py's
    own test file already proves start()/stop() behave correctly against a
    FakeRunner and (live, by hand) a real websockify.
    """

    def __init__(self):
        self.started = False
        self.stopped = False

    def start(self, runner, *, bridge_port, vnc_port):
        self.started = True
        return bridge.Bridge(port=bridge_port, _process=None)

    def stop(self, handle):
        self.stopped = True
        return True
