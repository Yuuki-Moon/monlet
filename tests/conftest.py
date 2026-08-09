"""Shared test fixtures and helpers.

Split out because several test files need the same fake snapshot builder and
the same KDE-backend scaffolding — duplicating them would risk the copies
drifting apart.

The redirect_xdg_dirs fixture below is autouse, so EVERY test in the suite
writes its snapshots into a temporary directory rather than the developer's
real one. That is a safety property, not a convenience.

The leak-test machinery (code_without_comments, find_leaks,
python_files_outside, SRC) used to live in this file. Moved to
leak_detector.py because this file was sitting exactly at the project's
200-line cap. test_leak.py and test_leak_capture.py import it from there
directly now.
"""

from __future__ import annotations

import json

import pytest

from monlet import state
from monlet.runner import FakeRunner, Result

# A password placeholder. Never a real secret — git history is permanent
# (docs/DECISIONS.md D15).
PLACEHOLDER_PASSWORD = "CHANGEME"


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


# --- KDE display-backend helpers -----------------------------------------
#
# Shaped from real `kscreen-doctor -j` output measured on the dev machine,
# trimmed to the fields the code actually reads.


def outputs_json(*names: str) -> str:
    """Fake `kscreen-doctor -j` output containing exactly `names`."""
    return json.dumps(
        {
            "outputs": [
                {
                    "name": name,
                    "enabled": True,
                    "currentModeId": "1",
                    "pos": {"x": 0, "y": 0},
                    "modes": [
                        {
                            "id": "1",
                            "name": "1920x1080@60",
                            "refreshRate": 60,
                            "size": {"width": 1920, "height": 1080},
                        }
                    ],
                }
                for name in names
            ]
        }
    )


def runner_returning(*payloads: str) -> FakeRunner:
    """A FakeRunner returning each payload in turn from run()."""
    return FakeRunner(
        results=[
            Result(command=[], returncode=0, stdout=p, stderr="") for p in payloads
        ]
    )


def runner_that_finds_the_output(extra: int = 6) -> FakeRunner:
    """A fake whose kscreen-doctor calls report our virtual output present.

    The first result answers the snapshot's own kscreen-doctor call; the rest
    answer the polling loop and any commands that follow.
    """
    payload = outputs_json("HDMI-A-1", "Virtual-monlet")
    return runner_returning(*[payload] * (1 + extra))


def runner_without_our_output(count: int = 12) -> FakeRunner:
    """A fake where our virtual output never registers — the failure case."""
    return runner_returning(*[outputs_json("HDMI-A-1")] * count)


def backend_with(fake: FakeRunner, **kwargs):
    """A KDE backend wired to a fake runner, with test-friendly timeouts."""
    from monlet.display import kde_wayland

    defaults = dict(port=5905, password=PLACEHOLDER_PASSWORD, timeout=0.5)
    defaults.update(kwargs)
    return kde_wayland.Backend(runner=fake, **defaults)
