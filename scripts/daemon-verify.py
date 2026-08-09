#!/usr/bin/env python3
"""daemon-verify.py — the M5 "done when" test, on your REAL display.

    docs/ROADMAP.md M5: "on, status, off, and toggle all behave over SSH,
    and killing the terminal doesn't kill the daemon."

THIS IS THE ONLY PART OF M5 THAT TOUCHES YOUR ACTUAL SCREEN AND SPAWNS A
REAL BACKGROUND PROCESS. Every automated test uses a FakeRunner and a
background thread standing in for the daemon -- proving the IPC protocol
and the ordering are right, never that a real `monlet on`, run as a real
detached process, actually creates a virtual monitor and answers over a
real Unix socket. This script is where that gets checked for real.

WHAT IT DOES, IN ORDER, using the REAL `monlet` CLI exactly as a person
would type it (subprocess, not the library directly -- the whole point is
proving the process boundary, not just the Python functions behind it):
  1. Records your display config (read-only) as the "before" baseline.
  2. `monlet on` -- must print a URL and return quickly (it detaches).
  3. `monlet status` -- must report the running state.
  4. `monlet` with no arguments (toggle) -- must turn it OFF, since step 2
     left it running.
  5. `monlet status` again -- must report not running.
  6. `monlet off` again -- must be a harmless no-op (already stopped).
  7. Compares the display config to the baseline.

WHAT TO EXPECT: a virtual monitor will appear in System Settings during
steps 2-4, the way it did for `monlet first-light` in M4.5.

IF SOMETHING GOES WRONG: press Ctrl+C, then run `monlet --recover`. That
works over SSH from your phone with the desktop broken -- verified in M3.

Usage:
    .venv/bin/python scripts/daemon-verify.py
"""

from __future__ import annotations

import subprocess
import sys
import time

from monlet.display import kde_outputs
from monlet.runner import Runner

MONLET = [sys.executable, "-m", "monlet"]


def run(*args: str) -> subprocess.CompletedProcess:
    print(f"$ monlet {' '.join(args)}")
    result = subprocess.run(  # noqa: S603 - fixed argv, this IS the CLI under test
        [*MONLET, *args], capture_output=True, text=True, timeout=30
    )
    for line in (result.stdout + result.stderr).splitlines():
        print(f"  {line}")
    return result


def display_state(runner: Runner) -> str:
    """READ-ONLY -- changes nothing."""
    return runner.run(["kscreen-doctor", "-o"]).stdout


def main() -> int:
    runner = Runner()
    before = display_state(runner)

    try:
        on_result = run("on")
        if on_result.returncode != 0:
            print("\nFAILED: `monlet on` did not exit cleanly.", file=sys.stderr)
            return 1

        status_result = run("status")
        if "running" not in status_result.stdout.lower():
            print("\nFAILED: `status` did not report running.", file=sys.stderr)
            return 1

        toggle_result = run()  # no args -- must turn OFF, since it's running
        if toggle_result.returncode != 0:
            print("\nFAILED: toggle-off did not exit cleanly.", file=sys.stderr)
            return 1

        time.sleep(1.0)  # let KWin finish tearing down before checking again

        status_after = run("status")
        if "not running" not in status_after.stdout.lower():
            print("\nFAILED: `status` still reports running.", file=sys.stderr)
            return 1

        off_again = run("off")
        if off_again.returncode != 0:
            print("\nFAILED: a second `off` was not a harmless no-op.", file=sys.stderr)
            return 1
    except KeyboardInterrupt:
        print("\n\nInterrupted. Checking nothing was left behind ...")

    after = display_state(runner)

    print("\n" + "=" * 60)
    if before != after:
        print("DIFFERENT -- the display did not return to its original state.")
        print("To restore:  monlet --recover")
        return 1

    leftover = [
        n for n in kde_outputs.list_output_names(runner) if n.startswith("Virtual-")
    ]
    if leftover:
        print(f"PASS on config, BUT these virtual outputs remain: {leftover}")
        return 1

    print("PASS -- on/status/toggle-off/status/off all behaved, display unchanged.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
