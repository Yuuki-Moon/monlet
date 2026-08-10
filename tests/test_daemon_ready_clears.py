"""daemon — `status` must stop claiming "ready" once serving has stopped.

Measured 2026-08-10 on the real machine, not assumed:

    daemon PID alive 4h04m,  IPC status -> exit 0 "monlet is running" + QR,
    ss -ltn                  -> NOTHING listening on 7842.

Timeline from the daemon's own log: it started 13:53:34, no client ever
connected, connect_timeout (config default 300s) fired, first_light.run()
returned and tore the web server down -- but nothing ever set
state.ready back to False, so `status` kept printing a URL and a QR code
for a server that no longer existed.

Worse, cmd_status checks `ready` BEFORE `error` (D30), so the
"No client connected within 300s." message stored by the timeout handler
was unreachable: the user is told everything is fine.

A QR code that points at a dead port is the specific harm here -- you scan
it and get a browser error with nothing explaining why.
"""

from __future__ import annotations

import pytest

from monlet import daemon

# Placeholder host per docs/DECISIONS.md D15 -- never a real LAN address.
FAKE_URL = "http://192.168.X.X:7842/vnc_lite.html?pin=1234"


@pytest.fixture(autouse=True)
def _redirect_xdg_dirs(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(tmp_path / "run"))


def test_ready_goes_false_when_first_light_returns():
    """The core defect: ready must not outlive the thing it describes."""
    state = daemon._State()

    # Simulate what on_ready() does when the server comes up.
    state.ready = True
    state.url = FAKE_URL
    state.pin = "1234"

    # Now serving ends -- connect_timeout fired, or teardown finished.
    state.serving_stopped()

    assert state.ready is False, (
        "status still reports ready after the web server is gone -- the "
        "user gets a QR code pointing at a dead port"
    )
    assert state.url is None, "a stale URL is as misleading as a stale flag"


def test_timeout_error_is_visible_after_ready_was_set():
    """cmd_status checks ready before error (D30). If ready stays True the
    timeout message can never be reached, so clearing ready is what makes
    the error reportable at all."""
    state = daemon._State()
    state.ready = True
    state.url = FAKE_URL

    state.error = "No client connected within 300s."
    state.serving_stopped()

    assert state.ready is False
    assert state.error == "No client connected within 300s."


def test_serving_stopped_is_safe_before_ready_was_ever_set():
    """Teardown can happen before a server ever came up (early failure).
    That must not explode."""
    state = daemon._State()
    state.serving_stopped()
    assert state.ready is False
