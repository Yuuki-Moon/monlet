"""first_light.py + capture/pairing.py — the auth wiring works end-to-end.

Split out of tests/test_first_light_run.py purely to keep that file under
the 200-line cap -- this one scenario needs a real HTTP fetch against the
live server run() starts, which is enough extra scaffolding to earn its own
file. Proves the URL first_light.run() hands to on_ready is not just a
pin-shaped string (already covered by test_first_light_run.py) but an
actually-admitting URL: the PIN assets.client_url() embeds in it is the
same one capture/pairing.py checks (docs/ROADMAP.md M6, the PIN/cookie auth
work that made the PIN and QR code mean something instead of being
cosmetic).
"""

from __future__ import annotations

import asyncio

import aiohttp

from conftest import backend_with, runner_that_finds_the_output
from monlet import first_light
from monlet.capture import bridge


class _FakeBridgeModule:
    """Same fake as test_first_light_run.py's -- no real websockify spawned."""

    def start(self, runner, *, bridge_port, vnc_port):
        return bridge.Bridge(port=bridge_port, _process=None)

    def stop(self, handle):
        return True


def test_the_url_on_ready_receives_actually_admits(monkeypatch, tmp_path):
    # capture/pairing.py calls auth.store_token() on a successful pairing --
    # redirect it into tmp_path, same pattern as test_auth.py, so this never
    # touches a real home directory.
    monkeypatch.setenv("XDG_SESSION_TYPE", "wayland")
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(tmp_path / "run"))
    fake = runner_that_finds_the_output()
    fake.installed = {"krfb-virtualmonitor", "kscreen-doctor"}
    backend = backend_with(fake)

    stop_event = asyncio.Event()
    result = {}

    async def scenario():
        ready = asyncio.Event()
        received_url = {}

        def on_ready(url, pin):
            received_url["url"] = url
            ready.set()  # wakes the fetcher below; run() itself doesn't await this

        run_task = asyncio.ensure_future(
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
                on_ready=on_ready,
            )
        )

        await ready.wait()
        async with aiohttp.ClientSession() as session:
            async with session.get(received_url["url"]) as resp:
                result["status"] = resp.status
                result["body"] = await resp.text()

        stop_event.set()
        await run_task

    asyncio.run(scenario())

    assert result["status"] == 200
    assert "noVNC" in result["body"]
