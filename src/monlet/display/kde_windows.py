"""kde_windows — capture/restore window placement across rotation's
destroy+create (ROADMAP Known bug #2, fix design D38).

D36's destroy+create reassigns every window on the destroyed virtual
output to the primary monitor, and the new output that's created a
moment later has no memory of them. Two one-shot KWin scripts bridge
this gap:

  capture_placement(runner, output_name) — logs each moveable app
    window's `internalId` (stable UUID, survives the gap — spike v2
    confirmed) back via console.info, readable from the user journal.

  restore_placement(runner, output_name, ids) — finds the new output
    by name in workspace.screenOrder and calls
    workspace.sendClientToScreen(window, target) for each id.

Read-only verification of every API used here lives in DECISIONS.md
D38. The one exception: sendClientToScreen's arg signature was not
exercised by the spike (would have moved a real window); the fix uses
the conventional (window, output) shape, verified at user-test time.

Never raises. capture returns [] on failure; restore no-ops. Rotation
must not break because KWin scripting is unavailable. All external
commands (qdbus6, journalctl) go through runner.py per project rule;
FakeRunner substitutes in tests.

The JS bodies themselves live in kde_script_templates.py — split purely
to keep both files under the project's 250-line cap.
"""

from __future__ import annotations

import logging
import os
import secrets
import tempfile
from pathlib import Path

from ..runner import Runner
from .kde_script_templates import (
    build_capture_script,
    build_restore_script,
    parse_internal_ids,
)

# qdbus6 /Scripting D-Bus object holds loadScript/unloadScript/
# isScriptLoaded; each loadScript returns an integer N and
# /Scripting/ScriptN then exists to call run() on. All verified live
# in the D38 spike.
QDBUS_CMD = "qdbus6"
KWIN_SERVICE = "org.kde.KWin"
SCRIPTING_PATH = "/Scripting"
SCRIPTING_IFACE = "org.kde.kwin.Scripting"
SCRIPT_IFACE = "org.kde.kwin.Script"
JOURNAL_CMD = "journalctl"
JOURNAL_ARGS = ("--user", "-b", "--no-pager")
QDBUS_TIMEOUT = 5.0
JOURNAL_TIMEOUT = 10.0


def capture_placement(runner: Runner, output_name: str) -> list[str]:
    """Capture the internalIds of windows currently on `output_name`.

    Returns [] on any failure — rotation must not break because KWin
    scripting is unavailable, the script errored, or the journal was
    unreadable. Degraded case is just "windows stay on primary after this
    rotation", which is the status quo bug #2 — no worse than the no-fix
    path.
    """
    tag = "monlet-cap-" + secrets.token_hex(4)
    script = build_capture_script(output_name=output_name, tag=tag)
    logging.info("kde_windows capture: starting for output %s", output_name)

    def warn(msg: str) -> None:
        logging.warning("kde_windows capture: %s", msg)

    if not _load_run_unload(runner, script, warn, tag=tag):
        return []

    result = runner.run([JOURNAL_CMD, *JOURNAL_ARGS], timeout=JOURNAL_TIMEOUT)
    if not result.ok:
        warn(f"journalctl failed: {result.stderr.strip()}")
        return []

    ids = parse_internal_ids(result.stdout, tag)
    logging.info("kde_windows capture: %d window(s) on %s", len(ids), output_name)
    return ids


def restore_placement(
    runner: Runner, output_name: str, internal_ids: list[str]
) -> None:
    """Move the listed windows back onto `output_name`. Best-effort.

    Returns None — the caller has nothing to do with a success/failure
    signal here, and a return value would invite accidentally gating
    rotation on a restore that's purely cosmetic.
    """
    logging.info(
        "kde_windows restore: starting, %d window(s) -> %s",
        len(internal_ids),
        output_name,
    )
    if not internal_ids:
        # No windows to restore — skip the qdbus round-trip entirely.
        return

    script = build_restore_script(output_name=output_name, internal_ids=internal_ids)

    def warn(msg: str) -> None:
        logging.warning("kde_windows restore: %s", msg)

    _load_run_unload(runner, script, warn)


# --- internals ---------------------------------------------------------------


def _load_run_unload(
    runner: Runner, script_text: str, on_failure, *, tag: str = ""
) -> bool:
    """loadScript + run + unloadScript. True iff loadScript succeeded.

    Always attempts unload even if loadScript or run failed — the script
    object persists in KWin once loaded and should be cleaned up.
    `unloadScript(path)` uses the same path we loaded from, which the
    D38 spike verified works on KWin 6.7.3.

    `tag` is unused at this level — it's threaded through only so the
    test wrapper for `_mktemp_script` can record the unique tag
    `capture_placement` generated, then re-derive the same expected
    script body for assertion (see tests/test_kde_windows.py).
    """
    try:
        path = _mktemp_script(script_text, tag=tag)
        load = runner.run(
            [
                QDBUS_CMD,
                KWIN_SERVICE,
                SCRIPTING_PATH,
                f"{SCRIPTING_IFACE}.loadScript",
                str(path),
            ],
            timeout=QDBUS_TIMEOUT,
        )
        if not load.ok:
            on_failure(f"loadScript failed: {load.stderr.strip()}")
            return False
        script_id = load.stdout.strip()
        if not script_id:
            on_failure("loadScript returned empty id")
            return False
        runner.run(
            [
                QDBUS_CMD,
                KWIN_SERVICE,
                f"{SCRIPTING_PATH}/Script{script_id}",
                f"{SCRIPT_IFACE}.run",
            ],
            timeout=QDBUS_TIMEOUT,
        )
        runner.run(
            [
                QDBUS_CMD,
                KWIN_SERVICE,
                SCRIPTING_PATH,
                f"{SCRIPTING_IFACE}.unloadScript",
                str(path),
            ],
            timeout=QDBUS_TIMEOUT,
        )
        return True
    except Exception as exc:
        on_failure(f"exception: {exc}")
        return False
    finally:
        try:
            path.unlink()
        except (OSError, UnboundLocalError):
            pass


def _mktemp_script(text: str, tag: str = "") -> Path:
    """Write `text` to a temp .js file and return its path.

    `tag` is unused in the real implementation — it exists only so tests
    using `_mktemp_to` can record the unique tag the caller generated,
    then re-derive the same expected script body for assertions.
    See tests/test_kde_windows.py.
    """
    fd, p = tempfile.mkstemp(suffix=".js", prefix="monlet-")
    os.write(fd, text.encode("utf-8"))
    os.close(fd)
    return Path(p)
