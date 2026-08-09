"""paths — the one place file locations are defined.

Everything follows the XDG Base Directory spec, which is the standard set of
locations Linux desktop apps use for config, state and runtime files. Using it
means files land where users and backup tools already expect them.

TODO(M3): used by the snapshot/restore code. Nothing reads these yet.
"""

from __future__ import annotations

import os
from pathlib import Path

from . import APP_NAME


def config_dir() -> Path:
    """Where settings live: ~/.config/monlet/"""
    base = os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config"
    return Path(base) / APP_NAME


def config_file() -> Path:
    """The settings file itself: ~/.config/monlet/config.toml"""
    return config_dir() / "config.toml"


def state_dir() -> Path:
    """Durable state that should survive a reboot: ~/.local/state/monlet/"""
    base = os.environ.get("XDG_STATE_HOME") or Path.home() / ".local" / "state"
    return Path(base) / APP_NAME


def log_file() -> Path:
    """The log you can tail: ~/.local/state/monlet/monlet.log"""
    return state_dir() / f"{APP_NAME}.log"


def runtime_dir() -> Path:
    """Live state for the current login session: /run/user/<uid>/monlet/

    This is cleared on reboot, which is what we want for a socket and a
    snapshot of a display that no longer exists. Falls back to the state
    directory if XDG_RUNTIME_DIR is unset (it is absent in some SSH sessions,
    and --recover must keep working there).
    """
    base = os.environ.get("XDG_RUNTIME_DIR")
    return Path(base) / APP_NAME if base else state_dir()


def socket_file() -> Path:
    """The Unix socket the CLI and tray use to talk to the daemon."""
    return runtime_dir() / f"{APP_NAME}.sock"


def snapshot_file() -> Path:
    """The live display snapshot, written BEFORE any display change.

    A durable copy also goes in state_dir() so --recover works after a reboot.

    The device auth token is deliberately NOT stored here — this file must stay
    readable and rewritable during a broken-display emergency, and mixing auth
    state into it is asking for trouble. See docs/BRIEF.md §5.6.
    """
    return runtime_dir() / "state.json"


def durable_snapshot_file() -> Path:
    """The backup copy of the snapshot: ~/.local/state/monlet/state.json"""
    return state_dir() / "state.json"


def device_token_file() -> Path:
    """The remembered device's auth token: ~/.local/state/monlet/device_token.json

    Lives in state_dir() (survives a reboot), deliberately separate from
    snapshot_file() -- that file must stay readable and rewritable during a
    broken-display emergency, and mixing auth state into it is asking for
    trouble. See docs/BRIEF.md §5.6 and snapshot_file()'s own docstring.
    """
    return state_dir() / "device_token.json"
