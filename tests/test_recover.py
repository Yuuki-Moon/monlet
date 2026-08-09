"""Tests for recover.run_recovery() — the happy-path steps.

Every test uses FakeRunner, never a real subprocess or real display command.
See .opencode/skills/display-safety/SKILL.md. Degrade-gracefully (partial
failure) cases live in tests/test_recover_degraded.py — kept apart so each
file stays small. Shared fixtures/helpers are in tests/conftest.py.
"""

from __future__ import annotations

from conftest import a_snapshot, joined_calls
from monlet import recover, state
from monlet.runner import FakeRunner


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

    def test_kills_a_stray_orphaned_daemon_too(self):
        # Found live (2026-08-09, M5 verification): --recover force-killing
        # krfb-virtualmonitor out from under a running daemon orphans the
        # daemon itself -- it keeps holding the socket and reporting
        # "running" for a screen that no longer exists. The daemon process
        # (`python -m monlet _run-daemon`) is not display-mutating and was
        # never in STRAY_PROCESS_PATTERNS, so this genuinely wasn't cleaned
        # up before this test existed.
        state.write(a_snapshot())
        fake = FakeRunner()

        recover.run_recovery(fake)

        joined = joined_calls(fake)
        assert any("pkill" in c and "_run-daemon" in c for c in joined)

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

    def test_kscreen_doctor_calls_use_the_snapshot_wayland_display(self):
        # kscreen-doctor needs WAYLAND_DISPLAY to reach the compositor. Over
        # SSH the shell running --recover usually doesn't have it set, so we
        # reuse the value recorded at capture time instead of guessing.
        state.write(a_snapshot(wayland_display="wayland-0"))
        fake = FakeRunner()

        recover.run_recovery(fake)

        for call, env in zip(fake.calls, fake.envs, strict=True):
            if call[0] == "kscreen-doctor":
                assert env == {"WAYLAND_DISPLAY": "wayland-0"}

    def test_no_env_override_when_snapshot_predates_this_field(self):
        # An old snapshot (or one from state.Snapshot()'s default) has no
        # recorded WAYLAND_DISPLAY. Recovery must still run using whatever
        # the current shell already has, not crash or force an empty env.
        state.write(a_snapshot(wayland_display=None))
        fake = FakeRunner()

        recover.run_recovery(fake)

        for call, env in zip(fake.calls, fake.envs, strict=True):
            if call[0] == "kscreen-doctor":
                assert env is None
