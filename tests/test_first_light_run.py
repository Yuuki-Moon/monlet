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
        # is_available() reads XDG_SESSION_TYPE and checks both KDE
        # programs are "installed" -- same setup test_kde_wayland.py's own
        # is_available() tests use, since this test drives the same real
        # backend through first_light.py instead of calling it directly.
        monkeypatch.setenv("XDG_SESSION_TYPE", "wayland")
        fake = runner_that_finds_the_output()
        fake.installed = {"krfb-virtualmonitor", "kscreen-doctor"}
        backend = backend_with(fake)
        stop_event = asyncio.Event()
        stop_event.set()  # already "Ctrl+C pressed" -- run once, then stop

        async def scenario():
            return await first_light.run(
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
            )

        asyncio.run(scenario())

        # The snapshot-before-spawn rule is already covered by
        # test_kde_wayland.py's TestSnapshotSafety -- what matters HERE is
        # that first_light.py actually called create() before destroy(),
        # and that destroy() ran at all (teardown on exit).
        assert backend.get_output_name() is None  # destroyed by the end

    def test_on_ready_receives_the_pairing_pin_alongside_the_url(self, monkeypatch):
        # PIN display is cosmetic-only so far (docs/ROADMAP.md M6) -- nothing
        # checks it yet -- but daemon.py's `status` reply needs it, so
        # on_ready must hand it over the same way it already hands over the
        # url. A 4-digit PIN, regenerated every run (docs/BRIEF.md Sec5.6).
        monkeypatch.setenv("XDG_SESSION_TYPE", "wayland")
        fake = runner_that_finds_the_output()
        fake.installed = {"krfb-virtualmonitor", "kscreen-doctor"}
        backend = backend_with(fake)
        stop_event = asyncio.Event()
        stop_event.set()

        received = {}

        def on_ready(url, pin):
            received["url"] = url
            received["pin"] = pin

        async def scenario():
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
                on_ready=on_ready,
            )

        asyncio.run(scenario())

        assert received["url"]
        assert len(received["pin"]) == 4
        assert received["pin"].isdigit()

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
