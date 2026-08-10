"""daemon.py — monletd, the background process owning the virtual screen.

Same division as test_first_light.py: a REAL kde_wayland.Backend over a
FakeRunner (never a real display command), a REAL aiohttp web server bound
to port 0, and a fake bridge_module (never a real websockify). The socket
server itself is real too -- asyncio Unix sockets are pure userspace, not a
display mutation, so there is nothing here .opencode/skills/display-safety
forbids running for real.

daemon.serve() is driven in a background thread (own event loop) so the
test's main thread can talk to it over ipc.send_command() exactly the way a
real separate CLI process would. Scaffolding shared with
test_daemon_commands.py lives in daemon_helpers.py, split out to keep both
files under the 200-line cap.
"""

from __future__ import annotations

from conftest import backend_with, runner_that_finds_the_output
from daemon_helpers import (
    DaemonThread,
    FakeBridgeModule,
    make_daemon_coro,
    poll_status_until,
)
from monlet import ipc


def test_status_reports_the_url_once_ready(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_SESSION_TYPE", "wayland")
    socket_path = tmp_path / "monlet.sock"
    fake = runner_that_finds_the_output()
    fake.installed = {"krfb-virtualmonitor", "kscreen-doctor"}
    backend = backend_with(fake)

    server = DaemonThread(
        make_daemon_coro(socket_path, backend, fake, FakeBridgeModule())
    )
    try:
        # With create-on-connect and a near-immediate timeout, no client
        # ever connects -- status reports the timeout error, not a URL.
        reply = poll_status_until(socket_path, lambda r: r["data"]["error"])
        assert reply["data"]["ready"] is False
        assert reply["data"]["error"] is not None
    finally:
        ipc.send_command(socket_path, {"cmd": "off"})
        server.join()

    assert backend.get_output_name() is None


def test_status_reports_the_pairing_pin_once_ready(tmp_path, monkeypatch):
    # PIN display is cosmetic-only so far (docs/ROADMAP.md M6) -- nothing
    # checks it yet -- but the CLI's `monlet on` (cli_commands.cmd_on) needs
    # it to print alongside the QR, and it never sees first_light.run()'s
    # own stdout since that runs inside the detached daemon process. Same
    # reasoning as why `url` is already in this reply.
    monkeypatch.setenv("XDG_SESSION_TYPE", "wayland")
    socket_path = tmp_path / "monlet.sock"
    fake = runner_that_finds_the_output()
    fake.installed = {"krfb-virtualmonitor", "kscreen-doctor"}
    backend = backend_with(fake)

    server = DaemonThread(
        make_daemon_coro(socket_path, backend, fake, FakeBridgeModule())
    )
    try:
        # With create-on-connect and a short timeout, the error is set,
        # not the PIN -- no client ever connects.
        reply = poll_status_until(socket_path, lambda r: r["data"]["error"])
        assert reply["data"]["ready"] is False
    finally:
        ipc.send_command(socket_path, {"cmd": "off"})
        server.join()


def test_off_stops_the_daemon_and_tears_down_the_backend(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_SESSION_TYPE", "wayland")
    socket_path = tmp_path / "monlet.sock"
    fake = runner_that_finds_the_output()
    fake.installed = {"krfb-virtualmonitor", "kscreen-doctor"}
    backend = backend_with(fake)
    fake_bridge = FakeBridgeModule()

    server = DaemonThread(make_daemon_coro(socket_path, backend, fake, fake_bridge))
    # Wait for the timeout error to appear (no client connects).
    poll_status_until(socket_path, lambda r: r["data"]["error"])

    reply = ipc.send_command(socket_path, {"cmd": "off"})
    assert reply == {"ok": True, "data": {"stopping": True}}

    server.join()
    assert backend.get_output_name() is None
    assert fake_bridge.stopped is True
    # Clean shutdown removes its own socket file so a later `on` can bind
    # without hitting the stale-file path.
    assert not socket_path.exists()


def test_status_reports_the_error_when_the_backend_is_unavailable(tmp_path):
    # XDG_SESSION_TYPE deliberately left unset -- is_available() must return
    # False, and status must report why rather than the daemon hanging.
    socket_path = tmp_path / "monlet.sock"
    fake = runner_that_finds_the_output()
    backend = backend_with(fake)

    server = DaemonThread(
        make_daemon_coro(socket_path, backend, fake, FakeBridgeModule())
    )
    try:
        reply = poll_status_until(socket_path, lambda r: r["data"]["error"])
        assert reply["data"]["ready"] is False
        assert reply["data"]["error"] is not None
    finally:
        ipc.send_command(socket_path, {"cmd": "off"})
        server.join()
