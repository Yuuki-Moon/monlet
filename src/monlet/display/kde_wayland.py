"""kde_wayland — the one real display backend. KDE Plasma on Wayland.

THE RULE THAT MATTERS MOST: create() writes a snapshot to disk BEFORE it
starts anything. A snapshot taken afterwards records the broken state and is
worse than none, because it looks like a safety net and is not one. See
.opencode/skills/display-safety/SKILL.md.

Read alongside kde_outputs.py (looks at things) and kde_errors.py (holds the
messages). Everything follows measurements in RESEARCH.md, not guesses.
"""

from __future__ import annotations

from .. import APP_NAME, state
from ..runner import Runner
from . import kde_errors, kde_outputs
from .base import DisplayBackend, DisplayError

# The program that creates a virtual monitor, and the one that configures it.
VIRTUAL_MONITOR_CMD = "krfb-virtualmonitor"
DISPLAY_CTL_CMD = "kscreen-doctor"

# What we ask our monitor to be called. KDE turns this into "Virtual-monlet".
MONITOR_NAME = APP_NAME

# Not a performance setting: the real frame rate is limited by the network
# and the encoder, not by this.
REFRESH_HZ = 60


class Backend(DisplayBackend):
    """Creates and destroys a virtual monitor on KDE Plasma under Wayland."""

    def __init__(
        self, runner: Runner, *, port: int, password: str, timeout: float = 10.0
    ) -> None:
        """port and password are CONSTRUCTOR arguments, not create() ones.

        They configure the VNC server inside the virtual-monitor process, so
        they belong to the session, not to one create() call. It also keeps
        VNC details out of the stubs, which have no use for them.
        """
        self._runner = runner
        self._port = port
        self._password = password
        self._timeout = timeout

        # Set once the monitor exists. None means nothing of ours is running.
        self._output_name: str | None = None
        self._process = None

    @property
    def pid(self) -> int | None:
        """The virtual-monitor process's PID, or None if it isn't running."""
        return self._process.pid if self._process else None

    def is_available(self) -> bool:
        """True if this backend can work here. Never raises, never mutates."""
        if not kde_outputs.is_wayland_session():
            return False

        return all(
            self._runner.which(program) is not None
            for program in (VIRTUAL_MONITOR_CMD, DISPLAY_CTL_CMD)
        )

    def create(self, width: int, height: int) -> str:
        """Create the virtual monitor and return the name KDE gave it.

        The name is NOT predictable — asking for "monlet" produces
        "Virtual-monlet". Always use what this returns.
        """
        if self._output_name is not None:
            raise DisplayError(kde_errors.already_running(self._output_name))

        # STEP 1, BEFORE ANYTHING ELSE: the safety net.
        self._write_snapshot()

        # STEP 2: start the process that creates the monitor.
        self._process = self._runner.spawn(
            [
                VIRTUAL_MONITOR_CMD,
                "--name", MONITOR_NAME,
                "--resolution", f"{width}x{height}",
                "--port", str(self._port),
                "--password", self._password,
            ]
        )  # fmt: skip

        # STEP 3: confirm it worked. This program prints nothing at all, so
        # silence is not success — we have to go and look.
        self._confirm_started()

        # STEP 4: snapshot again, now that we know the PID, so --recover can
        # kill this process later from any shell.
        self._write_snapshot(pid=self._process.pid)

        return self._output_name

    def destroy(self) -> bool:
        """Stop the virtual monitor. True once it is really gone.

        Safe when nothing was created, and safe to call twice: this runs on
        the error path, where the state is unknown.
        """
        if self._process is None and self._output_name is None:
            return True

        if self._process is not None:
            self._process.terminate()  # SIGTERM, escalating — see spawn.py
            self._process = None

        gone = True
        if self._output_name is not None:
            # KWin removes the output itself once the owning process dies,
            # usually within a second. Confirm rather than assume.
            gone = kde_outputs.wait_until_gone(
                self._runner, self._output_name, timeout=self._timeout
            )
            self._output_name = None

        return gone

    def get_output_name(self) -> str | None:
        return self._output_name

    def set_mode(self, width: int, height: int) -> bool:
        """Change the resolution. True on success.

        TWO COMMANDS, TWO SYNTAXES, BOTH REQUIRED. addCustomMode (dots and
        milli-Hz) only REGISTERS a mode; the .mode. call (WxH@Hz) is what
        switches to it. Confirmed by direct test — easy to get wrong.
        """
        name = self._require_output()

        # Re-registering an existing mode is harmless.
        registered = self._display_ctl(
            f"output.{name}.addCustomMode.{width}.{height}.{REFRESH_HZ * 1000}.full"
        )
        if not registered:
            return False

        return self._display_ctl(f"output.{name}.mode.{width}x{height}@{REFRESH_HZ}")

    def set_position(self, x: int, y: int) -> bool:
        """Move the monitor in the desktop layout. True on success.

        create() deliberately never calls this. KDE already places a new
        monitor immediately right of the primary, and remembers a position
        set by hand across teardown and recreation. Doing nothing is how
        BRIEF §5.5's "don't fight me if I moved it" is honoured.
        """
        name = self._require_output()

        # Measured: negative positions are rejected outright. Caught here so
        # the message explains the real fix.
        if x < 0 or y < 0:
            raise ValueError(kde_errors.negative_position(x, y))

        return self._display_ctl(f"output.{name}.position.{x},{y}")

    # --- internals -------------------------------------------------------

    def _write_snapshot(self, pid: int | None = None) -> None:
        """Record display state to disk. Raises if it cannot.

        Deliberately fatal: with no snapshot there is no way back.
        """
        try:
            snapshot = state.capture(self._runner, pids=[pid] if pid else [])
            state.write(snapshot)
        except state.SnapshotUnavailable as exc:
            raise DisplayError(kde_errors.snapshot_failed(str(exc))) from exc

    def _confirm_started(self) -> None:
        """Check the monitor really appeared; clean up and raise if not."""
        # Case 1: it died at once. Nothing reaches the terminal, so the
        # message must point at the journal or this looks like silence.
        if not self._process.is_running():
            self._process = None
            raise DisplayError(kde_errors.exited_immediately())

        # Case 2: alive, but no output registered. Normally about a second.
        found = kde_outputs.find_virtual_output(
            self._runner, MONITOR_NAME, timeout=self._timeout
        )
        if found is None:
            self.destroy()  # Don't leave it holding the port for nothing.
            raise DisplayError(kde_errors.output_never_appeared(self._timeout))

        self._output_name = found

    def _require_output(self) -> str:
        if self._output_name is None:
            raise DisplayError(kde_errors.nothing_created())
        return self._output_name

    def _display_ctl(self, argument: str) -> bool:
        """Run one configuration command. True if it succeeded."""
        return self._runner.run([DISPLAY_CTL_CMD, argument]).ok
