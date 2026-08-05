"""Tests for resizing, moving and destroying the virtual monitor.

Split from tests/test_kde_wayland.py to stay under the 200-line cap. Creation
and snapshot safety live there; this file covers what happens afterwards.

Everything uses FakeRunner. Helpers are in tests/conftest.py.
"""

from __future__ import annotations

import pytest

from conftest import backend_with, outputs_json, runner_that_finds_the_output
from monlet.display.base import DisplayError
from monlet.runner import FakeRunner, Result


def a_created_backend(fake: FakeRunner):
    """A backend that has already created its virtual monitor.

    Clears the recorded calls AND any results left over from setup, so each
    test controls exactly what the next command returns. Appending to a queue
    that still holds unused successes would mean a queued failure is never
    reached — which silently turned two of these tests green when they should
    have been red.
    """
    backend = backend_with(fake)
    backend.create(1280, 720)
    fake.calls.clear()
    fake.results.clear()
    return backend


def queue_results(fake: FakeRunner, *payloads: str) -> None:
    """Replace the pending results so the NEXT calls return `payloads`."""
    fake.results.clear()
    fake.results.extend(
        Result(command=[], returncode=0, stdout=p, stderr="") for p in payloads
    )


def queue_output_gone(fake: FakeRunner, times: int = 8) -> None:
    """Make the next kscreen-doctor calls report our output as absent."""
    queue_results(fake, *[outputs_json("HDMI-A-1")] * times)


class TestSetMode:
    def test_registers_the_custom_mode_then_switches_to_it(self):
        # BOTH commands are required and they use DIFFERENT syntaxes:
        #   addCustomMode.1920.1080.60000.full   dots, and mHz
        #   mode.1920x1080@60                    WxH@Hz
        # addCustomMode only REGISTERS a mode; a .mode. call must follow to
        # actually switch to it. Confirmed by direct test — easy to mix up.
        fake = runner_that_finds_the_output(extra=12)
        backend = a_created_backend(fake)

        backend.set_mode(1920, 1080)

        joined = [" ".join(c) for c in fake.calls]
        assert any("addCustomMode.1920.1080.60000.full" in c for c in joined)
        assert any("mode.1920x1080@60" in c for c in joined)

    def test_add_custom_mode_comes_before_the_switch(self):
        # Order matters: switching to a mode that was never registered fails.
        fake = runner_that_finds_the_output(extra=12)
        backend = a_created_backend(fake)

        backend.set_mode(1920, 1080)

        joined = [" ".join(c) for c in fake.calls]
        add = next(i for i, c in enumerate(joined) if "addCustomMode" in c)
        switch = next(i for i, c in enumerate(joined) if ".mode.1920x1080@60" in c)
        assert add < switch

    def test_uses_the_output_name_kde_actually_created(self):
        fake = runner_that_finds_the_output(extra=12)
        backend = a_created_backend(fake)

        backend.set_mode(1920, 1080)

        assert all("Virtual-monlet" in " ".join(c) for c in fake.calls)

    def test_returns_false_when_the_command_fails(self):
        fake = runner_that_finds_the_output(extra=12)
        backend = a_created_backend(fake)
        # a_created_backend cleared the queue, so this failure really is the
        # next result returned rather than sitting behind unused successes.
        fake.results.append(
            Result(command=[], returncode=1, stdout="", stderr="mode rejected")
        )

        assert backend.set_mode(999, 999) is False

    def test_fails_clearly_when_nothing_has_been_created(self):
        with pytest.raises(DisplayError):
            backend_with(FakeRunner()).set_mode(1920, 1080)


class TestSetPosition:
    def test_sets_the_position(self):
        fake = runner_that_finds_the_output(extra=12)
        backend = a_created_backend(fake)

        backend.set_position(1920, 0)

        joined = [" ".join(c) for c in fake.calls]
        assert any("position.1920,0" in c for c in joined)

    @pytest.mark.parametrize("x,y", [(-1920, 0), (0, -1080), (-1, -1)])
    def test_rejects_negative_coordinates_before_running_anything(self, x, y):
        # Measured: kscreen-doctor refuses these outright with "Position of
        # enabled output ... is negative". Catching it here gives a message
        # that explains the fix (move the PRIMARY's origin instead) rather
        # than passing a raw failure through.
        fake = runner_that_finds_the_output(extra=12)
        backend = a_created_backend(fake)

        with pytest.raises(ValueError) as excinfo:
            backend.set_position(x, y)

        assert fake.calls == [], "ran a command despite invalid input"
        assert "negative" in str(excinfo.value).lower()

    def test_the_negative_error_explains_the_workaround(self):
        # A message that only says "no" leaves the user stuck.
        fake = runner_that_finds_the_output(extra=12)
        backend = a_created_backend(fake)

        with pytest.raises(ValueError) as excinfo:
            backend.set_position(-1920, 0)

        assert "primary" in str(excinfo.value).lower()

    def test_fails_clearly_when_nothing_has_been_created(self):
        with pytest.raises(DisplayError):
            backend_with(FakeRunner()).set_position(0, 0)


class TestDestroy:
    def test_stops_the_process_and_forgets_the_output(self):
        fake = runner_that_finds_the_output(extra=4)
        backend = backend_with(fake)
        backend.create(1280, 720)
        queue_output_gone(fake)

        assert backend.destroy() is True
        assert backend.get_output_name() is None

    def test_destroy_is_safe_when_nothing_was_created(self):
        # Teardown runs on the error path too, where the state is unknown.
        assert backend_with(FakeRunner()).destroy() is True

    def test_destroy_twice_is_safe(self):
        fake = runner_that_finds_the_output(extra=12)
        backend = backend_with(fake)
        backend.create(1280, 720)
        queue_output_gone(fake)

        assert backend.destroy() is True
        assert backend.destroy() is True

    def test_reports_failure_if_the_output_lingers(self):
        # KWin normally tears it down within a second, even on SIGKILL
        # (RESEARCH.md Block F). If it somehow does not, say so rather than
        # claiming success — the user needs to know to run --recover.
        fake = runner_that_finds_the_output(extra=40)
        backend = backend_with(fake)
        backend.create(1280, 720)
        # Every later poll keeps reporting the output as still present.

        assert backend.destroy() is False

    def test_a_new_monitor_can_be_created_after_a_destroy(self):
        # create -> destroy -> create is the loop the M4 "done when" bar
        # runs ten times, so a stale internal name must not block it.
        fake = runner_that_finds_the_output(extra=12)
        backend = backend_with(fake)
        backend.create(1280, 720)
        queue_output_gone(fake, times=4)
        backend.destroy()
        queue_results(fake, *[outputs_json("HDMI-A-1", "Virtual-monlet")] * 6)

        assert backend.create(1280, 720) == "Virtual-monlet"
