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


def test_status_reports_the_url_and_pin_before_a_client_connects(tmp_path, monkeypatch):
    # on_ready fires immediately after the web server starts, before
    # first_light.run() enters the client-wait step -- so status reports
    # the URL and PIN even without any client ever connecting (D30).
    # The timeout error is set later, but ready is already True.
    monkeypatch.setenv("XDG_SESSION_TYPE", "wayland")
    socket_path = tmp_path / "monlet.sock"
    fake = runner_that_finds_the_output()
    fake.installed = {"krfb-virtualmonitor", "kscreen-doctor"}
    backend = backend_with(fake)

    server = DaemonThread(
        make_daemon_coro(socket_path, backend, fake, FakeBridgeModule())
    )
    try:
        # Poll until ready=True -- on_ready fires right after server start,
        # well before the 0.1s connect_timeout.
        reply = poll_status_until(socket_path, lambda r: r["data"]["ready"])
        assert reply["data"]["url"] is not None
        assert reply["data"]["url"].startswith("http://")
        assert reply["data"]["pin"] is not None
        assert len(reply["data"]["pin"]) == 4
    finally:
        ipc.send_command(socket_path, {"cmd": "off"})
        server.join()

    assert backend.get_output_name() is None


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
    # No client ever connected, so no bridge was ever started — stop()
    # should never have been called on the bridge module.
    assert fake_bridge.started is False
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
