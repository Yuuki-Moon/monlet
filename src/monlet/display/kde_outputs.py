"""kde_outputs — finding out what KDE thinks the display layout is.

Split from kde_wayland.py to keep both files under the 200-line cap. This
half is read-only: it asks kscreen-doctor what exists and waits for things to
appear or disappear. It never changes anything.

TWO MEASURED FACTS DRIVE THIS WHOLE FILE (RESEARCH.md Block C):

1. THE OUTPUT NAME IS NOT WHAT YOU ASKED FOR. Requesting `--name testscreen`
   produced an output called `Virtual-testscreen`. Never build the name from
   the argument — look at what actually appeared.

2. IT TAKES ABOUT A SECOND TO REGISTER. So we poll rather than sleeping a
   fixed amount: a blind sleep is either a race on a slow machine or wasted
   time on a fast one.
"""

from __future__ import annotations

import json
import os
import time

from ..runner import Runner

# KDE prefixes virtual outputs with this. Measured, not assumed.
VIRTUAL_PREFIX = "Virtual-"

# How often to re-ask while waiting. Fast enough to feel instant against the
# ~1s registration time, slow enough not to spin the CPU.
POLL_INTERVAL = 0.1


def is_wayland_session() -> bool:
    """True if this is a Wayland session.

    D1: krfb-virtualmonitor refuses to start on X11 by design, exiting with
    "Virtual Monitors are only supported on Wayland". So there is no point
    attempting anything unless this is true. Read-only, and never raises —
    callers use it to decide what to do.
    """
    return os.environ.get("XDG_SESSION_TYPE", "").strip().lower() == "wayland"


def virtual_output_name(requested_name: str) -> str:
    """The output name KDE will actually create for `requested_name`.

    One function so the prefix rule lives in exactly one place. Used to
    RECOGNISE the output once it exists — never as a substitute for checking
    that it really appeared.
    """
    return f"{VIRTUAL_PREFIX}{requested_name}"


def list_output_names(runner: Runner, env: dict[str, str] | None = None) -> list[str]:
    """Every output name KDE currently knows about.

    Returns an empty list on any failure rather than raising. This is called
    in a polling loop where "the command failed" and "it isn't there yet"
    deserve the same response: wait and try again.

    Uses `-j` alone, NEVER `-o -j`. The latter prints valid JSON followed by
    extra ANSI-coloured text, which breaks json.loads() — measured directly,
    and the same trap already corrected for state.py in BRIEF §5.3.
    """
    result = runner.run(["kscreen-doctor", "-j"], env=env)
    if not result.ok:
        return []

    try:
        raw = json.loads(result.stdout)
        return [output["name"] for output in raw["outputs"]]
    except (json.JSONDecodeError, KeyError, TypeError):
        # Malformed output is a "not yet", not a crash. If it never becomes
        # valid, the caller's timeout is what reports the problem.
        return []


def find_virtual_output(
    runner: Runner,
    requested_name: str,
    timeout: float = 10.0,
    env: dict[str, str] | None = None,
) -> str | None:
    """Wait for our virtual output to appear. Returns its real name, or None.

    None means it never showed up within `timeout` — which is the main way
    we learn that the virtual monitor failed to start, since the program
    that creates it prints nothing to stdout or stderr (its errors go only
    to the systemd journal).

    Matches the exact expected name rather than any Virtual-* output, so
    another tool's virtual monitor is never mistaken for ours. Resizing or
    destroying something we do not own would be a genuinely bad bug.
    """
    expected = virtual_output_name(requested_name)
    deadline = time.monotonic() + timeout

    while True:
        if expected in list_output_names(runner, env):
            return expected
        if time.monotonic() >= deadline:
            return None
        time.sleep(POLL_INTERVAL)


def wait_until_gone(
    runner: Runner,
    output_name: str,
    timeout: float = 10.0,
    env: dict[str, str] | None = None,
) -> bool:
    """Wait for `output_name` to disappear. True once it has.

    Returns True immediately if it was never there — teardown also runs on
    the error path, where the state is unknown and "already gone" is a
    perfectly good outcome.

    In practice this is usually instant: KWin tears the virtual output down
    by itself within about a second of the owning process dying, even on
    SIGKILL (measured, RESEARCH.md Block F).
    """
    deadline = time.monotonic() + timeout

    while True:
        if output_name not in list_output_names(runner, env):
            return True
        if time.monotonic() >= deadline:
            return False
        time.sleep(POLL_INTERVAL)
