"""recover — the --recover emergency path.

WHY THIS EXISTS:
This is the safety net for when something has gone wrong: a stuck daemon, a
crashed krfb-virtualmonitor, a display left in a broken state. It must work
even if nothing else does — no daemon, no graphical session, no Qt. See
docs/BRIEF.md §5.3 and docs/ARCHITECTURE.md "Recovery path".

The five steps, in order:
  1. Read the snapshot (missing/corrupt is reported, not fatal)
  2. Force-kill recorded PIDs, plus stray krfb-virtualmonitor/websockify
  3. Reapply the real (non-virtual) outputs' mode and position
  4. Disable any virtual output the snapshot remembers
  5. Return a plain-text report of what happened

EVERY STEP DEGRADES GRACEFULLY. A failure in one step is recorded in the
report and the next step still runs — run_recovery() itself never raises.
That is the whole point of --recover being usable when everything else is
broken.
"""

from __future__ import annotations

from . import state
from .runner import Runner

# Kill signal for step 2. SIGKILL, not SIGTERM: this is the emergency path,
# not the graceful `monlet off` stop. RESEARCH.md measured that SIGKILL alone
# (no cleanup code in the target ever running) still leaves the display
# byte-identical to baseline — it is safe, and it cannot be ignored the way a
# process can ignore SIGTERM or SIGINT.
KILL_SIGNAL = "-KILL"

# Process-name patterns for stray processes not tied to a recorded PID.
# Matches BRIEF §5.3's "our naming convention".
#
# "_run-daemon" was added 2026-08-09, found live during M5 verification:
# killing krfb-virtualmonitor (step 2, below) out from under a running
# daemon orphans the daemon ITSELF -- it is not display-mutating, so it was
# never a recorded PID (state.py only records the backend's process), and
# without this pattern it kept holding the socket and reporting "running"
# for a screen --recover had just removed. Matches the hidden `_run-daemon`
# subcommand's own argv (`python -m monlet _run-daemon`, see daemon_cli.py
# and cli.py), not a display tool -- so this list is no longer purely
# display-mutating processes, just "everything this project can leave
# orphaned that --recover is responsible for cleaning up".
STRAY_PROCESS_PATTERNS = ["krfb-virtualmonitor", "websockify", "_run-daemon"]


def _kill_recorded_pids(runner: Runner, pids: list[int], report: list[str]) -> None:
    for pid in pids:
        result = runner.run(["kill", KILL_SIGNAL, str(pid)])
        if result.ok:
            report.append(f"killed pid {pid}")
        else:
            # Most common cause: the process was already dead. Not an error
            # worth stopping for — just say so and move on.
            report.append(f"pid {pid}: {result.stderr.strip() or 'already gone'}")


def _kill_stray_processes(runner: Runner, report: list[str]) -> None:
    for pattern in STRAY_PROCESS_PATTERNS:
        result = runner.run(["pkill", KILL_SIGNAL, "-f", pattern])
        # pkill exits 1 when nothing matched — that is success, not failure,
        # for our purposes: "nothing to clean up" is a fine outcome.
        if result.ok:
            report.append(f"killed stray {pattern} process(es)")
        else:
            report.append(f"no stray {pattern} process found")


def _restore_real_outputs(
    runner: Runner,
    outputs: list[state.OutputInfo],
    report: list[str],
    env: dict[str, str] | None,
) -> None:
    for output in outputs:
        if output.is_virtual:
            continue
        result = runner.run(
            [
                "kscreen-doctor",
                f"output.{output.name}.mode.{output.mode_name}",
                f"output.{output.name}.position.{output.x},{output.y}",
            ],
            env=env,
        )
        if result.ok:
            report.append(f"restored {output.name} to {output.mode_name}")
        else:
            report.append(f"could not restore {output.name}: {result.stderr.strip()}")


def _disable_virtual_outputs(
    runner: Runner,
    outputs: list[state.OutputInfo],
    report: list[str],
    env: dict[str, str] | None,
) -> None:
    for output in outputs:
        if not output.is_virtual:
            continue
        result = runner.run(
            ["kscreen-doctor", f"output.{output.name}.disable"], env=env
        )
        if result.ok:
            report.append(f"disabled leftover virtual output {output.name}")
        else:
            # RESEARCH.md: KWin usually tears this down on its own already,
            # so "nothing to disable" is the expected common case, not a bug.
            report.append(f"{output.name}: {result.stderr.strip() or 'already gone'}")


def run_recovery(runner: Runner) -> list[str]:
    """Run every recovery step and return a plain-text report.

    Never raises. Every step is wrapped so a failure is recorded in the
    report instead of stopping the remaining steps — see docs/BRIEF.md §5.3:
    "if step 3 fails it still attempts steps 4 and 5".
    """
    report: list[str] = []

    try:
        snapshot = state.read()
    except state.SnapshotUnavailable as exc:
        report.append(f"no snapshot available: {exc}")
        snapshot = state.Snapshot()

    # kscreen-doctor needs WAYLAND_DISPLAY to reach the compositor. A bare
    # SSH shell usually doesn't have it set — measured directly, it aborts
    # with a Qt platform-plugin error without it. Reuse whatever was
    # recorded at capture time instead of guessing; None (old snapshot, or
    # capture happened with it unset) falls back to the current shell's own
    # environment, same as before this fix.
    env = (
        {"WAYLAND_DISPLAY": snapshot.wayland_display}
        if snapshot.wayland_display
        else None
    )

    _kill_recorded_pids(runner, snapshot.pids, report)
    _kill_stray_processes(runner, report)
    _restore_real_outputs(runner, snapshot.outputs, report, env)
    _disable_virtual_outputs(runner, snapshot.outputs, report, env)

    report.append("recovery finished")
    return report
