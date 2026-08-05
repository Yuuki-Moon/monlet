"""runner — the single place external commands are executed.

WHY THIS MODULE EXISTS, AND WHY IT MATTERS MORE THAN IT LOOKS:

This project's job is orchestrating external programs (krfb-virtualmonitor,
kscreen-doctor, websockify). Some of those change the display configuration.
If tests ran them for real, running the test suite could break the developer's
screen.

So every external command goes through here, and tests substitute a fake that
records what *would* have run and returns canned output. Nothing else in the
codebase may call subprocess directly — that is a bug, not a style preference.

docs/BRIEF.md §6.8 calls this the single most important structural decision in
the codebase, which is why it is written first.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Result:
    """What happened when a command ran.

    Frozen (immutable) so a caller cannot accidentally rewrite history — a
    Result is a record of the past, not a mutable object.
    """

    command: list[str]
    returncode: int
    stdout: str
    stderr: str

    @property
    def ok(self) -> bool:
        """True if the command exited successfully (exit code 0)."""
        return self.returncode == 0


class CommandNotFound(Exception):
    """Raised when the program to run is not installed.

    Kept separate from a failed run: "websockify isn't installed" needs a very
    different message from "websockify ran and returned an error".
    """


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
                 Used by --recover to set WAYLAND_DISPLAY for kscreen-doctor,
                 since a bare SSH shell usually doesn't have it set. None
                 (the default) runs with the environment unchanged.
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

    def which(self, program: str) -> str | None:
        """Return the full path to `program`, or None if it is not installed."""
        return shutil.which(program)


@dataclass
class FakeRunner:
    """A stand-in for Runner, for tests. Never touches the system.

    Records every command it was asked to run so a test can assert on what
    *would* have happened, and returns canned results.

    TODO(M3): grow this as real command-running code appears. Keep it boring.
    """

    # Queued results, returned in order. If empty, a default success is used.
    results: list[Result] = field(default_factory=list)
    # Every command passed to run(), in order.
    calls: list[list[str]] = field(default_factory=list)
    # The `env` passed to each run() call, in the same order as `calls`, so
    # tests can check index-by-index. A separate list (not folded into
    # `calls`) so every existing `fake.calls == [...]` assertion in the test
    # suite keeps working unchanged.
    envs: list[dict[str, str] | None] = field(default_factory=list)
    # Programs which which() should report as installed.
    installed: set[str] = field(default_factory=set)

    def run(
        self,
        command: list[str],
        *,
        timeout: float | None = 30.0,
        check: bool = False,
        env: dict[str, str] | None = None,
    ) -> Result:
        if not command:
            raise ValueError("command must not be empty")

        self.calls.append(list(command))
        self.envs.append(env)

        if self.results:
            result = self.results.pop(0)
        else:
            result = Result(command=list(command), returncode=0, stdout="", stderr="")

        if check and not result.ok:
            raise RuntimeError(
                f"command failed ({result.returncode}): {' '.join(command)}"
            )
        return result

    def which(self, program: str) -> str | None:
        return f"/usr/bin/{program}" if program in self.installed else None
