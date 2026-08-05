"""Tests for FakeRunner.spawn() — the fake half of the spawn story.

The fake is what keeps the test suite away from a real virtual monitor. If it
drifts out of shape with the real Runner, tests pass against something that no
longer resembles production, which is worse than having no fake at all.

Split from tests/test_spawn.py to stay under the 200-line cap.
"""

from __future__ import annotations

import pytest

from monlet.runner import FakeRunner, Runner


class TestFakeRunnerSpawn:
    def test_records_every_spawn_without_executing_anything(self):
        fake = FakeRunner()

        fake.spawn(["krfb-virtualmonitor", "--name", "monlet"])

        assert fake.spawns == [["krfb-virtualmonitor", "--name", "monlet"]]

    def test_spawns_are_recorded_separately_from_run_calls(self):
        # Kept apart so existing `fake.calls == [...]` assertions elsewhere in
        # the suite keep working unchanged.
        fake = FakeRunner()

        fake.run(["kscreen-doctor", "-j"])
        fake.spawn(["krfb-virtualmonitor"])

        assert fake.calls == [["kscreen-doctor", "-j"]]
        assert fake.spawns == [["krfb-virtualmonitor"]]

    def test_records_the_env_passed_to_each_spawn(self):
        fake = FakeRunner()

        fake.spawn(["krfb-virtualmonitor"], env={"WAYLAND_DISPLAY": "wayland-0"})

        assert fake.spawn_envs == [{"WAYLAND_DISPLAY": "wayland-0"}]

    def test_returns_something_that_looks_running(self):
        fake = FakeRunner()

        spawned = fake.spawn(["krfb-virtualmonitor"])

        assert spawned.pid > 0
        assert spawned.is_running() is True

    def test_terminate_marks_it_stopped(self):
        fake = FakeRunner()
        spawned = fake.spawn(["krfb-virtualmonitor"])

        assert spawned.terminate() is True
        assert spawned.is_running() is False

    def test_each_spawn_gets_a_distinct_pid(self):
        # Two identical commands must not look like the same process, or
        # --recover could kill one PID and believe it had handled both.
        fake = FakeRunner()

        first = fake.spawn(["krfb-virtualmonitor"])
        second = fake.spawn(["krfb-virtualmonitor"])

        assert first.pid != second.pid

    def test_can_be_told_to_fail_to_start(self):
        # krfb-virtualmonitor prints NOTHING to stdout/stderr on failure —
        # its errors go only to `journalctl --user` (RESEARCH.md). So "it
        # died immediately" is the only signal the backend gets, and it has
        # to be reproducible in a test.
        fake = FakeRunner(spawn_fails=True)

        spawned = fake.spawn(["krfb-virtualmonitor"])

        assert spawned.is_running() is False

    def test_empty_command_is_rejected_like_the_real_runner(self):
        with pytest.raises(ValueError):
            FakeRunner().spawn([])

    def test_has_the_same_shape_as_the_real_runner(self):
        for name in ("run", "which", "spawn"):
            assert hasattr(Runner, name)
            assert hasattr(FakeRunner, name)
