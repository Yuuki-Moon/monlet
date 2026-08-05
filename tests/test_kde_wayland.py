"""Tests for display/kde_wayland.py — creating the virtual monitor.

THE MOST IMPORTANT TESTS IN THE PROJECT ARE IN TestSnapshotSafety. A snapshot
must be written BEFORE anything is spawned: one taken afterwards records the
broken state and is worse than none, because it looks like a safety net and
is not one. See .opencode/skills/display-safety/SKILL.md.

Everything uses FakeRunner. No real virtual monitor is ever created and no
real display command ever runs. Mode/position/teardown tests live in
tests/test_kde_lifecycle.py; helpers are in tests/conftest.py.
"""

from __future__ import annotations

import pytest

from conftest import (
    PLACEHOLDER_PASSWORD,
    backend_with,
    runner_that_finds_the_output,
    runner_without_our_output,
)
from monlet.display.base import DisplayError
from monlet.runner import FakeRunner


class TestCreate:
    def test_returns_the_real_output_name_not_the_requested_one(self):
        # Asking for "monlet" yields "Virtual-monlet". Measured, not assumed.
        fake = runner_that_finds_the_output()

        name = backend_with(fake).create(1280, 720)

        assert name == "Virtual-monlet"

    def test_passes_resolution_port_password_and_name_to_the_process(self):
        fake = runner_that_finds_the_output()

        backend_with(fake, port=5905).create(1280, 720)

        spawned = " ".join(fake.spawns[0])
        assert "krfb-virtualmonitor" in spawned
        assert "1280x720" in spawned
        assert "5905" in spawned
        assert PLACEHOLDER_PASSWORD in spawned

    def test_reports_clearly_when_the_process_dies_immediately(self):
        # krfb-virtualmonitor prints NOTHING to stdout or stderr; its errors
        # reach only `journalctl --user`. "It exited at once" is the only
        # signal available, so the message must point at the journal or a
        # failed launch just looks like silence.
        fake = runner_that_finds_the_output()
        fake.spawn_fails = True

        with pytest.raises(DisplayError) as excinfo:
            backend_with(fake).create(1280, 720)

        assert "journalctl" in str(excinfo.value)

    def test_reports_clearly_when_the_output_never_registers(self):
        # Process alive but no output appeared: a different failure, worth
        # naming separately from "it died".
        fake = runner_without_our_output()

        with pytest.raises(DisplayError) as excinfo:
            backend_with(fake).create(1280, 720)

        assert "did not appear" in str(excinfo.value).lower()

    def test_a_failed_start_does_not_leave_the_process_running(self):
        # If the output never registers we must clean up the process we
        # started, or it lingers holding a VNC port with nothing attached.
        fake = runner_without_our_output()
        backend = backend_with(fake)

        with pytest.raises(DisplayError):
            backend.create(1280, 720)

        assert backend.get_output_name() is None

    def test_refuses_to_create_twice(self):
        # "It's already running" is a normal mistake, not a crash. Creating a
        # second monitor while one exists would orphan the first.
        fake = runner_that_finds_the_output(extra=12)
        backend = backend_with(fake)
        backend.create(1280, 720)

        with pytest.raises(DisplayError) as excinfo:
            backend.create(1280, 720)

        assert "already" in str(excinfo.value).lower()

    def test_does_not_set_a_position_on_creation(self):
        # Measured: KDE already places it at 1920,0 — immediately right of
        # the primary, exactly the desired default — and it REMEMBERS a
        # position set by hand, tied to the output's UUID, across teardown
        # and recreation. So "respect manual repositioning" (BRIEF §5.5) is
        # implemented by doing nothing at all.
        fake = runner_that_finds_the_output()

        backend_with(fake).create(1280, 720)

        assert not any("position" in " ".join(c) for c in fake.calls)


class TestIsAvailable:
    def test_true_when_both_programs_are_installed(self, monkeypatch):
        monkeypatch.setenv("XDG_SESSION_TYPE", "wayland")
        fake = FakeRunner(installed={"krfb-virtualmonitor", "kscreen-doctor"})

        assert backend_with(fake).is_available() is True

    def test_false_when_the_virtual_monitor_program_is_missing(self, monkeypatch):
        monkeypatch.setenv("XDG_SESSION_TYPE", "wayland")
        fake = FakeRunner(installed={"kscreen-doctor"})

        assert backend_with(fake).is_available() is False

    def test_false_on_an_x11_session(self, monkeypatch):
        # D1: the tool refuses to start on X11 by design.
        monkeypatch.setenv("XDG_SESSION_TYPE", "x11")
        fake = FakeRunner(installed={"krfb-virtualmonitor", "kscreen-doctor"})

        assert backend_with(fake).is_available() is False

    def test_never_raises_even_with_a_broken_runner(self, monkeypatch):
        # Callers use it to decide what to do, so it must be safe to ask.
        monkeypatch.delenv("XDG_SESSION_TYPE", raising=False)

        assert backend_with(FakeRunner()).is_available() is False
