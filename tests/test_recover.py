"""Tests for recover.run_recovery() — the --recover emergency path.

Every test uses FakeRunner, never a real subprocess or real display command.
See .opencode/skills/display-safety/SKILL.md. run_recovery() must never raise
— a broken step still has to let the remaining steps run and still has to
print a report, per docs/BRIEF.md §5.3.
"""

from __future__ import annotations

import pytest

from monlet import recover, state
from monlet.runner import FakeRunner, Result


@pytest.fixture(autouse=True)
def redirect_xdg_dirs(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(tmp_path / "run"))


def a_snapshot(**overrides) -> state.Snapshot:
    """A realistic snapshot: one real output, one leftover virtual one."""
    defaults = dict(
        outputs=[
            state.OutputInfo(
                name="HDMI-A-1",
                enabled=True,
                width=1920,
                height=1080,
                refresh_rate=60,
                mode_name="1920x1080@60",
                x=0,
                y=0,
            ),
            state.OutputInfo(
                name="Virtual-testscreen",
                enabled=True,
                width=1280,
                height=720,
                refresh_rate=60,
                mode_name="1280x720@60",
                x=1920,
                y=0,
            ),
        ],
        pids=[4242],
    )
    defaults.update(overrides)
    return state.Snapshot(**defaults)


def joined_calls(fake: FakeRunner) -> list[str]:
    return [" ".join(c) for c in fake.calls]


class TestNoSnapshot:
    def test_reports_missing_snapshot_without_raising(self):
        fake = FakeRunner()

        report = recover.run_recovery(fake)

        assert any("no snapshot" in line.lower() for line in report)

    def test_still_attempts_stray_process_cleanup_with_no_snapshot(self):
        # Killing stray processes by name doesn't need a snapshot at all —
        # it should still run even when step 1 found nothing.
        fake = FakeRunner()

        recover.run_recovery(fake)

        joined = joined_calls(fake)
        assert any("pkill" in c and "krfb-virtualmonitor" in c for c in joined)
        assert any("pkill" in c and "websockify" in c for c in joined)


class TestFullRecovery:
    def test_kills_every_recorded_pid(self):
        state.write(a_snapshot(pids=[111, 222]))
        fake = FakeRunner()

        recover.run_recovery(fake)

        assert ["kill", "-KILL", "111"] in fake.calls
        assert ["kill", "-KILL", "222"] in fake.calls

    def test_kills_stray_krfb_and_websockify_by_name(self):
        state.write(a_snapshot())
        fake = FakeRunner()

        recover.run_recovery(fake)

        joined = joined_calls(fake)
        assert any("pkill" in c and "krfb-virtualmonitor" in c for c in joined)
        assert any("pkill" in c and "websockify" in c for c in joined)

    def test_restores_mode_and_position_of_real_outputs_only(self):
        state.write(a_snapshot())
        fake = FakeRunner()

        recover.run_recovery(fake)

        joined = joined_calls(fake)
        assert any(
            "output.HDMI-A-1.mode.1920x1080@60" in c
            and "output.HDMI-A-1.position.0,0" in c
            for c in joined
        )
        # The virtual output must never be "restored" — it's not a real
        # monitor, it gets disabled, not reapplied.
        assert not any("output.Virtual-testscreen.mode" in c for c in joined)

    def test_disables_the_virtual_output_from_the_snapshot(self):
        state.write(a_snapshot())
        fake = FakeRunner()

        recover.run_recovery(fake)

        joined = joined_calls(fake)
        assert any("output.Virtual-testscreen.disable" in c for c in joined)

    def test_no_disable_command_sent_when_snapshot_has_no_virtual_output(self):
        only_real = a_snapshot(outputs=[a_snapshot().outputs[0]])
        state.write(only_real)
        fake = FakeRunner()

        recover.run_recovery(fake)

        joined = joined_calls(fake)
        assert not any(".disable" in c for c in joined)

    def test_report_lists_every_step_taken(self):
        state.write(a_snapshot())
        fake = FakeRunner()

        report = recover.run_recovery(fake)

        assert len(report) >= 4
        assert all(isinstance(line, str) for line in report)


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
