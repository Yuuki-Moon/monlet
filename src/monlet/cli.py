"""cli — the command-line entry point.

A thin client. It parses arguments, sends a command to the daemon over a Unix
socket, prints the reply, and exits. It must never do real work itself, and it
must never import Qt: `--recover` has to work over SSH with no graphical
session.

TODO(M5): wire these up to the daemon. Every command is a stub for now.
"""

from __future__ import annotations

import argparse
import sys

from . import __version__
from . import recover as recover_module
from .runner import Runner

# Exit codes. 0 = success, 1 = general error, 2 = argparse usage error.
EXIT_OK = 0
EXIT_ERROR = 1
EXIT_NOT_IMPLEMENTED = 3


def build_parser() -> argparse.ArgumentParser:
    """Define the commands from docs/BRIEF.md §5.2."""
    parser = argparse.ArgumentParser(
        prog="monlet",
        description=(
            "Turn a phone or tablet's browser into a wireless second monitor "
            "for KDE Plasma."
        ),
        epilog="Run with no command to toggle: start if stopped, stop if running.",
    )
    parser.add_argument("--version", action="version", version=f"monlet {__version__}")
    parser.add_argument(
        "--recover",
        action="store_true",
        help=(
            "EMERGENCY: force-kill everything, restore the display, and report. "
            "Works with the daemon dead and over SSH."
        ),
    )

    subparsers = parser.add_subparsers(dest="command", metavar="COMMAND")
    subparsers.add_parser("on", help="start, print the QR and PIN, then detach")
    subparsers.add_parser("off", help="stop and tear down the virtual screen")
    subparsers.add_parser("status", help="report state (read-only, changes nothing)")
    subparsers.add_parser(
        "forget", help="clear the remembered device; next connection needs the PIN"
    )
    subparsers.add_parser("config", help="interactive configuration wizard")

    return parser


def main(argv: list[str] | None = None, *, runner: Runner | None = None) -> int:
    """Entry point. Returns the process exit code.

    `runner` defaults to the real Runner. Tests pass a FakeRunner instead —
    see .opencode/skills/display-safety/SKILL.md: nothing in this codebase
    may touch a real display command from a test.
    """
    parser = build_parser()
    args = parser.parse_args(argv)

    # --recover is checked before everything else and deliberately shares no
    # code path with the daemon: it must work when everything else is broken.
    if args.recover:
        report = recover_module.run_recovery(runner or Runner())
        for line in report:
            print(line)
        return EXIT_OK

    if args.command is None:
        print("monlet toggle is not implemented yet (M5).", file=sys.stderr)
        return EXIT_NOT_IMPLEMENTED

    print(f"monlet {args.command} is not implemented yet (M5).", file=sys.stderr)
    return EXIT_NOT_IMPLEMENTED


if __name__ == "__main__":
    raise SystemExit(main())
