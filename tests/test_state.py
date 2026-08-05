"""Tests for state.capture() — asking kscreen-doctor for the whole snapshot.

Every test uses FakeRunner, never a real subprocess. See
.opencode/skills/display-safety/SKILL.md: a test that touches a real display
is always wrong, even if green.

OutputInfo (parsing one output entry) is tested separately in
tests/test_output_info.py. Write/read (the on-disk snapshot file) is tested
in tests/test_state_snapshot.py — kept apart so each file stays small.
"""

from __future__ import annotations

import pytest

from monlet import state
from monlet.runner import FakeRunner, Result
from test_output_info import SAMPLE_KSCREEN_JSON


def test_parses_outputs_from_kscreen_doctor_j():
    fake = FakeRunner(
        results=[
            Result(command=[], returncode=0, stdout=SAMPLE_KSCREEN_JSON, stderr="")
        ]
    )

    snapshot = state.capture(fake)

    assert len(snapshot.outputs) == 2
    assert snapshot.outputs[0].name == "HDMI-A-1"
    assert snapshot.outputs[1].name == "Virtual-testscreen"


def test_calls_kscreen_doctor_dash_j_not_dash_o_dash_j():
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


def test_records_the_given_pids():
    fake = FakeRunner(
        results=[
            Result(command=[], returncode=0, stdout=SAMPLE_KSCREEN_JSON, stderr="")
        ]
    )

    snapshot = state.capture(fake, pids=[1234, 5678])

    assert snapshot.pids == [1234, 5678]


def test_defaults_to_no_pids():
    fake = FakeRunner(
        results=[
            Result(command=[], returncode=0, stdout=SAMPLE_KSCREEN_JSON, stderr="")
        ]
    )

    snapshot = state.capture(fake)

    assert snapshot.pids == []


def test_raises_on_command_failure():
    fake = FakeRunner(
        results=[Result(command=[], returncode=1, stdout="", stderr="no session bus")]
    )

    with pytest.raises(state.SnapshotUnavailable):
        state.capture(fake)


def test_raises_on_unparseable_json():
    fake = FakeRunner(
        results=[Result(command=[], returncode=0, stdout="not json at all", stderr="")]
    )

    with pytest.raises(state.SnapshotUnavailable):
        state.capture(fake)


def test_records_wayland_display_from_environment(monkeypatch):
    # --recover needs to know which compositor socket to talk to when it
    # runs later, possibly over SSH where WAYLAND_DISPLAY isn't set in the
    # shell. Recording it at capture time (when we know it's right) avoids
    # guessing at recovery time.
    monkeypatch.setenv("WAYLAND_DISPLAY", "wayland-0")
    fake = FakeRunner(
        results=[
            Result(command=[], returncode=0, stdout=SAMPLE_KSCREEN_JSON, stderr="")
        ]
    )

    snapshot = state.capture(fake)

    assert snapshot.wayland_display == "wayland-0"


def test_wayland_display_is_none_when_unset(monkeypatch):
    monkeypatch.delenv("WAYLAND_DISPLAY", raising=False)
    fake = FakeRunner(
        results=[
            Result(command=[], returncode=0, stdout=SAMPLE_KSCREEN_JSON, stderr="")
        ]
    )

    snapshot = state.capture(fake)

    assert snapshot.wayland_display is None
