"""Tests for recover.run_recovery() degrading gracefully under failure.

Split out from tests/test_recover.py (which covers the happy path) so each
file stays small. See docs/BRIEF.md §5.3: "if step 3 fails it still attempts
steps 4 and 5" — run_recovery() itself must never raise.
"""

from __future__ import annotations

from conftest import a_snapshot, joined_calls
from monlet import recover, state
from monlet.runner import FakeRunner, Result


class TestDegradesGracefully:
    def test_a_failed_restore_command_does_not_block_the_disable_step(self):
        # docs/BRIEF.md §5.3: "if step 3 fails it still attempts steps 4 and 5".
        state.write(a_snapshot())
        fake = FakeRunner(
            results=[
                Result(command=[], returncode=1, stdout="", stderr="boom"),  # kill pid
                Result(
                    command=[], returncode=1, stdout="", stderr="boom"
                ),  # pkill krfb
                Result(
                    command=[], returncode=1, stdout="", stderr="boom"
                ),  # pkill websockify
                Result(
                    command=[], returncode=1, stdout="", stderr="boom"
                ),  # restore mode/pos
            ]
        )

        report = recover.run_recovery(fake)

        joined = joined_calls(fake)
        assert any("output.Virtual-testscreen.disable" in c for c in joined)
        assert any("recovery finished" in line.lower() for line in report)

    def test_an_already_dead_pid_is_reported_not_raised(self):
        state.write(a_snapshot(pids=[999999]))
        fake = FakeRunner(
            results=[
                Result(command=[], returncode=1, stdout="", stderr="No such process")
            ]
        )

        report = recover.run_recovery(fake)

        assert any("999999" in line for line in report)

    def test_run_recovery_never_raises_even_on_total_failure(self):
        # No snapshot, and every single command fails. The function itself
        # must still return a report rather than propagate an exception —
        # this is the whole point of --recover being usable when everything
        # else is broken.
        fake = FakeRunner(
            results=[
                Result(
                    command=[], returncode=1, stdout="", stderr="everything is on fire"
                )
            ]
        )

        report = recover.run_recovery(fake)

        assert isinstance(report, list)
        assert len(report) > 0
