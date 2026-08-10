"""first_light.py — shutdown: stop_event must interrupt the client-wait.

Split out of tests/test_first_light_run.py to keep both files under the
200-line cap. That file tests ordering; this one tests shutdown timing.

Same safety rules: REAL kde_wayland.Backend over FakeRunner (no real display
command), REAL aiohttp web server on port 0, fake bridge module.  This test
file exercises the TIMING of shutdown, not just the ordering — a stop_event
set BEFORE any client connects must return promptly rather than blocking
for connect_timeout (D31, the daemon-shutdown bug found live 2026-08-10).
"""

from __future__ import annotations

import asyncio
import time

import pytest

from conftest import backend_with, runner_that_finds_the_output
from monlet import first_light
from monlet.capture import bridge


class _FakeBridgeModule:
    """Same fake as test_first_light_run.py's -- no real websockify spawned."""

    def __init__(self):
        self.started = False
        self.stopped = False

    def start(self, runner, *, bridge_port, vnc_port):
        self.started = True
        return bridge.Bridge(port=bridge_port, _process=None)

    def stop(self, handle):
        self.stopped = True
        return True


def test_stop_event_before_any_client_returns_promptly(monkeypatch):
    """Setting stop_event before a client connects must return now, not
    block for the full connect_timeout (D31, daemon-shutdown bug found
    live 2026-08-10)."""
    monkeypatch.setenv("XDG_SESSION_TYPE", "wayland")
    fake = runner_that_finds_the_output()
    fake.installed = {"krfb-virtualmonitor", "kscreen-doctor"}
    backend = backend_with(fake)
    stop_event = asyncio.Event()

    async def scenario():
        task = asyncio.ensure_future(
            first_light.run(
                backend=backend,
                runner=fake,
                bridge_module=_FakeBridgeModule(),
                width=1280,
                height=720,
                web_port=0,
                bridge_port=6080,
                vnc_port=5905,
                CHANGEME_password="CHANGEME1",
                stop_event=stop_event,
                remember_device=True,
                # Large enough the test would notice a real block.
                connect_timeout=30,
            )
        )
        # Give the server time to start, then fire the stop.
        await asyncio.sleep(0.2)
        stop_event.set()
        t0 = time.monotonic()
        try:
            await asyncio.wait_for(task, timeout=5)
        except TimeoutError:
            pytest.fail(
                "first_light.run() timed out after 5s — "
                "stop_event did NOT interrupt the client-wait (D31 bug)"
            )
        elapsed = time.monotonic() - t0
        assert elapsed < 2, f"returned in {elapsed:.1f}s, expected <2s"

    asyncio.run(scenario())


def test_stop_before_client_never_creates_a_monitor(monkeypatch):
    """stop_event arriving before a client returns cleanly (no TimeoutError)
    and never calls backend.create() (D31). The pre-stop path is a normal
    return now, not a raised error."""
    monkeypatch.setenv("XDG_SESSION_TYPE", "wayland")
    fake = runner_that_finds_the_output()
    fake.installed = {"krfb-virtualmonitor", "kscreen-doctor"}
    backend = backend_with(fake)
    stop_event = asyncio.Event()
    stop_event.set()

    async def scenario():
        await first_light.run(
            backend=backend,
            runner=fake,
            bridge_module=_FakeBridgeModule(),
            width=1920,
            height=1080,
            web_port=0,
            bridge_port=6080,
            vnc_port=5905,
            CHANGEME_password="CHANGEME1",
            stop_event=stop_event,
            remember_device=True,
            connect_timeout=30,
        )

    asyncio.run(scenario())

    assert backend.get_output_name() is None
    assert not any("krfb-virtualmonitor" in " ".join(c) for c in fake.spawns)


def test_timeout_still_raises_when_nothing_happens(monkeypatch):
    """When neither stop_event NOR a client arrives before connect_timeout,
    TimeoutError is still raised. Unchanged behaviour, must not regress."""
    monkeypatch.setenv("XDG_SESSION_TYPE", "wayland")
    fake = runner_that_finds_the_output()
    fake.installed = {"krfb-virtualmonitor", "kscreen-doctor"}
    backend = backend_with(fake)
    stop_event = asyncio.Event()

    async def scenario():
        with pytest.raises(TimeoutError):
            await first_light.run(
                backend=backend,
                runner=fake,
                bridge_module=_FakeBridgeModule(),
                width=1280,
                height=720,
                web_port=0,
                bridge_port=6080,
                vnc_port=5905,
                CHANGEME_password="CHANGEME1",
                stop_event=stop_event,
                remember_device=True,
                connect_timeout=0.01,
            )

    asyncio.run(scenario())
    assert backend.get_output_name() is None
