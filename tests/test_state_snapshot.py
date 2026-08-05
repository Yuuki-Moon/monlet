"""Tests for state.write() / state.read() — the on-disk snapshot file.

Every XDG path is redirected into tmp_path, so these tests never touch a real
home directory. Parsing kscreen-doctor's own output is tested separately in
tests/test_state.py — kept apart so each file stays small.
"""

from __future__ import annotations

import pytest

from monlet import paths, state


@pytest.fixture(autouse=True)
def redirect_xdg_dirs(tmp_path, monkeypatch):
    """Point every XDG path at tmp_path so tests never touch a real home dir."""
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(tmp_path / "run"))


def test_roundtrip_through_both_paths():
    original = state.Snapshot(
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
            )
        ],
        pids=[42],
    )

    state.write(original)
    restored = state.read()

    assert restored == original


def test_write_creates_both_runtime_and_durable_copies():
    snap = state.Snapshot(outputs=[], pids=[])

    state.write(snap)

    assert paths.snapshot_file().exists()
    assert paths.durable_snapshot_file().exists()


def test_write_is_atomic_no_tmp_file_left_behind():
    # Atomic write = write to a temp file, then rename over the real one.
    # A crash mid-write must never leave a partially-written state.json.
    snap = state.Snapshot(outputs=[], pids=[])

    state.write(snap)

    leftover_tmp_files = list(paths.snapshot_file().parent.glob("*.tmp"))
    assert leftover_tmp_files == []


def test_read_falls_back_to_durable_copy_when_runtime_missing():
    snap = state.Snapshot(outputs=[], pids=[7])
    state.write(snap)
    # Simulate a reboot: the runtime copy (/run/user/<uid>/...) is gone,
    # only the durable copy (~/.local/state/...) survives.
    paths.snapshot_file().unlink()

    restored = state.read()

    assert restored == snap


def test_read_raises_when_neither_copy_exists():
    with pytest.raises(state.SnapshotUnavailable):
        state.read()


def test_read_raises_on_corrupt_json_not_crashes():
    paths.snapshot_file().parent.mkdir(parents=True, exist_ok=True)
    paths.snapshot_file().write_text("{not valid json")

    with pytest.raises(state.SnapshotUnavailable):
        state.read()


def test_read_raises_on_partially_written_file():
    # Simulates a crash mid-write: valid start, file just stops.
    paths.snapshot_file().parent.mkdir(parents=True, exist_ok=True)
    paths.snapshot_file().write_text('{"outputs": [{"name": "HDMI')

    with pytest.raises(state.SnapshotUnavailable):
        state.read()


def test_roundtrip_preserves_wayland_display():
    # --recover needs this to reach the right compositor socket later,
    # possibly over SSH where WAYLAND_DISPLAY isn't set in the shell.
    original = state.Snapshot(outputs=[], pids=[], wayland_display="wayland-0")

    state.write(original)
    restored = state.read()

    assert restored.wayland_display == "wayland-0"


def test_read_handles_old_snapshot_with_no_wayland_display_key():
    # A snapshot written before this field existed must still load — old
    # files on disk cannot be rewritten retroactively.
    paths.snapshot_file().parent.mkdir(parents=True, exist_ok=True)
    paths.snapshot_file().write_text('{"outputs": [], "pids": []}')

    restored = state.read()

    assert restored.wayland_display is None
