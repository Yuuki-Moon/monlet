"""Tests for the ONE ordering rule the whole project rests on.

A snapshot of the display must be written to disk BEFORE anything changes
it. A snapshot taken afterwards records the broken state: it looks like a
safety net and is not one. See .opencode/skills/display-safety/SKILL.md.

This is its own file because it is the most important test in the suite, and
because the first version of it DID NOT WORK. It asserted on fake.calls and
fake.spawns, which are separate lists, so it could not tell which happened
first — it passed happily with the snapshot moved to after the spawn, the
exact bug it existed to prevent. It now asserts on fake.timeline, the single
ordered log of every command, and on the snapshot file really being on disk
at the moment the process starts.

Everything uses FakeRunner. Helpers are in tests/conftest.py.
"""

from __future__ import annotations

import pytest

from conftest import backend_with, runner_that_finds_the_output
from monlet import paths, state
from monlet.display.base import DisplayError
from monlet.runner import FakeRunner, Result


class TestSnapshotSafety:
    def test_a_snapshot_is_written_before_anything_is_spawned(self):
        # THE ordering rule, and the most important assertion in the suite.
        # A snapshot taken after a mutation records the broken state, which
        # is worse than no snapshot at all.
        #
        # Asserts on fake.timeline — the single ordered log of every command
        # — NOT on fake.calls and fake.spawns. Those are separate lists, so
        # comparing them cannot show which happened first: an earlier version
        # of this test passed with the snapshot moved to AFTER the spawn,
        # exactly the bug it exists to catch.
        fake = runner_that_finds_the_output()

        backend_with(fake).create(1280, 720)

        kinds = [kind for kind, _ in fake.timeline]
        first_spawn = kinds.index("spawn")
        snapshot_reads = [
            i
            for i, (kind, cmd) in enumerate(fake.timeline)
            if kind == "run" and cmd == ["kscreen-doctor", "-j"]
        ]

        assert snapshot_reads, "no snapshot was ever taken"
        assert snapshot_reads[0] < first_spawn, (
            "the display was changed BEFORE a snapshot was taken — "
            "this is the one ordering that must never be wrong"
        )

    def test_the_snapshot_is_on_disk_before_anything_is_spawned(self):
        # Ordering in memory is not enough: --recover reads the FILE. If the
        # process starts before the file lands, a crash in that window
        # leaves a changed display and nothing to restore from.
        #
        # Checked by making the spawn itself assert on the filesystem, which
        # is the only way to observe the state at that exact moment.
        from monlet import paths

        fake = runner_that_finds_the_output()
        seen = {}
        real_spawn = fake.spawn

        def spying_spawn(command, **kwargs):
            seen.setdefault("snapshot_existed", paths.snapshot_file().exists())
            return real_spawn(command, **kwargs)

        fake.spawn = spying_spawn

        backend_with(fake).create(1280, 720)

        assert seen["snapshot_existed"] is True

    def test_the_snapshot_file_exists_on_disk_after_create(self):
        # In memory is not good enough: --recover runs in a different
        # process, possibly days later, and reads this from disk.
        fake = runner_that_finds_the_output()

        backend_with(fake).create(1280, 720)

        assert paths.snapshot_file().exists()

    def test_the_snapshot_records_the_spawned_pid(self):
        # --recover kills recorded PIDs. A snapshot without ours cannot clean
        # up the very process it was written to protect against.
        fake = runner_that_finds_the_output()
        backend = backend_with(fake)

        backend.create(1280, 720)

        assert state.read().pids == [backend.pid]

    def test_create_stops_if_the_snapshot_cannot_be_written(self):
        # No snapshot means no safety net, so we must not touch the display.
        # Failing loudly beats a mutation we cannot undo.
        fake = FakeRunner(
            results=[Result(command=[], returncode=1, stdout="", stderr="failed")]
        )

        with pytest.raises(DisplayError):
            backend_with(fake).create(1280, 720)

        assert fake.spawns == [], "spawned despite having no snapshot"
