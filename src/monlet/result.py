"""result — what happened when an external command ran.

Its own tiny module for one boring reason: both runner.py (the real Runner)
and fake_runner.py (the test stand-in) need it, and if it lived in either one
the two would import each other in a circle.

Import it from `monlet.runner`, which re-exports it.
"""

from __future__ import annotations

from dataclasses import dataclass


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
