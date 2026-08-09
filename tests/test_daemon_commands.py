"""daemon.py's command handling -- forget and unknown commands.

Split out of test_daemon.py purely to keep both files under the 200-line
cap. Same scaffolding, from daemon_helpers.py.
"""

from __future__ import annotations

from conftest import backend_with, runner_that_finds_the_output
from daemon_helpers import (
    DaemonThread,
    FakeBridgeModule,
    make_daemon_coro,
    wait_for_ready,
)
from monlet import ipc


def test_forget_is_an_honest_not_implemented_stub(tmp_path, monkeypatch):
    # M6 gives `forget` something real to do (device tokens don't exist
    # until then). Until it does, this must say so honestly rather than
    # silently returning ok=true for a command that did nothing -- see the
    # working agreement's rule against premature-looking success.
    monkeypatch.setenv("XDG_SESSION_TYPE", "wayland")
    socket_path = tmp_path / "monlet.sock"
    fake = runner_that_finds_the_output()
    fake.installed = {"krfb-virtualmonitor", "kscreen-doctor"}
    backend = backend_with(fake)

    server = DaemonThread(
        make_daemon_coro(socket_path, backend, fake, FakeBridgeModule())
    )
    try:
        wait_for_ready(socket_path)
        reply = ipc.send_command(socket_path, {"cmd": "forget"})
        assert reply["ok"] is False
        assert "not implemented" in reply["error"].lower()
    finally:
        ipc.send_command(socket_path, {"cmd": "off"})
        server.join()


def test_unknown_command_returns_an_error_reply(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_SESSION_TYPE", "wayland")
    socket_path = tmp_path / "monlet.sock"
    fake = runner_that_finds_the_output()
    fake.installed = {"krfb-virtualmonitor", "kscreen-doctor"}
    backend = backend_with(fake)

    server = DaemonThread(
        make_daemon_coro(socket_path, backend, fake, FakeBridgeModule())
    )
    try:
        wait_for_ready(socket_path)
        reply = ipc.send_command(socket_path, {"cmd": "not-a-real-command"})
        assert reply["ok"] is False
    finally:
        ipc.send_command(socket_path, {"cmd": "off"})
        server.join()
