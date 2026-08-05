"""kde_errors — the error messages the KDE backend produces.

Here rather than inline for two reasons: it keeps kde_wayland.py under the
200-line cap, and it puts every message a user might see in one place, where
they can be read together and kept consistent.

THESE MESSAGES MATTER MORE THAN USUAL. The program that creates the virtual
monitor prints NOTHING to stdout or stderr — its errors go only to the
systemd journal (measured, RESEARCH.md). So a failed launch looks like
silence, and if these messages do not say where to look, the user is stuck
with no information at all.

Still matches the kde_*.py pattern, so the leak test allows KDE names here.
"""

from __future__ import annotations

VIRTUAL_MONITOR_CMD = "krfb-virtualmonitor"


def journal_hint() -> str:
    """The command that shows why the virtual monitor failed.

    Its own function because it belongs in every launch-failure message, and
    a wrong copy in one of them would send the user somewhere useless.
    """
    return f"    journalctl --user -t {VIRTUAL_MONITOR_CMD} -n 20"


def snapshot_failed(reason: str) -> str:
    return (
        "refusing to create a virtual monitor: could not save a snapshot of "
        f"your current display first ({reason}).\n"
        "Without one there would be no way to undo a mistake, so nothing "
        "has been changed."
    )


def already_running(output_name: str) -> str:
    return (
        f"a virtual monitor is already running ({output_name}). "
        "Destroy it before creating another one."
    )


def exited_immediately() -> str:
    return (
        f"{VIRTUAL_MONITOR_CMD} exited immediately.\n"
        "It writes no error messages to the terminal, so check its log:\n"
        f"{journal_hint()}\n"
        "A common cause is the port already being in use."
    )


def output_never_appeared(timeout: float) -> str:
    return (
        f"the virtual monitor did not appear within {timeout:g} seconds.\n"
        f"{VIRTUAL_MONITOR_CMD} is running, but KDE never registered a "
        "display output for it. Check its log:\n"
        f"{journal_hint()}"
    )


def nothing_created() -> str:
    return "no virtual monitor exists yet — call create() first."


def negative_position(x: int, y: int) -> str:
    return (
        f"position ({x},{y}) is negative, which KDE rejects outright.\n"
        "To place the virtual monitor to the LEFT of your main screen, move "
        "the PRIMARY monitor's origin to the right instead — the virtual "
        "one cannot have negative coordinates."
    )
