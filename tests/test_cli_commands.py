"""cli_commands.py — the on/off/status/forget/toggle logic cli.py dispatches to.

Never touches a real socket or a real daemon process: send_command and
Runner are both injected, so these tests prove the SEQUENCE of calls (spawn
then poll then print) without needing daemon.py running anywhere. The
daemon side of the real protocol is already proven by test_daemon.py; the
"spawn a real process and it really answers" path is
scripts/daemon-verify.py's job, by hand, same division as first_light.py.
"""

from __future__ import annotations

from monlet import cli_commands, ipc
from monlet.runner import FakeRunner

_NOT_RUNNING = object()  # sentinel: this queued step means "raise IPCError"


class _FakeSendCommand:
    """Returns each queued reply in turn. A queued _NOT_RUNNING raises
    IPCError instead, simulating "nothing is listening" for that one call.
    """

    def __init__(self, replies=None):
        self.replies = list(replies or [])
        self.calls = []

    def __call__(self, socket_path, command, *, timeout=5.0):
        self.calls.append(command)
        step = self.replies.pop(0) if self.replies else _NOT_RUNNING
        if step is _NOT_RUNNING:
            raise ipc.IPCError("nothing listening")
        return step


def _ready_reply(url="http://1.2.3.4:7842/x", pin="0042"):
    return {
        "ok": True,
        "data": {"ready": True, "url": url, "pin": pin, "error": None},
    }


def _not_ready_reply():
    return {
        "ok": True,
        "data": {"ready": False, "url": None, "pin": None, "error": None},
    }


def _error_reply(message):
    return {
        "ok": True,
        "data": {"ready": False, "url": None, "pin": None, "error": message},
    }


def test_on_spawns_the_daemon_and_reports_the_url_once_ready():
    fake_runner = FakeRunner()
    send_command = _FakeSendCommand(
        replies=[_NOT_RUNNING, _not_ready_reply(), _ready_reply()]
    )

    exit_code = cli_commands.cmd_on(
        fake_runner, send_command=send_command, poll_interval=0
    )

    assert exit_code == 0
    assert fake_runner.spawns  # the daemon was spawned


def test_on_prints_the_pairing_pin_alongside_the_qr(capsys):
    # PIN display is cosmetic-only so far (docs/ROADMAP.md M6) -- nothing
    # checks it yet -- but it must reach the terminal the same run the QR
    # does, since typing the PIN is the fallback for a device that can't
    # scan (docs/BRIEF.md Sec5.6).
    fake_runner = FakeRunner()
    send_command = _FakeSendCommand(replies=[_NOT_RUNNING, _ready_reply(pin="1234")])

    exit_code = cli_commands.cmd_on(
        fake_runner, send_command=send_command, poll_interval=0
    )

    assert exit_code == 0
    assert "1234" in capsys.readouterr().out


def test_on_does_not_spawn_a_second_daemon_if_one_is_already_running():
    fake_runner = FakeRunner()
    send_command = _FakeSendCommand(replies=[_ready_reply()])

    exit_code = cli_commands.cmd_on(fake_runner, send_command=send_command)

    assert exit_code == 0
    assert fake_runner.spawns == []


def test_on_reports_a_daemon_side_error_and_exits_nonzero():
    fake_runner = FakeRunner()
    send_command = _FakeSendCommand(
        replies=[_NOT_RUNNING, _error_reply("not supported here")]
    )

    exit_code = cli_commands.cmd_on(
        fake_runner, send_command=send_command, poll_interval=0
    )

    assert exit_code != 0


def test_off_reports_not_running_when_nothing_is_listening():
    send_command = _FakeSendCommand()

    exit_code = cli_commands.cmd_off(send_command=send_command)

    assert exit_code == 0


def test_off_sends_the_off_command():
    send_command = _FakeSendCommand(
        replies=[_ready_reply(), {"ok": True, "data": {"stopping": True}}]
    )

    exit_code = cli_commands.cmd_off(send_command=send_command)

    assert exit_code == 0
    assert send_command.calls == [{"cmd": "status"}, {"cmd": "off"}]


def test_status_reports_not_running_when_nothing_is_listening(capsys):
    send_command = _FakeSendCommand()

    exit_code = cli_commands.cmd_status(send_command=send_command)

    assert exit_code == 0
    assert "not running" in capsys.readouterr().out.lower()


def test_forget_reports_an_error_when_nothing_is_listening():
    send_command = _FakeSendCommand()

    exit_code = cli_commands.cmd_forget(send_command=send_command)

    assert exit_code != 0


def test_toggle_turns_on_when_nothing_is_running():
    fake_runner = FakeRunner()
    send_command = _FakeSendCommand(
        replies=[_NOT_RUNNING, _NOT_RUNNING, _ready_reply()]
    )

    exit_code = cli_commands.cmd_toggle(
        fake_runner, send_command=send_command, poll_interval=0
    )

    assert exit_code == 0
    assert fake_runner.spawns  # turned on


def test_toggle_turns_off_when_something_is_running():
    fake_runner = FakeRunner()
    send_command = _FakeSendCommand(
        replies=[
            _ready_reply(),  # toggle's own check
            _ready_reply(),  # cmd_off's own check
            {"ok": True, "data": {"stopping": True}},
        ]
    )

    exit_code = cli_commands.cmd_toggle(fake_runner, send_command=send_command)

    assert exit_code == 0
    assert fake_runner.spawns == []  # never turned on
    assert send_command.calls[-1] == {"cmd": "off"}
