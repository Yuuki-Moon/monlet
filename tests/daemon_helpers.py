"""Shared helpers for test_daemon.py and test_daemon_commands.py.

Split out purely to keep both test files under the 200-line cap -- daemon
tests need the same "run daemon.serve() in a background thread, talk to it
over ipc" scaffolding repeatedly.
"""

from __future__ import annotations

import asyncio
import threading
import time

from monlet import daemon, ipc
from monlet.capture import bridge


class FakeBridgeModule:
    """Stands in for capture.bridge -- no real websockify is ever spawned.

    Same shape as test_first_light.py's _FakeBridgeModule.
    """

    def __init__(self):
        self.started = False
        self.stopped = False

    def start(self, runner, *, bridge_port, vnc_port):
        self.started = True
        return bridge.Bridge(port=bridge_port, _process=None)

    def stop(self, handle):
        self.stopped = True
        return True


class DaemonThread:
    """Runs daemon.serve() in a background thread until it exits on its own.

    Unlike test_ipc.py's _ServerThread, this does not close anything from
    outside -- daemon.serve() is responsible for its own shutdown once it
    decides to stop (mirroring how the real process exits after `off`).
    join() waits for that to happen.
    """

    def __init__(self, coro_factory):
        self._loop = asyncio.new_event_loop()
        self._thread = threading.Thread(target=self._run, args=(coro_factory,))
        self._thread.start()

    def _run(self, coro_factory):
        asyncio.set_event_loop(self._loop)
        try:
            self._loop.run_until_complete(coro_factory())
        finally:
            self._loop.close()

    def join(self, timeout=5.0):
        self._thread.join(timeout=timeout)
        assert not self._thread.is_alive(), "daemon.serve() never returned"


def make_daemon_coro(socket_path, backend, fake_runner, bridge_module):
    async def coro():
        sock = ipc.bind_or_detect_stale(socket_path)
        await daemon.serve(
            sock=sock,
            backend=backend,
            runner=fake_runner,
            bridge_module=bridge_module,
            width=1280,
            height=720,
            web_port=0,
            bridge_port=6080,
            vnc_port=5905,
            CHANGEME_password="CHANGEME1",
            remember_device=True,
            # Near-immediate timeout in tests: no real client ever connects,
            # so we want the daemon to report the timeout quickly rather than
            # hang for the default 300s. create-on-connect (M6).
            connect_timeout=0.1,
        )

    return coro


def poll_status_until(socket_path, predicate, timeout=3.0):
    """Poll `status` until predicate(reply) is true. Never a blind sleep for
    the final check -- same "poll, don't sleep" rule as kde_outputs.py."""
    deadline = time.monotonic() + timeout
    last = None
    while time.monotonic() < deadline:
        try:
            last = ipc.send_command(socket_path, {"cmd": "status"}, timeout=1.0)
        except ipc.IPCError:
            time.sleep(0.02)
            continue
        if predicate(last):
            return last
        time.sleep(0.02)
    raise AssertionError(f"condition never became true; last reply: {last}")


def wait_for_ready(socket_path):
    return poll_status_until(socket_path, lambda r: r["data"]["ready"])
