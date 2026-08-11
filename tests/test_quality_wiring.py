"""Wiring for config.quality (ROADMAP M6 "Quality setting lives in config").

The value lives in `config.quality` (0-9) but every caller was reading it
for everything except the one thing it should affect: the noVNC client's
`rfb.qualityLevel`, which controls Tight/JPEG quality on the wire. The
chain from a Python integer in config.py to a number the browser
actually reads is:

  config.load() -> daemon_cli/first_light_cli -> daemon.serve ->
  first_light.run -> assets.client_url -> vnc_lite.html's
  readQueryVariable('quality', 6).

This file covers the runtime half of that chain inside one process:
`first_light.run(quality=N)` must cause the URL `on_ready` reports to
contain `quality=N`. The Python-to-URL hop itself is covered in
`tests/test_capture_assets.py::test_client_url_carries_the_quality_setting`,
and the URL-to-noVNC hop is a one-line review of `vnc_lite.html` (no
Python to test there). The CLI-to-config hop is two `cfg.quality =
...` lines that produce identical test fixtures, so there is no
specialised test for those -- the existing `test_config.py` already
proves `cfg.quality` reads back from a TOML file, and the wiring from
the CLI modules is plain kwarg-passing.

Split out of `tests/test_first_light_run.py` purely to keep that file
under the 250-line cap -- the same split that test_first_light_run.py
itself inherited from test_first_light.py.
"""

from __future__ import annotations

import asyncio

import pytest

from conftest import backend_with, runner_that_finds_the_output
from monlet import first_light
from monlet.capture import bridge


class _FakeBridgeModule:
    """Stands in for capture.bridge -- same shape as the one in
    test_first_light_run.py (kept inline rather than imported because the
    other file's class is private-by-convention and not part of a shared
    helper module).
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


def test_quality_reaches_the_on_ready_url(monkeypatch):
    """The whole wiring chain inside one process: pass `quality=8` to
    first_light.run(), assert the URL on_ready sees contains `quality=8`.

    on_ready fires before the connect-timeout wait, so the test uses
    connect_timeout=0.01 and expects TimeoutError -- the URL has already
    been built and reported by the time the timeout fires, exactly as in
    production when no client ever connects.
    """
    monkeypatch.setenv("XDG_SESSION_TYPE", "wayland")
    fake = runner_that_finds_the_output()
    fake.installed = {"krfb-virtualmonitor", "kscreen-doctor"}
    backend = backend_with(fake)

    captured = {}

    def on_ready(url, pin):
        captured["url"] = url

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
                stop_event=asyncio.Event(),
                remember_device=True,
                connect_timeout=0.01,
                quality=8,
                on_ready=on_ready,
            )

    asyncio.run(scenario())
    assert "quality=8" in captured["url"]
