"""ipc.py — the Unix-socket wire protocol the daemon and CLI speak.

Runs a REAL asyncio server in a background thread for these tests -- never a
real display command, never a spawned process, so nothing here needs a fake
runner. This proves send_command() actually round-trips over a real socket,
not just against a mock of one.

send_command() manages its own event loop (asyncio.run(), same reasoning as
first_light_cli.cmd_first_light()) so it can be called as a plain sync
function from cli.py, which has no asyncio of its own. That means it cannot
be called from a coroutine that is already running in an event loop on the
same thread -- so the fake server below runs in a SEPARATE thread, each with
its own event loop, exactly like two real separate processes would.
"""

from __future__ import annotations

import asyncio
import threading

import pytest

from monlet import ipc


class _ServerThread:
    """Runs one asyncio Unix server in a background thread until closed.

    A real daemon and a real CLI are separate processes, each with their own
    event loop. A background thread is the smallest thing that reproduces
    that separation inside a single test process.
    """

    def __init__(self, socket_path, handle):
        self._socket_path = socket_path
        self._handle = handle
        self._loop = asyncio.new_event_loop()
        self._server = None
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._ready = threading.Event()
        self._thread.start()
        self._ready.wait(timeout=5.0)

    def _run(self):
        asyncio.set_event_loop(self._loop)
        self._server = self._loop.run_until_complete(
            asyncio.start_unix_server(self._handle, path=str(self._socket_path))
        )
        self._ready.set()
        self._loop.run_forever()

    def close(self):
        async def shutdown():
            self._server.close()
            await self._server.wait_closed()

        asyncio.run_coroutine_threadsafe(shutdown(), self._loop).result(timeout=5.0)
        self._loop.call_soon_threadsafe(self._loop.stop)
        self._thread.join(timeout=5.0)
        self._loop.close()


async def _echo_handle(reader, writer):
    """Reads one command, replies with it wrapped in {"ok": true, "data": ...}."""
    command = await ipc.read_command(reader)
    await ipc.write_reply(writer, {"ok": True, "data": command})
    writer.close()
    await writer.wait_closed()


def test_send_command_round_trips_over_a_real_socket(tmp_path):
    socket_path = tmp_path / "test.sock"

    server = _ServerThread(socket_path, _echo_handle)
    try:
        reply = ipc.send_command(socket_path, {"cmd": "status"})
        assert reply == {"ok": True, "data": {"cmd": "status"}}
    finally:
        server.close()


def test_send_command_raises_ipc_error_if_socket_file_missing(tmp_path):
    socket_path = tmp_path / "does-not-exist.sock"

    with pytest.raises(ipc.IPCError):
        ipc.send_command(socket_path, {"cmd": "status"})


def test_send_command_raises_ipc_error_if_nothing_listening(tmp_path):
    # A stale socket file left behind by an unclean shutdown, with nothing
    # actually bound to it -- the classic gotcha this module has to handle
    # cleanly (a clear IPCError) rather than hanging or raising something
    # cli.py doesn't know how to catch.
    socket_path = tmp_path / "stale.sock"
    socket_path.touch()

    with pytest.raises(ipc.IPCError):
        ipc.send_command(socket_path, {"cmd": "status"}, timeout=1.0)


def test_send_command_raises_ipc_error_on_unparseable_reply(tmp_path):
    socket_path = tmp_path / "garbage.sock"

    async def handle(reader, writer):
        writer.write(b"not json\n")
        await writer.drain()
        writer.close()
        await writer.wait_closed()

    server = _ServerThread(socket_path, handle)
    try:
        with pytest.raises(ipc.IPCError):
            ipc.send_command(socket_path, {"cmd": "status"})
    finally:
        server.close()


def test_send_command_passes_through_an_error_reply_unchanged(tmp_path):
    # ipc.py itself does not interpret {"ok": false, ...} specially -- that
    # is cli.py's job. This just confirms the reply reaches the caller as-is.
    socket_path = tmp_path / "error.sock"

    async def handle(reader, writer):
        await ipc.read_command(reader)
        await ipc.write_reply(writer, {"ok": False, "error": "not implemented"})
        writer.close()
        await writer.wait_closed()

    server = _ServerThread(socket_path, handle)
    try:
        reply = ipc.send_command(socket_path, {"cmd": "forget"})
        assert reply == {"ok": False, "error": "not implemented"}
    finally:
        server.close()


def test_bind_or_detect_stale_binds_a_fresh_socket(tmp_path):
    socket_path = tmp_path / "fresh.sock"

    sock = ipc.bind_or_detect_stale(socket_path)
    try:
        assert socket_path.exists()
    finally:
        sock.close()


def test_bind_or_detect_stale_raises_if_something_is_really_listening(tmp_path):
    socket_path = tmp_path / "live.sock"

    first = ipc.bind_or_detect_stale(socket_path)
    try:
        with pytest.raises(ipc.IPCError):
            ipc.bind_or_detect_stale(socket_path)
    finally:
        first.close()


def test_bind_or_detect_stale_recovers_from_a_stale_socket_file(tmp_path):
    # Simulates the case this function exists for: a previous daemon died
    # without closing its socket, so the file is on disk but nothing is
    # bound to it any more.
    socket_path = tmp_path / "stale.sock"
    orphan = ipc.bind_or_detect_stale(socket_path)
    orphan.close()  # closes the fd but leaves the file on disk -- the bug

    assert socket_path.exists()

    sock = ipc.bind_or_detect_stale(socket_path)
    try:
        assert socket_path.exists()
    finally:
        sock.close()
