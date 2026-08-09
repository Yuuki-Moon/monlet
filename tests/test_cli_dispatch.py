"""cli.py's dispatch -- proves main() reaches cli_commands, not a stub.

cli_commands.py's own tests (test_cli_commands.py) already prove the
spawn-poll-print logic works in isolation with everything injected. What's
checked HERE is narrower: that cli.main() actually routes each real command
to it, using real ipc.send_command against a real (empty) socket path in
tmp_path -- nothing is listening, so every one of these takes the
"not running" branch, which is enough to prove routing without needing a
real daemon process anywhere.
"""

from __future__ import annotations

from monlet import cli
from monlet.runner import FakeRunner


def test_on_off_status_forget_all_report_not_running(capsys, tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(tmp_path / "run"))
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    fake = FakeRunner()

    assert cli.main(["off"], runner=fake) == 0
    assert "not running" in capsys.readouterr().out.lower()

    assert cli.main(["status"], runner=fake) == 0
    assert "not running" in capsys.readouterr().out.lower()

    assert cli.main(["forget"], runner=fake) != 0

    assert fake.spawns == []  # none of these ever start a daemon


def test_no_arguments_toggles_and_spawns_the_daemon(tmp_path, monkeypatch):
    # Nothing is running, so toggle takes the "turn on" branch -- proves
    # cli.main() reaches cmd_toggle(), not the old "toggle not implemented"
    # stub message. READY_TIMEOUT is shrunk so this test doesn't wait the
    # real 15s for a reply that will never come (nothing answers a fake
    # spawn) -- the point here is only that a daemon got spawned at all.
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(tmp_path / "run"))
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    fake = FakeRunner()

    from monlet import cli_commands

    monkeypatch.setattr(cli_commands, "READY_TIMEOUT", 0.05)
    monkeypatch.setattr(cli_commands, "POLL_INTERVAL", 0.01)

    exit_code = cli.main([], runner=fake)

    assert exit_code != 0  # timed out waiting -- nothing real is listening
    assert fake.spawns  # but it did try to start the daemon
