"""cli_commands — the on/off/status/forget/toggle logic, split out of cli.py.

cli.py's own docstring says it must stay a thin, argparse-and-dispatch
client. Five commands' worth of "spawn the daemon, poll until it answers,
print something sensible" would make that file hard to read in one sitting
(the project's top constraint, AGENTS.md) -- so that logic lives here
instead, and cli.py just calls into it.

`send_command` is injected everywhere (defaults to ipc.send_command) purely
so tests can drive these functions without a real daemon process anywhere
-- see tests/test_cli_commands.py. `runner` is injected the same way every
other module in this project injects it (docs/ARCHITECTURE.md: nothing
calls subprocess directly).
"""

from __future__ import annotations

import sys
import time

from . import ipc, paths, qr
from .runner import Runner

# How long cmd_on()/cmd_toggle() wait for the freshly-spawned daemon to
# answer `status` with ready=True before giving up and reporting a timeout.
# Generous: the daemon's own work (spawning krfb-virtualmonitor, waiting for
# the output to register, ~1s per RESEARCH.md) has to fit inside it.
READY_TIMEOUT = 15.0
POLL_INTERVAL = 0.1


def _is_running(send_command) -> dict | None:
    """The current `status` reply, or None if nothing is listening."""
    try:
        return send_command(paths.socket_file(), {"cmd": "status"})
    except ipc.IPCError:
        return None


def _spawn_daemon(runner: Runner) -> None:
    runner.spawn([sys.executable, "-m", "monlet", "_run-daemon"])


def _wait_until_ready(send_command, *, timeout: float, poll_interval: float) -> dict:
    """Poll `status` until ready=True or error is set. Never a blind sleep
    for the final check -- same "poll, don't sleep" rule as kde_outputs.py.
    """
    deadline = time.monotonic() + timeout
    reply = None
    while time.monotonic() < deadline:
        reply = _is_running(send_command)
        if reply is not None:
            data = reply["data"]
            if data["ready"] or data["error"]:
                return reply
        time.sleep(poll_interval)
    raise TimeoutError("the daemon did not answer in time")


def cmd_on(
    runner: Runner,
    *,
    send_command=ipc.send_command,
    poll_interval: float = POLL_INTERVAL,
) -> int:
    """`monlet on` — start the daemon if it isn't already running."""
    if _is_running(send_command) is not None:
        print("monlet is already running.")
        return 0

    _spawn_daemon(runner)

    try:
        reply = _wait_until_ready(
            send_command, timeout=READY_TIMEOUT, poll_interval=poll_interval
        )
    except TimeoutError as exc:
        print(exc, file=sys.stderr)
        return 1

    data = reply["data"]
    if data["error"]:
        print(data["error"], file=sys.stderr)
        return 1

    print(f"Open this on your tablet: {data['url']}")
    # Pulled forward from M7 (D26), same reasoning as first_light.py's copy
    # of this line -- no PIN check exists yet, so this only saves typing.
    print(qr.render(data["url"]))
    print(f"PIN: {data['pin']}")
    return 0


def cmd_off(*, send_command=ipc.send_command) -> int:
    """`monlet off` — graceful stop. Safe to call when nothing is running."""
    if _is_running(send_command) is None:
        print("monlet is not running.")
        return 0

    send_command(paths.socket_file(), {"cmd": "off"})
    print("Stopped.")
    return 0


def cmd_status(*, send_command=ipc.send_command) -> int:
    """`monlet status` — read-only, touches nothing."""
    reply = _is_running(send_command)
    if reply is None:
        print("monlet is not running.")
        return 0

    data = reply["data"]
    if data["ready"]:
        print(f"monlet is running: {data['url']}")
        # Same QR as `on` prints. `status` is the command you run when you
        # have lost the original terminal, so it is exactly when you need
        # the code again -- printing the URL alone would send you hunting
        # for a scrollback that may be gone.
        print(qr.render(data["url"]))
        if data["pin"]:
            print(f"PIN: {data['pin']}")
        if data["error"]:
            print(data["error"])
    elif data["error"]:
        print(f"monlet failed to start: {data['error']}")
    else:
        # Not ready and no error means either "still coming up" or "was up,
        # has since stopped, nobody recorded why". Both are genuinely
        # indistinguishable from here, so say so rather than guess -- the
        # old wording asserted "starting..." for a daemon that had already
        # finished and torn its web server down.
        print("monlet is not serving (starting up, or already stopped).")
        print("Run `monlet off` then `monlet on` if this persists.")
    return 0


def cmd_forget(*, send_command=ipc.send_command) -> int:
    """`monlet forget` — clear the remembered device. Needs a live daemon."""
    if _is_running(send_command) is None:
        print("monlet is not running.", file=sys.stderr)
        return 1

    reply = send_command(paths.socket_file(), {"cmd": "forget"})
    if not reply["ok"]:
        print(reply["error"], file=sys.stderr)
        return 1

    print("Forgotten.")
    return 0


def cmd_toggle(
    runner: Runner,
    *,
    send_command=ipc.send_command,
    poll_interval: float = POLL_INTERVAL,
) -> int:
    """No-argument `monlet` — start if stopped, stop if running."""
    if _is_running(send_command) is None:
        return cmd_on(runner, send_command=send_command, poll_interval=poll_interval)
    return cmd_off(send_command=send_command)
