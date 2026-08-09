"""cli — the command-line entry point.

A thin client. It parses arguments, sends a command to the daemon over a Unix
socket, prints the reply, and exits. It must never do real work itself, and it
must never import Qt: `--recover` has to work over SSH with no graphical
session.

on/off/status/forget/toggle are real (M5) -- the actual spawn-poll-print
logic lives in cli_commands.py, split out to keep this file thin and short.
`config` is still a stub (M7, the wizard). `--recover` (M3) and `first-light`
(M4.5) are both real already; neither talks to a daemon, on purpose.
"""

from __future__ import annotations

import argparse
import sys

from . import __version__, cli_commands
from . import recover as recover_module
from .runner import Runner

# Imported lazily inside main(), not at module level, even though this file
# has no leak-test restriction on it: first_light_cli pulls in aiohttp and
# the display/capture seams, which is unnecessary weight for every other
# command (including --recover, which must stay as fast and dependency-free
# as possible -- it is the emergency path).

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
    subparsers.add_parser("on", help="start, print the URL, then detach")
    subparsers.add_parser("off", help="stop and tear down the virtual screen")
    subparsers.add_parser("status", help="report state (read-only, changes nothing)")
    subparsers.add_parser(
        "forget", help="clear the remembered device; next connection needs the PIN"
    )
    subparsers.add_parser("config", help="interactive configuration wizard")
    subparsers.add_parser(
        "first-light",
        help=(
            "M4.5 only: foreground, no daemon, no PIN. Creates the monitor, "
            "serves the page, prints a URL, tears down on Ctrl+C."
        ),
    )
    # Hidden -- no help text, not listed by --help. This is what `on` spawns
    # in the background (cli_commands.py); a person should run `monlet on`,
    # never this directly. See daemon_cli.py's module docstring.
    subparsers.add_parser("_run-daemon")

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

    actual_runner = runner or Runner()

    if args.command is None:
        return cli_commands.cmd_toggle(actual_runner)

    if args.command == "on":
        return cli_commands.cmd_on(actual_runner)

    if args.command == "off":
        return cli_commands.cmd_off()

    if args.command == "status":
        return cli_commands.cmd_status()

    if args.command == "forget":
        return cli_commands.cmd_forget()

    if args.command == "first-light":
        from . import first_light_cli

        return first_light_cli.cmd_first_light()

    if args.command == "_run-daemon":
        from . import daemon_cli

        return daemon_cli.main()

    print(f"monlet {args.command} is not implemented yet (M7).", file=sys.stderr)
    return EXIT_NOT_IMPLEMENTED


if __name__ == "__main__":
    raise SystemExit(main())
