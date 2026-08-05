"""runner — the single place external commands are executed.

WHY THIS MODULE EXISTS, AND WHY IT MATTERS MORE THAN IT LOOKS:

This project's job is orchestrating external programs. Some of those change
the display configuration. If tests ran them for real, running the test suite
could break the developer's screen.

So every external command goes through here, and tests substitute a fake that
records what *would* have run and returns canned output. Nothing else in the
codebase may call subprocess directly — that is a bug, not a style preference.

Two ways to run something, and picking the wrong one is the easy mistake:
  run()   — start it and WAIT for it to finish. For commands that do a job
            and exit.
  spawn() — start it and keep going. For a process meant to stay alive until
            we stop it, whose PID we record so --recover can kill it later.

spawn() and its Spawned handle live in spawn.py (to keep both files under the
200-line cap) and are re-exported here, so callers only ever import from
`monlet.runner`.

docs/BRIEF.md §6.8 calls this the single most important structural decision in
the codebase, which is why it is written first.
"""

from __future__ import annotations

import os
import shutil
import subprocess

from .fake_runner import FakeRunner
from .result import CommandNotFound, Result
from .spawn import FakeSpawned, Spawned, spawn_process

# Re-exported so nothing outside this module needs to know about the file
# split. `from monlet.runner import FakeRunner` is the supported way to get
# it, and every existing import in the project keeps working unchanged.
__all__ = [
    "CommandNotFound",
    "FakeRunner",
    "FakeSpawned",
    "Result",
    "Runner",
    "Spawned",
]


class Runner:
    """Runs external commands for real. The production implementation."""

    def run(
        self,
        command: list[str],
        *,
        timeout: float | None = 30.0,
        check: bool = False,
        env: dict[str, str] | None = None,
    ) -> Result:
        """Run `command` and wait for it to finish.

        command: program and arguments as a list, e.g. ["kscreen-doctor", "-o"].
                 A list (never a single string) means the shell is not involved,
                 so spaces and quotes in arguments cannot be misread as syntax.
        timeout: seconds before giving up. None waits forever — only use that
                 for something known to be fast.
        check:   if True, raise on a non-zero exit instead of returning it.
        env:     extra environment variables for the child process, MERGED
                 over the current environment (PATH etc. always survive).
                 Used by --recover to set WAYLAND_DISPLAY for the display
                 tool, since a bare SSH shell usually doesn't have it set.
                 None (the default) runs with the environment unchanged.
        """
        if not command:
            raise ValueError("command must not be empty")

        merged_env = {**os.environ, **env} if env else None

        try:
            completed = subprocess.run(  # noqa: S603 - list form, shell=False
                command,
                capture_output=True,
                text=True,
                timeout=timeout,
                check=False,  # we handle failure ourselves, see `check` below
                env=merged_env,
            )
        except FileNotFoundError as exc:
            raise CommandNotFound(
                f"{command[0]!r} is not installed or not on PATH"
            ) from exc
        except subprocess.TimeoutExpired as exc:
            # A timeout is a failure, not a crash. Report it like any other
            # failed command so callers only need one error path.
            return Result(
                command=list(command),
                returncode=124,  # conventional exit code for timeout
                stdout=exc.stdout or "",
                stderr=f"timed out after {timeout}s",
            )

        result = Result(
            command=list(command),
            returncode=completed.returncode,
            stdout=completed.stdout,
            stderr=completed.stderr,
        )

        if check and not result.ok:
            raise RuntimeError(
                f"command failed ({result.returncode}): {' '.join(command)}\n"
                f"{result.stderr.strip()}"
            )
        return result

    def spawn(
        self, command: list[str], *, env: dict[str, str] | None = None
    ) -> Spawned:
        """Start `command` in the background and return a handle to it.

        Unlike run(), this does NOT wait. Use it for a process that stays
        alive until we stop it — the returned handle carries the PID, which
        goes into the display snapshot so --recover can kill it later.

        Raises CommandNotFound if the program is not installed, matching
        run()'s behaviour so callers only learn one error type.
        """
        try:
            process = spawn_process(command, env)
        except FileNotFoundError as exc:
            raise CommandNotFound(
                f"{command[0]!r} is not installed or not on PATH"
            ) from exc

        return Spawned(command=list(command), pid=process.pid, _process=process)

    def which(self, program: str) -> str | None:
        """Return the full path to `program`, or None if it is not installed."""
        return shutil.which(program)
