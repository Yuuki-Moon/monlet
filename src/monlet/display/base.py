"""base — the display backend interface. Deliberately tiny.

A "backend" is one way of creating a virtual monitor. There is exactly one
real implementation (KDE on Wayland); the rest are stubs that explain why
they cannot work.

SIX METHODS, AND IT DOES NOT GROW. If a backend seems to need a seventh,
that is a signal the abstraction is wrong — say so rather than widening it
(docs/BRIEF.md §5.10). tests/test_display_base.py enforces the number.

Note for anyone comparing against docs/BRIEF.md §5.10: it originally listed
EIGHT methods, adding snapshot() and restore(). Those are deliberately not
here. state.py already does snapshot and restore, it is what --recover uses,
and it was verified live by breaking a real display over SSH. Duplicating it
behind this seam would give one job two code paths, and every backend's copy
would be identical. See docs/DECISIONS.md D19.
"""

from __future__ import annotations

from abc import ABC, abstractmethod


class UnsupportedEnvironment(Exception):
    """Raised when the current desktop or session cannot host a virtual monitor.

    Its own type, not a bare Exception, so the CLI can catch exactly this and
    print a friendly explanation while letting real bugs surface normally.
    """


class DisplayError(Exception):
    """Raised when a supported backend tried something and it failed.

    Kept separate from UnsupportedEnvironment: "your desktop cannot do this"
    and "your desktop should have done this but didn't" need very different
    messages and very different responses from the user.
    """


class DisplayBackend(ABC):
    """What every display backend must be able to do.

    ABC = Abstract Base Class: a class that cannot be instantiated directly
    and lists the methods a subclass must provide. If a subclass forgets one,
    Python raises an error when it is constructed rather than much later at
    the call site.
    """

    @abstractmethod
    def is_available(self) -> bool:
        """True if this backend can actually run here, right now.

        Checks the session type and that the needed programs are installed.
        Must never raise and must never change anything — callers use it to
        decide, and a check with side effects is a trap.
        """

    @abstractmethod
    def create(self, width: int, height: int) -> str:
        """Create the virtual monitor and return its real output name.

        Returns the name because it is NOT predictable: asking for `monlet`
        produces an output called `Virtual-monlet` (measured, RESEARCH.md
        Block C). Callers must use the returned value, never guess it.

        A snapshot of the current display MUST be written before anything is
        changed. That ordering is the project's whole safety story — see
        .opencode/skills/display-safety/SKILL.md.
        """

    @abstractmethod
    def destroy(self) -> bool:
        """Tear the virtual monitor down. True once it is gone.

        Must be safe to call when nothing was ever created, and safe to call
        twice: it runs on the error path, where the state is unknown.
        """

    @abstractmethod
    def get_output_name(self) -> str | None:
        """The current virtual output's name, or None if there isn't one."""

    @abstractmethod
    def set_mode(self, width: int, height: int) -> bool:
        """Change the virtual monitor's resolution. True on success."""

    @abstractmethod
    def set_position(self, x: int, y: int) -> bool:
        """Move the virtual monitor within the desktop layout.

        Rarely needed: the default placement is already correct, and the
        desktop remembers a position the user set by hand. See the KDE
        backend for the measurements behind that.
        """


class UnsupportedBackend(DisplayBackend):
    """Shared base for the stubs. Raises a clear error and does nothing else.

    Every stub is three lines because of this class. A stub containing
    speculative logic is worse than no stub, since it looks like working
    code (docs/BRIEF.md §5.11 rule 3).
    """

    # Filled in by each subclass: what to tell the user.
    reason = "this environment is not supported"

    def is_available(self) -> bool:
        return False

    def _fail(self):
        raise UnsupportedEnvironment(self.reason)

    def create(self, width: int, height: int) -> str:
        self._fail()

    def destroy(self) -> bool:
        self._fail()

    def get_output_name(self) -> str | None:
        self._fail()

    def set_mode(self, width: int, height: int) -> bool:
        self._fail()

    def set_position(self, x: int, y: int) -> bool:
        self._fail()
