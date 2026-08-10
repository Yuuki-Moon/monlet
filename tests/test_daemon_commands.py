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
    poll_status_until,
)
from monlet import auth, ipc


def test_forget_clears_the_remembered_device(tmp_path, monkeypatch):
    # M6 gives `forget` something real to do: device tokens now exist
    # (auth.py), so `forget` should actually clear the stored one instead of
    # returning the old "not implemented" stub reply.
    monkeypatch.setenv("XDG_SESSION_TYPE", "wayland")
    # Redirect auth.py's storage into tmp_path, same pattern as test_auth.py,
    # so this test never touches a real home directory.
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(tmp_path / "run"))
    socket_path = tmp_path / "monlet.sock"
    fake = runner_that_finds_the_output()
    fake.installed = {"krfb-virtualmonitor", "kscreen-doctor"}
    backend = backend_with(fake)

    # A device is already remembered from some earlier pairing.
    auth.store_token("some-remembered-token")

    server = DaemonThread(
        make_daemon_coro(socket_path, backend, fake, FakeBridgeModule())
    )
    try:
        poll_status_until(socket_path, lambda r: r["data"]["error"])
        reply = ipc.send_command(socket_path, {"cmd": "forget"})
        assert reply["ok"] is True
        assert auth.load_token() is None
    finally:
        ipc.send_command(socket_path, {"cmd": "off"})
        server.join()


def test_unknown_command_returns_an_error_reply(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_SESSION_TYPE", "wayland")
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(tmp_path / "run"))
    socket_path = tmp_path / "monlet.sock"
    fake = runner_that_finds_the_output()
    fake.installed = {"krfb-virtualmonitor", "kscreen-doctor"}
    backend = backend_with(fake)

    server = DaemonThread(
        make_daemon_coro(socket_path, backend, fake, FakeBridgeModule())
    )
    try:
        # After the timeout fires, the daemon is listening -- wait for it
        # to settle, then check status before the proper command.
        poll_status_until(socket_path, lambda r: r["data"]["error"])
        reply = ipc.send_command(socket_path, {"cmd": "not-a-real-command"})
        assert reply["ok"] is False
    finally:
        try:
            ipc.send_command(socket_path, {"cmd": "off"})
        except ipc.IPCError:
            pass  # daemon may have already exited
        server.join()
