"""fake_runner — the test stand-in for Runner. Never touches the system.

THIS IS THE MOST IMPORTANT TESTING TOOL IN THE PROJECT. Tests substitute it
for the real Runner, so a test can assert on the command that *would* have run
without anything actually running. That is what makes it impossible for the
test suite to change the developer's display.

Split out of runner.py only to keep both files under the 200-line cap. Import
it from `monlet.runner`, which re-exports it — nothing should need to know
this file exists.

Keep it boring, and keep its methods identical in shape to the real Runner.
If the two drift apart, tests pass against a fake that no longer resembles
production, which is worse than having no fake at all.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .result import Result
from .spawn import FakeSpawned

# Fake PIDs start well above the real world's typical range and count up, so
# a PID appearing in a test failure is obviously fabricated and never
# mistaken for a real process someone might try to kill.
FIRST_FAKE_PID = 900000


@dataclass
class FakeRunner:
    """Records what would have run; returns canned results."""

    # Queued results for run(), returned in order. If empty, a default
    # success is used — most calls in a test don't care about the output.
    results: list[Result] = field(default_factory=list)
    # Every command passed to run(), in order.
    calls: list[list[str]] = field(default_factory=list)
    # The `env` passed to each run() call, in the same order as `calls`, so
    # tests can check index-by-index. A separate list (not folded into
    # `calls`) so every existing `fake.calls == [...]` assertion in the test
    # suite keeps working unchanged.
    envs: list[dict[str, str] | None] = field(default_factory=list)
    # Programs which() should report as installed.
    installed: set[str] = field(default_factory=set)

    # Every command passed to spawn(), kept apart from `calls` for the same
    # reason `envs` is: so existing assertions keep working unchanged.
    spawns: list[list[str]] = field(default_factory=list)
    spawn_envs: list[dict[str, str] | None] = field(default_factory=list)

    # EVERY command, run and spawned alike, in the ONE order they happened.
    # Each entry is ("run", command) or ("spawn", command).
    #
    # This exists because `calls` and `spawns` are separate lists, so
    # comparing them cannot reveal which came first — and the single most
    # important rule in the project is that the snapshot is written BEFORE
    # anything is spawned. A test using only those two lists passed happily
    # with the snapshot moved to AFTER the spawn, which is precisely the
    # dangerous bug it was written to catch. Assert ordering on this.
    timeline: list[tuple[str, list[str]]] = field(default_factory=list)
    # When True, spawned processes report themselves as already dead.
    # This is how a test reproduces the failure mode where a long-running
    # program starts and then immediately exits — the display backend has to
    # notice that and report it clearly rather than waiting forever.
    spawn_fails: bool = False

    # Counter behind the fake PIDs. Two identical spawns must get different
    # PIDs, or recovery could kill one and believe it handled both.
    _next_pid: int = FIRST_FAKE_PID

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
        self.timeline.append(("run", list(command)))

        if self.results:
            result = self.results.pop(0)
        else:
            result = Result(command=list(command), returncode=0, stdout="", stderr="")

        if check and not result.ok:
            raise RuntimeError(
                f"command failed ({result.returncode}): {' '.join(command)}"
            )
        return result

    def spawn(
        self, command: list[str], *, env: dict[str, str] | None = None
    ) -> FakeSpawned:
        if not command:
            raise ValueError("command must not be empty")

        self.spawns.append(list(command))
        self.spawn_envs.append(env)
        self.timeline.append(("spawn", list(command)))

        pid = self._next_pid
        self._next_pid += 1

        return FakeSpawned(
            command=list(command),
            pid=pid,
            running=not self.spawn_fails,
        )

    def which(self, program: str) -> str | None:
        return f"/usr/bin/{program}" if program in self.installed else None
