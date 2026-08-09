"""Smoke tests — proves the package imports and the tooling is wired up.

If these fail, nothing else in the suite means anything.
"""

from __future__ import annotations

import monlet
from monlet import cli, config, paths
from monlet.runner import FakeRunner


def test_package_imports_and_has_a_version():
    assert monlet.__version__
    assert monlet.APP_NAME == "monlet"


def test_cli_parser_builds():
    parser = cli.build_parser()
    assert parser.prog == "monlet"


def test_cli_accepts_every_documented_command():
    # The commands from docs/BRIEF.md §5.2, plus first-light (M4.5, not in
    # the original brief -- added later, see docs/ROADMAP.md).
    parser = cli.build_parser()
    for command in ("on", "off", "status", "forget", "config", "first-light"):
        assert parser.parse_args([command]).command == command


def test_cli_accepts_recover_flag():
    assert cli.build_parser().parse_args(["--recover"]).recover is True


def test_cli_with_no_arguments_means_toggle():
    assert cli.build_parser().parse_args([]).command is None


def test_unimplemented_commands_exit_nonzero(capsys):
    # config is still a stub (M7, the wizard) -- on/off/status/forget/toggle
    # are real now (M5), so this checks the one command that genuinely
    # isn't built yet. Stubs must fail honestly rather than pretending to
    # have worked.
    assert cli.main(["config"]) != 0
    assert "not implemented" in capsys.readouterr().err


def test_first_light_dispatches_to_the_real_command_not_the_stub(capsys, monkeypatch):
    # first-light is real (M4.5), unlike "config" above -- this proves
    # cli.main() actually reaches first_light_cli.cmd_first_light() instead
    # of falling through to the generic "not implemented" stub message.
    # Cleared XDG_CURRENT_DESKTOP/XDG_SESSION_TYPE so registry.detect_
    # backend() reliably raises UnsupportedEnvironment regardless of what
    # machine this test runs on -- the point here is dispatch, not a real
    # backend, and this keeps the test fast and independent of the
    # development machine's own session.
    monkeypatch.delenv("XDG_CURRENT_DESKTOP", raising=False)
    monkeypatch.delenv("XDG_SESSION_TYPE", raising=False)

    exit_code = cli.main(["first-light"])

    assert exit_code != 0
    assert "not implemented" not in capsys.readouterr().err


def test_recover_flag_runs_recovery_and_prints_the_report(
    capsys, tmp_path, monkeypatch
):
    # --recover shares no code path with the daemon on purpose -- it must
    # work even if monletd is dead. An injectable runner keeps this test
    # off the real display, per .opencode/skills/display-safety/SKILL.md.
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(tmp_path / "run"))
    fake = FakeRunner()

    exit_code = cli.main(["--recover"], runner=fake)

    assert exit_code == 0
    assert "recovery finished" in capsys.readouterr().out.lower()


def test_config_defaults_are_sane():
    c = config.load()
    # The port is fixed, never randomised: the remembered-device feature
    # depends on the URL staying the same. See docs/BRIEF.md §5.9.
    assert c.port == 7842
    assert c.max_long_edge == 1920
    assert c.remember_device is True
    # A vanished client gets longer to return than a client that never arrived.
    assert c.reconnect_timeout > c.connect_timeout


def test_paths_follow_xdg_layout(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(tmp_path / "run"))

    assert paths.config_file().name == "config.toml"
    assert paths.config_file().parent.name == "monlet"
    assert paths.log_file().name == "monlet.log"
    assert paths.socket_file().suffix == ".sock"


def test_runtime_dir_falls_back_when_unset(tmp_path, monkeypatch):
    # XDG_RUNTIME_DIR is absent in some SSH sessions, and --recover must still
    # work there. It must fall back rather than crash.
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    monkeypatch.delenv("XDG_RUNTIME_DIR", raising=False)

    assert paths.runtime_dir() == paths.state_dir()


def test_snapshot_is_separate_from_config():
    # The snapshot must stay readable and rewritable during a broken-display
    # emergency; mixing it with settings is asking for trouble (§5.6).
    assert paths.snapshot_file() != paths.config_file()
