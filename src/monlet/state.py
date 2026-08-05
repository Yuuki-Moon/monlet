"""state — capture, write, and read the display snapshot.

WHY THIS EXISTS:
`--recover` must be able to put the display back the way it was, even if it
runs on a different day, after a reboot, or with the daemon dead. That means
the "what the display looked like before we touched it" has to live on disk,
not in memory. This module is the only place that reads or writes that file.

**Snapshot is always written BEFORE any display mutation, never after.** A
snapshot taken after a mutation records the broken state — see
.opencode/skills/display-safety/SKILL.md.

kscreen-doctor's OWN JSON is the source of truth, not a hand-rolled schema —
OutputInfo only pulls out the handful of fields recovery actually needs.
"""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field

from . import paths
from .runner import Runner


class SnapshotUnavailable(Exception):
    """Raised when a snapshot cannot be captured, read, or parsed.

    Kept as one exception type (not several) because every caller — capture()
    failing, or read() finding a missing/corrupt file — reacts the same way:
    report it and carry on, never crash. See docs/BRIEF.md §5.3 step 1.
    """


@dataclass(frozen=True)
class OutputInfo:
    """The handful of fields recovery actually needs, from one kscreen output.

    Frozen because a snapshot is a record of the past — nothing should ever
    edit one in place.
    """

    name: str
    enabled: bool
    width: int
    height: int
    refresh_rate: float
    # kscreen-doctor's own "WxH@Hz" string for the active mode, e.g.
    # "1920x1080@60". Stored verbatim rather than reformatted from
    # width/height/refresh_rate, because that exact string is also the syntax
    # `kscreen-doctor output.<name>.mode.<mode_name>` expects to restore it —
    # reformatting risks a rounding mismatch on a long float refresh rate.
    mode_name: str
    x: int
    y: int

    @property
    def is_virtual(self) -> bool:
        """True for a krfb-virtualmonitor output, never a real monitor.

        RESEARCH.md: requesting `--name testscreen` produces an output named
        `Virtual-testscreen`, not `testscreen`. Never assume an exact match —
        this is the naming convention BRIEF §5.3 refers to for "stray"
        processes and outputs.
        """
        return self.name.startswith("Virtual-")

    @classmethod
    def from_kscreen_dict(cls, raw: dict) -> OutputInfo:
        """Build one OutputInfo from a single entry in `kscreen-doctor -j`'s
        "outputs" array."""
        current_id = raw["currentModeId"]
        mode = next(m for m in raw["modes"] if m["id"] == current_id)
        return cls(
            name=raw["name"],
            enabled=raw["enabled"],
            width=mode["size"]["width"],
            height=mode["size"]["height"],
            refresh_rate=mode["refreshRate"],
            mode_name=mode["name"],
            x=raw["pos"]["x"],
            y=raw["pos"]["y"],
        )


@dataclass(frozen=True)
class Snapshot:
    """Everything --recover needs: what the outputs looked like, what
    processes we spawned, and which compositor session we were talking to."""

    outputs: list[OutputInfo] = field(default_factory=list)
    pids: list[int] = field(default_factory=list)
    # The WAYLAND_DISPLAY value active at capture time (e.g. "wayland-0").
    # --recover runs kscreen-doctor, which needs this to reach the
    # compositor — but a bare SSH session usually does NOT have it set in
    # its own shell (measured directly: kscreen-doctor aborts with a Qt
    # platform-plugin error without it). Recording it here, at the one
    # moment we know it's correct, means --recover never has to guess later.
    # None for snapshots taken before this field existed, or if the
    # environment variable was unset for some other reason — recovery falls
    # back to whatever the current shell already has in that case.
    wayland_display: str | None = None


def capture(runner: Runner, *, pids: list[int] | None = None) -> Snapshot:
    """Ask kscreen-doctor for the current display state and wrap it up.

    Deliberately `-j` alone, NOT `-o -j`: the latter prints valid JSON
    followed by extra ANSI-colored plain text, which breaks json.loads().
    Measured directly — see RESEARCH.md and the correction in
    docs/BRIEF.md §5.3.
    """
    result = runner.run(["kscreen-doctor", "-j"])
    if not result.ok:
        raise SnapshotUnavailable(
            f"kscreen-doctor -j failed ({result.returncode}): {result.stderr.strip()}"
        )

    try:
        raw = json.loads(result.stdout)
        outputs = [OutputInfo.from_kscreen_dict(o) for o in raw["outputs"]]
    except (json.JSONDecodeError, KeyError, StopIteration) as exc:
        raise SnapshotUnavailable(
            f"could not parse kscreen-doctor output: {exc}"
        ) from exc

    return Snapshot(
        outputs=outputs,
        pids=list(pids or []),
        wayland_display=os.environ.get("WAYLAND_DISPLAY"),
    )


def _to_json(snapshot: Snapshot) -> str:
    return json.dumps(asdict(snapshot), indent=2)


def _from_json(text: str) -> Snapshot:
    raw = json.loads(text)
    outputs = [OutputInfo(**o) for o in raw["outputs"]]
    # .get(), not ["wayland_display"]: a snapshot written before this field
    # existed has no such key, and it must still load rather than raise.
    return Snapshot(
        outputs=outputs,
        pids=raw["pids"],
        wayland_display=raw.get("wayland_display"),
    )


def _atomic_write(path, text: str) -> None:
    """Write `text` to `path` without ever leaving a half-written file.

    Writes to a temp file in the same directory first, then renames it over
    the real path. A rename is a single filesystem operation — there is no
    moment where the file exists but is only partially written. Crashing
    mid-write is exactly the case --recover has to survive.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(path.suffix + ".tmp")
    tmp_path.write_text(text)
    os.replace(tmp_path, path)


def write(snapshot: Snapshot) -> None:
    """Write the snapshot to both the runtime and durable locations.

    Two copies: the runtime one (cleared on reboot) is what a live daemon
    uses; the durable one (~/.local/state/monlet/) is what --recover falls
    back to if the machine rebooted since the snapshot was taken.
    """
    text = _to_json(snapshot)
    _atomic_write(paths.snapshot_file(), text)
    _atomic_write(paths.durable_snapshot_file(), text)


def read() -> Snapshot:
    """Read the snapshot, preferring the live runtime copy.

    Falls back to the durable copy if the runtime one is missing (e.g. after
    a reboot cleared /run/user/<uid>/). Raises SnapshotUnavailable — never
    lets a bare JSONDecodeError or FileNotFoundError escape — on a missing or
    corrupt file, so --recover can report it and keep going instead of
    crashing. See docs/BRIEF.md §5.3 step 1.
    """
    for path in (paths.snapshot_file(), paths.durable_snapshot_file()):
        if not path.exists():
            continue
        try:
            return _from_json(path.read_text())
        except (json.JSONDecodeError, KeyError, TypeError) as exc:
            raise SnapshotUnavailable(f"{path} is corrupt: {exc}") from exc

    raise SnapshotUnavailable("no snapshot found in either location")
