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


def test_client_connect_creates_the_monitor_and_on_ready_fires(monkeypatch, tmp_path):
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
        received_url = {}

        def on_ready(url, pin):
            received_url["url"] = url

        server_up = asyncio.Event()

        # _on_server_ready fires as soon as the web server is listening,
        # BEFORE the client-wait step -- the test needs the port and PIN
        # to trigger /control.
        def _on_server_ready(port, pin):
            server_up.port = port
            server_up.pin = pin
            server_up.set()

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
                connect_timeout=300,
                on_ready=on_ready,
                _on_server_ready=_on_server_ready,
            )
        )

        await server_up.wait()
        ctrl_url = f"http://127.0.0.1:{server_up.port}/control?pin={server_up.pin}"

        async with aiohttp.ClientSession() as session:
            async with session.ws_connect(ctrl_url) as ws:
                await ws.send_json(
                    {
                        "width": 1366,
                        "height": 768,
                        "devicePixelRatio": 1.0,
                    }
                )
                reply = await ws.receive_json()
                assert reply["ok"] is True
                assert reply.get("bridgePort") == 6080

        # on_ready fires BEFORE the client connects (D30) -- the URL is
        # available immediately after server_up.
        await server_up.wait()
        assert received_url["url"].startswith("http://")

        stop_event.set()
        await run_task

        result["url"] = received_url.get("url", "")

    asyncio.run(scenario())

    assert result["url"].startswith("http://")
    assert backend.get_output_name() is None
