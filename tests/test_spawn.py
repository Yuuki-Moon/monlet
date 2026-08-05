"""Tests for Runner.spawn() — starting long-running processes.

`run()` waits for a command to finish. krfb-virtualmonitor never finishes —
it runs until we stop it, and we must record its PID so --recover can kill it.
That is a different job, so it gets its own function and its own tests.

These tests run REAL processes, but only harmless universally-available ones
(`sleep`, `sh`, `true`). They must never run a display command. See
.opencode/skills/display-safety/SKILL.md. FakeRunner.spawn() is covered in
tests/test_spawn_fake.py — split to stay under the 200-line cap.
"""

from __future__ import annotations

import os
import time

import pytest

from monlet.runner import CommandNotFound, Runner


def wait_until(predicate, timeout: float = 3.0) -> bool:
    """Poll `predicate` until it is true or `timeout` passes.

    Polling, not a blind sleep: a fixed sleep is either a race on a slow
    machine or wasted time on a fast one. Same reasoning as waiting for the
    virtual output to register (RESEARCH.md, Block C).
    """
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(0.02)
    return False


class TestRunnerSpawn:
    def test_returns_a_running_process_with_a_real_pid(self):
        spawned = Runner().spawn(["sleep", "30"])
        try:
            assert spawned.pid > 0
            assert spawned.is_running() is True
        finally:
            spawned.terminate()

    def test_records_the_command_it_started(self):
        spawned = Runner().spawn(["sleep", "30"])
        try:
            assert spawned.command == ["sleep", "30"]
        finally:
            spawned.terminate()

    def test_terminate_stops_the_process(self):
        spawned = Runner().spawn(["sleep", "30"])

        assert spawned.terminate() is True
        assert spawned.is_running() is False

    def test_terminate_sends_sigterm_specifically_not_sigint(self, tmp_path):
        # RESEARCH.md Block C: krfb-virtualmonitor explicitly IGNORES SIGINT
        # (confirmed via the SigIgn bitmap in /proc/<pid>/status, where
        # `kill -INT` had zero effect). A stop built on SIGINT would silently
        # do nothing. See docs/DECISIONS.md D5.
        #
        # This asserts on WHICH SIGNAL ARRIVED, not merely that the process
        # died. That distinction is the whole test: terminate() escalates to
        # SIGKILL if the first signal doesn't work, so a version that wrongly
        # sent SIGINT would still end up killing the process and still return
        # True. Only the signal itself tells the two apart.
        got = tmp_path / "signal.txt"
        ready = tmp_path / "ready.txt"
        script = (
            f"trap 'echo TERM > {got}; exit 0' TERM; "  # record SIGTERM
            "trap '' INT; "  # ignore SIGINT, exactly like krfb does
            f"echo yes > {ready}; "  # only now are both traps installed
            "while true; do sleep 0.05; done"
        )
        spawned = Runner().spawn(["sh", "-c", script])
        try:
            # Wait for the traps to be in place. Signalling before that is a
            # race: the shell would die of an untrapped SIGINT and the test
            # would pass for entirely the wrong reason. (It did, at first.)
            assert wait_until(lambda: ready.exists()), "child never started"

            assert spawned.terminate() is True
            assert wait_until(lambda: got.exists() and got.read_text().strip())
            assert got.read_text().strip() == "TERM"
        finally:
            spawned.terminate()

    def test_terminate_escalates_to_sigkill_when_sigterm_is_ignored(self):
        # SIGTERM can be ignored too. RESEARCH.md measured that even SIGKILL
        # leaves the display byte-identical to baseline, because KWin tears
        # the virtual output down as soon as the owning process dies — so
        # escalating is safe rather than a last-resort gamble.
        spawned = Runner().spawn(["sh", "-c", "trap '' TERM; exec sleep 30"])

        assert spawned.terminate(timeout=0.5) is True
        assert spawned.is_running() is False

    def test_is_running_becomes_false_when_the_process_exits_by_itself(self):
        # A crashed krfb-virtualmonitor must be detectable, not assumed alive.
        spawned = Runner().spawn(["true"])

        assert wait_until(lambda: not spawned.is_running())

    def test_terminate_on_an_already_dead_process_succeeds_quietly(self):
        # Teardown runs on the error path too, where the process may already
        # be gone. That is a normal outcome, not a failure.
        spawned = Runner().spawn(["true"])
        wait_until(lambda: not spawned.is_running())

        assert spawned.terminate() is True

    def test_missing_program_raises_command_not_found(self):
        # Same distinct error type as run(): "not installed" needs a very
        # different message from "started and then died".
        with pytest.raises(CommandNotFound):
            Runner().spawn(["monlet-definitely-not-a-real-program"])

    def test_empty_command_is_rejected(self):
        with pytest.raises(ValueError):
            Runner().spawn([])

    def test_arguments_are_not_shell_interpreted(self, tmp_path):
        # The list form means no shell is involved, so this stays literal
        # text. If it ever expands, we have a shell injection bug.
        target = tmp_path / "out.txt"
        spawned = Runner().spawn(["sh", "-c", f"echo '$(whoami)' > {target}"])
        try:
            assert wait_until(lambda: target.exists())
            assert target.read_text().strip() == "$(whoami)"
        finally:
            spawned.terminate()

    def test_env_overrides_reach_the_child(self, tmp_path):
        # krfb-virtualmonitor needs WAYLAND_DISPLAY for the same reason
        # kscreen-doctor does (docs/DECISIONS.md D18).
        target = tmp_path / "env.txt"
        spawned = Runner().spawn(
            ["sh", "-c", f"echo $MONLET_TEST_VAR > {target}"],
            env={"MONLET_TEST_VAR": "hello"},
        )
        try:
            assert wait_until(lambda: target.exists() and target.read_text().strip())
            assert target.read_text().strip() == "hello"
        finally:
            spawned.terminate()

    def test_env_override_does_not_erase_the_rest_of_the_environment(self, tmp_path):
        # Merged over os.environ, not replacing it — without PATH the child
        # might not even find `sh`.
        target = tmp_path / "path.txt"
        spawned = Runner().spawn(
            ["sh", "-c", f"echo $PATH > {target}"], env={"MONLET_TEST_VAR": "x"}
        )
        try:
            assert wait_until(lambda: target.exists() and target.read_text().strip())
        finally:
            spawned.terminate()

    def test_child_gets_its_own_session_so_a_closed_terminal_does_not_kill_it(self):
        # `monlet on` detaches and the user closes the terminal. If the child
        # shared our process group it would get the terminal's SIGHUP and the
        # virtual monitor would vanish. Its own session prevents that.
        spawned = Runner().spawn(["sleep", "30"])
        try:
            assert os.getpgid(spawned.pid) != os.getpgid(0)
        finally:
            spawned.terminate()
