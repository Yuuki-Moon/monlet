"""Tests for state.OutputInfo — parsing one kscreen-doctor output entry.

state.capture() (asking kscreen-doctor for the whole snapshot) is tested
separately in tests/test_state.py — kept apart so each file stays small.
"""

from __future__ import annotations

import json

from monlet import state

# A trimmed but real shape of `kscreen-doctor -j` output — one real output,
# one already-existing virtual output (as if a previous run left one behind).
# Field names and nesting copied from a real capture, not guessed.
SAMPLE_KSCREEN_JSON = json.dumps(
    {
        "outputs": [
            {
                "name": "HDMI-A-1",
                "enabled": True,
                "connected": True,
                "pos": {"x": 0, "y": 0},
                "currentModeId": "1",
                "modes": [
                    {
                        "id": "1",
                        "name": "1920x1080@60",
                        "refreshRate": 60,
                        "size": {"width": 1920, "height": 1080},
                    }
                ],
            },
            {
                "name": "Virtual-testscreen",
                "enabled": True,
                "connected": True,
                "pos": {"x": 1920, "y": 0},
                "currentModeId": "2",
                "modes": [
                    {
                        "id": "2",
                        "name": "1280x720@60",
                        "refreshRate": 60,
                        "size": {"width": 1280, "height": 720},
                    }
                ],
            },
        ]
    }
)


def test_from_kscreen_dict_reads_the_active_mode():
    raw = json.loads(SAMPLE_KSCREEN_JSON)["outputs"][0]
    info = state.OutputInfo.from_kscreen_dict(raw)

    assert info.name == "HDMI-A-1"
    assert info.enabled is True
    assert info.width == 1920
    assert info.height == 1080
    assert info.refresh_rate == 60
    assert info.x == 0
    assert info.y == 0


def test_from_kscreen_dict_keeps_the_exact_mode_name_string():
    # mode_name is stored verbatim ("1920x1080@60") because that exact
    # string is also the syntax kscreen-doctor expects to restore a mode
    # — reusing it avoids reformatting a refresh rate that can be a long
    # float (e.g. 59.939998626708984, seen in a real capture).
    raw = json.loads(SAMPLE_KSCREEN_JSON)["outputs"][0]
    info = state.OutputInfo.from_kscreen_dict(raw)

    assert info.mode_name == "1920x1080@60"


def test_is_virtual_detects_the_krfb_naming_convention():
    real = state.OutputInfo(
        name="HDMI-A-1",
        enabled=True,
        width=1920,
        height=1080,
        refresh_rate=60,
        mode_name="1920x1080@60",
        x=0,
        y=0,
    )
    virtual = state.OutputInfo(
        name="Virtual-testscreen",
        enabled=True,
        width=1280,
        height=720,
        refresh_rate=60,
        mode_name="1280x720@60",
        x=1920,
        y=0,
    )
    assert real.is_virtual is False
    assert virtual.is_virtual is True
