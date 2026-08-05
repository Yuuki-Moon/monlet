"""spawn — starting long-running external processes and stopping them again.

WHY THIS IS SEPARATE FROM run():
`runner.run()` starts a command and WAITS for it to finish. That is right for
something that does a job and exits. It is useless for a process that is
supposed to keep running until we stop it, because waiting would hang forever.

Spawning is that other case: start it, get its PID back, keep going. The PID
matters — it goes into the display snapshot so `--recover` can kill the
process later even from a completely different shell, with no memory of this
one (see state.Snapshot.pids).

This lives in its own file rather than inside runner.py purely to keep both
under the project's 200-line cap. Import it from `monlet.runner`, which
re-exports it — callers should not need to know about this split.
"""

from __future__ import annotations

import os
import signal
import subprocess
import time
from dataclasses import dataclass, field


@dataclass
class Spawned:
    """A process we started and are still responsible for.

    NOT frozen, unlike runner.Result. A Result records something that already
    finished; this describes something still alive, whose state genuinely
    changes over time.
    """

    command: list[str]
    pid: int
    # The underlying subprocess handle. Private by convention (leading
    # underscore) — callers use the methods below, not this.
    _process: subprocess.Popen = field(repr=False)

    def is_running(self) -> bool:
        """True if the process is still alive.

        Needed because krfb-virtualmonitor can fail AFTER starting: it prints
        nothing to stdout or stderr, and its errors only reach
        `journalctl --user` (RESEARCH.md). "Did it die immediately?" is the
        only failure signal available to us, so it must be checkable.
        """
        # poll() returns None while running, or the exit code once finished.
        # It also reaps the process, which is what stops a finished child
        # lingering as a zombie.
        return self._process.poll() is None

    def terminate(self, timeout: float = 5.0) -> bool:
        """Stop the process with SIGTERM. Returns True once it is gone.

        SIGTERM, never SIGINT. krfb-virtualmonitor explicitly IGNORES SIGINT
        — confirmed via the SigIgn bitmap in /proc/<pid>/status, where
        `kill -INT` had zero effect (RESEARCH.md Block C, docs/DECISIONS.md
        D5). A stop built on SIGINT would silently do nothing at all.

        If SIGTERM is not enough within `timeout`, escalates to SIGKILL.
        RESEARCH.md measured that even SIGKILL leaves the display
        byte-identical to baseline, because KWin tears the virtual output
        down itself as soon as the owning process dies — so escalating is
        safe, not a last-resort gamble.
        """
        if not self.is_running():
            return True  # Already gone. A normal outcome, not a failure.

        try:
            self._process.terminate()  # SIGTERM
            self._process.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            # Ignored or wedged. SIGKILL cannot be caught or ignored.
            self._process.kill()
            try:
                self._process.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                return False  # Unkillable (stuck in the kernel). Report it.
        except ProcessLookupError:
            # It exited between our is_running() check and the signal. Fine.
            return True

        return not self.is_running()


@dataclass
class FakeSpawned:
    """A stand-in for Spawned, for tests. No real process ever exists.

    Same methods as the real thing so calling code cannot tell the
    difference. See .opencode/skills/display-safety/SKILL.md: a test must
    never start a real krfb-virtualmonitor.
    """

    command: list[str]
    pid: int
    running: bool = True

    def is_running(self) -> bool:
        return self.running

    def terminate(self, timeout: float = 5.0) -> bool:
        self.running = False
        return True


def spawn_process(
    command: list[str], env: dict[str, str] | None = None
) -> subprocess.Popen:
    """Start `command` in the background and return the handle.

    Called only by Runner.spawn(). Kept as a plain function so the awkward
    Popen arguments are explained in exactly one place.
    """
    if not command:
        raise ValueError("command must not be empty")

    # Merged over the current environment, never replacing it: dropping PATH
    # would mean the program might not even be found. Same rule as run().
    merged_env = {**os.environ, **env} if env else None

    return subprocess.Popen(  # noqa: S603 - list form, shell=False
        command,
        # A long-running process we are not reading from must not inherit our
        # terminal. If it wrote enough output to fill a pipe nobody drains,
        # it would block forever on its own stdout.
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        env=merged_env,
        # Its own session, so it survives the terminal closing. `monlet on`
        # detaches and the user closes the window; without this the child
        # receives that terminal's SIGHUP and the virtual monitor vanishes.
        start_new_session=True,
    )


def wait_for_exit(process: subprocess.Popen, timeout: float) -> bool:
    """Poll until `process` exits, or `timeout` passes. True if it exited.

    Polling rather than a blind sleep — a fixed sleep is either a race on a
    slow machine or wasted time on a fast one.
    """
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if process.poll() is not None:
            return True
        time.sleep(0.05)
    return False


# Re-exported so callers importing from here get the signal constant too,
# rather than each guessing which one is correct. See D5.
STOP_SIGNAL = signal.SIGTERM
