"""first_light_cli — wires first_light.run() to a real backend and cli.py.

Split out of first_light.py purely to keep both files under the project's
200-line cap. first_light.py holds the pure, unit-tested helpers and the
run() orchestrator (which takes everything as injected arguments); this
file is the one place that constructs the REAL backend, REAL Runner, and
sets up the SIGINT handler -- the parts that can only be verified by hand
against a real desktop (scripts/first-light-verify.py), not from pytest.
"""

from __future__ import annotations

import asyncio
import signal
import sys

from . import config, first_light
from .capture import bridge as bridge_module
from .display import registry
from .display.base import UnsupportedEnvironment
from .runner import Runner

# Throwaway ports for M4.5 only -- not in config.py because this whole
# module is replaced by M5/M6, and config.py's own comment says additions
# there should be settings a real release exposes, not scaffolding. Chosen
# to match the values already used by hand in M1 testing and
# scripts/m4-verify.py, so a person cross-referencing RESEARCH.md sees the
# same numbers.
BRIDGE_PORT = 6080
VNC_PORT = 5905


def _client_size_to_resolution() -> tuple[int, int]:
    """The starting resolution, until a real client reports its own (M6).

    Uses config.py's existing fallback_width/height rather than inventing a
    new pair of numbers -- those fields exist for exactly this "the client
    hasn't told us yet" case, docs/BRIEF.md §5.5.
    """
    cfg = config.load()
    return cfg.fallback_width, cfg.fallback_height


async def _async_main() -> None:
    """Wires the real pieces together: real backend, real Runner, SIGINT."""
    try:
        backend_class = registry.detect_backend()
    except UnsupportedEnvironment as exc:
        raise first_light.FirstLightError(str(exc)) from exc

    runner = Runner()
    CHANGEME_password = first_light.generate_password()
    backend = backend_class(runner=runner, port=VNC_PORT, password=CHANGEME_password)
    width, height = _client_size_to_resolution()

    # The verified way to make Ctrl+C tear down cleanly under asyncio: a
    # bare try/except KeyboardInterrupt around asyncio.run() does NOT work
    # reliably (confirmed by hand -- SIGINT during asyncio.sleep() left the
    # process running). A signal handler that sets an asyncio.Event, waited
    # on with `await`, does.
    stop_event = asyncio.Event()
    loop = asyncio.get_running_loop()
    loop.add_signal_handler(signal.SIGINT, stop_event.set)

    await first_light.run(
        backend=backend,
        runner=runner,
        bridge_module=bridge_module,
        width=width,
        height=height,
        web_port=config.load().port,
        bridge_port=BRIDGE_PORT,
        vnc_port=VNC_PORT,
        CHANGEME_password=CHANGEME_password,
        stop_event=stop_event,
        remember_device=config.load().remember_device,
    )


def cmd_first_light() -> int:
    """The `monlet first-light` command. Returns the process exit code.

    Synchronous on purpose -- this is what cli.py calls, and cli.py stays
    plain argparse-and-dispatch with no asyncio of its own (BRIEF §5.2: the
    CLI is a thin client). asyncio.run() is the one place the event loop is
    created and torn down.
    """
    try:
        asyncio.run(_async_main())
        return 0
    except first_light.FirstLightError as exc:
        print(exc, file=sys.stderr)
        return 1
