"""Tests for the runner module.

These tests are allowed to run REAL commands, but only harmless, universally
available ones (`echo`, `true`, `false`). They must never run a display
command. See .opencode/skills/display-safety/SKILL.md.
"""

from __future__ import annotations

import dataclasses

import pytest

from monlet.runner import CommandNotFound, FakeRunner, Result, Runner


class TestResult:
    def test_ok_is_true_for_zero_exit(self):
        r = Result(command=["true"], returncode=0, stdout="", stderr="")
        assert r.ok is True

    def test_ok_is_false_for_nonzero_exit(self):
        r = Result(command=["false"], returncode=1, stdout="", stderr="")
        assert r.ok is False

    def test_result_is_immutable(self):
        # A Result records the past; rewriting it would be a bug.
        r = Result(command=["true"], returncode=0, stdout="", stderr="")
        with pytest.raises(dataclasses.FrozenInstanceError):
            r.returncode = 1  # type: ignore[misc]


class TestRunner:
    def test_captures_stdout(self):
        result = Runner().run(["echo", "hello"])
        assert result.ok
        assert result.stdout.strip() == "hello"

    def test_reports_failure_without_raising(self):
        # By default a failed command is reported, not raised: callers usually
        # want to inspect the failure rather than handle an exception.
        result = Runner().run(["false"])
        assert not result.ok
        assert result.returncode != 0

    def test_check_raises_on_failure(self):
        with pytest.raises(RuntimeError):
            Runner().run(["false"], check=True)

    def test_missing_program_raises_command_not_found(self):
        # A distinct error type, because "not installed" needs a very different
        # message from "ran and failed".
        with pytest.raises(CommandNotFound):
            Runner().run(["monlet-definitely-not-a-real-program"])

    def test_empty_command_is_rejected(self):
        with pytest.raises(ValueError):
            Runner().run([])

    def test_arguments_are_not_shell_interpreted(self):
        # The list form means no shell, so this is literal text, not a command
        # substitution. If this ever prints something else, we have a shell
        # injection bug.
        result = Runner().run(["echo", "$(whoami)"])
        assert result.stdout.strip() == "$(whoami)"

    def test_timeout_reports_failure_rather_than_crashing(self):
        result = Runner().run(["sleep", "5"], timeout=0.1)
        assert not result.ok
        assert result.returncode == 124
        assert "timed out" in result.stderr

    def test_which_finds_a_real_program(self):
        assert Runner().which("sh") is not None

    def test_which_returns_none_for_missing_program(self):
        assert Runner().which("monlet-definitely-not-a-real-program") is None

    def test_env_overrides_are_visible_to_the_command(self):
        # --recover needs to set WAYLAND_DISPLAY for kscreen-doctor when it
        # runs over SSH, where the shell doesn't have it set. This confirms
        # the override actually reaches the child process.
        result = Runner().run(
            ["sh", "-c", "echo $MONLET_TEST_VAR"], env={"MONLET_TEST_VAR": "hello"}
        )
        assert result.stdout.strip() == "hello"

    def test_env_override_does_not_erase_the_rest_of_the_environment(self):
        # Merging over os.environ, not replacing it — PATH etc. must survive,
        # or "sh" itself might not even be found.
        result = Runner().run(
            ["sh", "-c", "echo $PATH"], env={"MONLET_TEST_VAR": "hello"}
        )
        assert result.stdout.strip() != ""


class TestFakeRunner:
    """The fake is what keeps the test suite away from the real display."""

    def test_records_every_call(self):
        fake = FakeRunner()
        fake.run(["kscreen-doctor", "-o"])
        fake.run(["krfb-virtualmonitor", "--port", "5905"])

        assert fake.calls == [
            ["kscreen-doctor", "-o"],
            ["krfb-virtualmonitor", "--port", "5905"],
        ]

    def test_returns_success_by_default(self):
        assert FakeRunner().run(["anything"]).ok

    def test_returns_queued_results_in_order(self):
        fake = FakeRunner(
            results=[
                Result(command=[], returncode=0, stdout="first", stderr=""),
                Result(command=[], returncode=1, stdout="", stderr="second"),
            ]
        )
        assert fake.run(["a"]).stdout == "first"
        assert fake.run(["b"]).stderr == "second"

    def test_check_raises_on_queued_failure(self):
        fake = FakeRunner(
            results=[Result(command=[], returncode=1, stdout="", stderr="boom")]
        )
        with pytest.raises(RuntimeError):
            fake.run(["failing-command"], check=True)

    def test_which_reports_only_configured_programs(self):
        fake = FakeRunner(installed={"kscreen-doctor"})
        assert fake.which("kscreen-doctor") == "/usr/bin/kscreen-doctor"
        assert fake.which("krfb-virtualmonitor") is None

    def test_does_not_execute_anything(self):
        # The whole point: a command that would fail loudly if actually run
        # returns a clean success, because nothing ran.
        fake = FakeRunner()
        assert fake.run(["false"]).ok

    def test_has_the_same_shape_as_the_real_runner(self):
        # If these drift apart, tests pass against a fake that no longer
        # resembles production, which is worse than having no fake at all.
        for name in ("run", "which"):
            assert hasattr(Runner, name)
            assert hasattr(FakeRunner, name)

    def test_records_the_env_passed_to_each_call(self):
        # A separate parallel list, not folded into `calls`, so every
        # existing `fake.calls == [...]` assertion in the test suite keeps
        # working unchanged.
        fake = FakeRunner()
        fake.run(["kscreen-doctor", "-o"])
        fake.run(["kscreen-doctor", "-j"], env={"WAYLAND_DISPLAY": "wayland-0"})

        assert fake.envs == [None, {"WAYLAND_DISPLAY": "wayland-0"}]
