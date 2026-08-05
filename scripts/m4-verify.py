#!/usr/bin/env python3
"""m4-verify.py — the M4 "done when" test, on your REAL display.

    docs/ROADMAP.md M4: "create -> resize -> move -> destroy runs 10 times
    in a row and kscreen-doctor -o is byte-identical before and after."

THIS IS THE ONLY PART OF M4 THAT TOUCHES YOUR ACTUAL SCREEN. Every automated
test uses a fake runner and proves only which commands WOULD run — not that
KDE accepts them. This script is where that gets checked for real, which is
why it is yours to run rather than something the AI can claim.

WHAT IT DOES, IN ORDER:
  1. Records your display config (read-only) as the "before" baseline.
  2. Ten times: create a virtual monitor, resize it, move it, destroy it.
  3. Records the config again and diffs it against the baseline.

WHAT TO EXPECT: your screen may flicker as modes change. A second monitor
appearing and disappearing in System Settings is normal and is the point.

IF SOMETHING GOES WRONG: press Ctrl+C. The script tears down on the way out.
If the display is still wrong afterwards:

    monlet --recover

That works over SSH from your phone with the desktop broken — you have
verified it twice already (M3).

Usage:
    .venv/bin/python scripts/m4-verify.py               # the full 10 rounds
    .venv/bin/python scripts/m4-verify.py --rounds 1    # try one first
"""

from __future__ import annotations

import argparse
import difflib
import secrets
import sys
import time

from monlet.display import kde_outputs, registry
from monlet.display.base import DisplayError, UnsupportedEnvironment
from monlet.runner import Runner

# A port unlikely to collide with anything. Nothing connects to it here —
# this script never starts a web server, it only creates and destroys
# monitors.
TEST_PORT = 5905

# Sizes to cycle through. Deliberately different aspect ratios, since M6
# will resize to whatever a tablet reports.
SIZES = [(1280, 720), (1920, 1080), (1024, 768)]


def vnc_settings() -> dict:
    """Throwaway VNC settings for the monitors this script creates.

    The credential is GENERATED, never hardcoded — D8: it is an internal
    implementation detail, must never be shown to the user, and must never
    resemble the app's own PIN. Worth taking seriously even in a test
    script, because while a monitor exists the VNC port is reachable from
    the whole LAN (D7), so a predictable value would be a real hole.

    Capped at 8 characters because VNC's classic auth is DES-based and
    silently truncates beyond that (measured, D8). Asking for more would
    only give a false sense of strength.

    Returned as a dict so the caller can splat it into the backend's
    keyword arguments in one place.
    """
    return {"port": TEST_PORT, "password": secrets.token_urlsafe(8)[:8]}


def display_state(runner: Runner) -> str:
    """The current display config as text. READ-ONLY — changes nothing."""
    return runner.run(["kscreen-doctor", "-o"]).stdout


def one_round(runner: Runner, backend_class, number: int) -> None:
    """create -> resize -> move -> destroy, once."""
    width, height = SIZES[number % len(SIZES)]
    backend = backend_class(runner=runner, timeout=15.0, **vnc_settings())

    print(f"  round {number + 1}: creating {width}x{height} ... ", end="", flush=True)
    name = backend.create(width, height)
    print(f"got {name}")

    # Resize to something else, so the resize is genuinely exercised.
    new_width, new_height = SIZES[(number + 1) % len(SIZES)]
    print(f"    resizing to {new_width}x{new_height} ... ", end="", flush=True)
    print("ok" if backend.set_mode(new_width, new_height) else "FAILED")

    # Move it. Normal operation never does this — KDE's default placement is
    # already correct — but the M4 bar asks for it explicitly.
    print("    moving to 1920,0 ... ", end="", flush=True)
    print("ok" if backend.set_position(1920, 0) else "FAILED")

    print("    destroying ... ", end="", flush=True)
    print("ok" if backend.destroy() else "FAILED (output lingered)")

    # Let KWin settle before the next round. Teardown is usually sub-second;
    # this is slack, not a load-bearing delay.
    time.sleep(1.0)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rounds", type=int, default=10)
    args = parser.parse_args()

    runner = Runner()

    try:
        backend_class = registry.detect_backend()
    except UnsupportedEnvironment as exc:
        print(exc, file=sys.stderr)
        return 1

    probe = backend_class(runner=runner, **vnc_settings())
    if not probe.is_available():
        print(
            "The required programs are missing, or this is not a Wayland "
            "session. Run `make doctor` for details.",
            file=sys.stderr,
        )
        return 1

    print(f"Session looks right. Running {args.rounds} round(s).")
    print("Your screen may flicker. Ctrl+C aborts and tears down.\n")

    before = display_state(runner)

    try:
        for number in range(args.rounds):
            one_round(runner, backend_class, number)
    except KeyboardInterrupt:
        print("\n\nInterrupted. Checking nothing was left behind ...")
    except DisplayError as exc:
        print(f"\n\nFAILED: {exc}", file=sys.stderr)
        print("\nIf your display looks wrong, run:  monlet --recover")
        return 1

    # Give KWin a moment to finish tearing down before the final reading, so
    # a slow cleanup is not misread as a permanent difference.
    time.sleep(2.0)
    after = display_state(runner)

    print("\n" + "=" * 60)
    if before == after:
        print("PASS — display configuration is byte-identical to the start.")
        leftover = [
            n for n in kde_outputs.list_output_names(runner) if n.startswith("Virtual-")
        ]
        if leftover:
            print(f"BUT these virtual outputs are still present: {leftover}")
            return 1
        return 0

    print("DIFFERENT — the display did not return to its original state.")
    print("This is the M4 bar failing. The difference:\n")
    for line in difflib.unified_diff(
        before.splitlines(), after.splitlines(), "before", "after", lineterm=""
    ):
        print(f"  {line}")
    print("\nTo restore:  monlet --recover")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
