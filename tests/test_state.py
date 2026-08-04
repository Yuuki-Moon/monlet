"""Tests for state.OutputInfo and state.capture().

Every test uses FakeRunner, never a real subprocess. See
.opencode/skills/display-safety/SKILL.md: a test that touches a real display
is always wrong, even if green.

Write/read (the on-disk snapshot file) is tested separately in
tests/test_state_snapshot.py — kept apart so each file stays small.
"""

from __future__ import annotations

import json

import pytest

from monlet import state
from monlet.runner import FakeRunner, Result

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


class TestOutputInfo:
    def test_from_kscreen_dict_reads_the_active_mode(self):
        raw = json.loads(SAMPLE_KSCREEN_JSON)["outputs"][0]
        info = state.OutputInfo.from_kscreen_dict(raw)

        assert info.name == "HDMI-A-1"
        assert info.enabled is True
        assert info.width == 1920
        assert info.height == 1080
        assert info.refresh_rate == 60
        assert info.x == 0
        assert info.y == 0

    def test_from_kscreen_dict_keeps_the_exact_mode_name_string(self):
        # mode_name is stored verbatim ("1920x1080@60") because that exact
        # string is also the syntax kscreen-doctor expects to restore a mode
        # — reusing it avoids reformatting a refresh rate that can be a long
        # float (e.g. 59.939998626708984, seen in a real capture).
        raw = json.loads(SAMPLE_KSCREEN_JSON)["outputs"][0]
        info = state.OutputInfo.from_kscreen_dict(raw)

        assert info.mode_name == "1920x1080@60"

    def test_is_virtual_detects_the_krfb_naming_convention(self):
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


class TestCapture:
    def test_parses_outputs_from_kscreen_doctor_j(self):
        fake = FakeRunner(
            results=[
                Result(command=[], returncode=0, stdout=SAMPLE_KSCREEN_JSON, stderr="")
            ]
        )

        snapshot = state.capture(fake)

        assert len(snapshot.outputs) == 2
        assert snapshot.outputs[0].name == "HDMI-A-1"
        assert snapshot.outputs[1].name == "Virtual-testscreen"

    def test_calls_kscreen_doctor_dash_j_not_dash_o_dash_j(self):
        # -o -j appends trailing ANSI text that breaks json.load() — verified
        # directly, see RESEARCH.md. -j alone is clean JSON. Getting this
        # command wrong silently breaks every snapshot.
        fake = FakeRunner(
            results=[
                Result(command=[], returncode=0, stdout=SAMPLE_KSCREEN_JSON, stderr="")
            ]
        )

        state.capture(fake)

        assert fake.calls == [["kscreen-doctor", "-j"]]

    def test_records_the_given_pids(self):
        fake = FakeRunner(
            results=[
                Result(command=[], returncode=0, stdout=SAMPLE_KSCREEN_JSON, stderr="")
            ]
        )

        snapshot = state.capture(fake, pids=[1234, 5678])

        assert snapshot.pids == [1234, 5678]

    def test_defaults_to_no_pids(self):
        fake = FakeRunner(
            results=[
                Result(command=[], returncode=0, stdout=SAMPLE_KSCREEN_JSON, stderr="")
            ]
        )

        snapshot = state.capture(fake)

        assert snapshot.pids == []

    def test_raises_on_command_failure(self):
        fake = FakeRunner(
            results=[
                Result(command=[], returncode=1, stdout="", stderr="no session bus")
            ]
        )

        with pytest.raises(state.SnapshotUnavailable):
            state.capture(fake)

    def test_raises_on_unparseable_json(self):
        fake = FakeRunner(
            results=[
                Result(command=[], returncode=0, stdout="not json at all", stderr="")
            ]
        )

        with pytest.raises(state.SnapshotUnavailable):
            state.capture(fake)
