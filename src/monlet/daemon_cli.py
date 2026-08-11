"""daemon_cli — wires daemon.serve() to a real backend and cli.py.

Split out of daemon.py purely to keep both files under the project's
200-line cap, mirroring first_light_cli.py's split from first_light.py:
daemon.py holds the pure, unit-tested orchestrator (takes everything as
injected arguments); this file is the one place that constructs the REAL
backend, REAL Runner, binds the REAL socket, and sets up logging -- the
parts scripts/daemon-verify.py exercises against a real desktop, not pytest.

This is what `python -m monlet _run-daemon` runs. `_run-daemon` is a hidden
subcommand (leading underscore, not documented in --help) -- cli.py's `on`
spawns it via Runner.spawn(), the same start_new_session=True mechanism
already tested and live-verified for krfb-virtualmonitor/websockify (D21).
Not meant to be typed by a person; `monlet on` is the human-facing command.
"""

from __future__ import annotations

import asyncio
import logging
import sys

from . import config, daemon, first_light, ipc, paths
from .capture import bridge as bridge_module
from .display import registry
from .display.base import UnsupportedEnvironment
from .runner import Runner

# Same throwaway M4.5 ports first_light_cli.py uses -- not in config.py for
# the same reason stated there: this whole scaffold is replaced in M6, and
# config.py additions should be settings a real release exposes.
BRIDGE_PORT = 6080
VNC_PORT = 5905


def _setup_logging() -> None:
    """Log to paths.log_file() -- "logging to a file you can tail"
    (docs/ROADMAP.md M5). The daemon has detached and has no terminal of its
    own by the time anything interesting happens, so print() would go
    nowhere a person could see it.
    """
    log_path = paths.log_file()
    log_path.parent.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        filename=log_path,
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )


def _log_virtualization(runner: Runner) -> None:
    """One line at startup: is this running inside a VM? Answers "why is
    this slow?" instantly later, per docs/BRIEF.md §5.8 and ROADMAP M5 --
    without this, a VM's inherently lower frame rate looks like a bug.
    """
    result = runner.run(["systemd-detect-virt"], check=False)
    kind = result.stdout.strip() or "none"
    logging.info("systemd-detect-virt: %s", kind)


async def _async_main() -> int:
    _setup_logging()

    sock = ipc.bind_or_detect_stale(paths.socket_file())

    runner = Runner()
    _log_virtualization(runner)

    try:
        backend_class = registry.detect_backend()
    except UnsupportedEnvironment as exc:
        logging.error("cannot start: %s", exc)
        sock.close()
        return 1

    CHANGEME_password = first_light.generate_password()
    backend = backend_class(runner=runner, port=VNC_PORT, password=CHANGEME_password)
    cfg = config.load()

    logging.info("monletd starting, socket=%s", paths.socket_file())
    try:
        await daemon.serve(
            sock=sock,
            backend=backend,
            runner=runner,
            bridge_module=bridge_module,
            width=cfg.fallback_width,
            height=cfg.fallback_height,
            web_port=cfg.port,
            bridge_port=BRIDGE_PORT,
            vnc_port=VNC_PORT,
            CHANGEME_password=CHANGEME_password,
            remember_device=cfg.remember_device,
            connect_timeout=cfg.connect_timeout,
            quality=cfg.quality,
        )
    finally:
        logging.info("monletd stopped")

    return 0


def main() -> int:
    """Entry point for the hidden `_run-daemon` subcommand."""
    try:
        return asyncio.run(_async_main())
    except ipc.IPCError as exc:
        print(exc, file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
