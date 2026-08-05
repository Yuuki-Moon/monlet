"""Shared test fixtures and helpers for the recover.py test suite.

Split out because tests/test_recover.py and tests/test_recover_degraded.py
both need the same fake snapshot builder — duplicating it would risk the two
drifting apart.
"""

from __future__ import annotations

import pytest

from monlet import state
from monlet.runner import FakeRunner


@pytest.fixture(autouse=True)
def redirect_xdg_dirs(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(tmp_path / "run"))


def a_snapshot(**overrides) -> state.Snapshot:
    """A realistic snapshot: one real output, one leftover virtual one."""
    defaults = dict(
        outputs=[
            state.OutputInfo(
                name="HDMI-A-1",
                enabled=True,
                width=1920,
                height=1080,
                refresh_rate=60,
                mode_name="1920x1080@60",
                x=0,
                y=0,
            ),
            state.OutputInfo(
                name="Virtual-testscreen",
                enabled=True,
                width=1280,
                height=720,
                refresh_rate=60,
                mode_name="1280x720@60",
                x=1920,
                y=0,
            ),
        ],
        pids=[4242],
        wayland_display="wayland-0",
    )
    defaults.update(overrides)
    return state.Snapshot(**defaults)


def joined_calls(fake: FakeRunner) -> list[str]:
    return [" ".join(c) for c in fake.calls]
