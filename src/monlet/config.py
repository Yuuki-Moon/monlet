"""config — the one place settings are read.

One of the project's four seams (docs/BRIEF.md §5.11): adding a setting should
be a one-line change here, not a hunt through the codebase.

Defaults live in this file. load() reads ~/.config/monlet/config.toml (XDG),
falling back to every default on any problem — it must never crash because
it runs on the recovery path. save() lands with the config wizard in M7.
"""

from __future__ import annotations

import sys
import tomllib
from dataclasses import dataclass
from typing import get_type_hints

from . import paths


@dataclass
class Config:
    """Every user-adjustable setting, with its default.

    Deliberately flat rather than nested. A flat structure is easier to read,
    easier to write to TOML, and there are not enough settings to justify
    grouping them.
    """

    # --- Network -----------------------------------------------------------
    # Stable across restarts, never randomised: the remembered-device feature
    # depends on "just open the same page" working. See docs/BRIEF.md §5.9.
    port: int = 7842

    # --- Display -----------------------------------------------------------
    # Used only if the client fails to report its own screen size.
    fallback_width: int = 1920
    fallback_height: int = 1080
    # Cap the long edge so we never encode more pixels than a tablet can show.
    max_long_edge: int = 1920
    # KDE remembers a manually-set position (verified, RESEARCH.md), so we only
    # set one on first creation. Turn this off to let KDE own positioning.
    manage_position: bool = True

    # --- Timeouts (seconds) ------------------------------------------------
    # No client ever connects: give up and exit. Nothing was created.
    connect_timeout: int = 300
    # A connected client vanished and did not come back: tear down.
    # Longer, because tablets sleep and Wi-Fi blips constantly.
    reconnect_timeout: int = 900

    # --- Client ------------------------------------------------------------
    # Remember the last paired device so it reconnects with no QR and no PIN.
    # Required behaviour (§5.6); the toggle exists for a shared or lent tablet.
    remember_device: bool = True
    # Keep the tablet's screen awake. Matters most on an old device being
    # upcycled into a permanent second screen (docs/DECISIONS.md D17).
    wake_lock: bool = True

    # --- Stream ------------------------------------------------------------
    # One fixed quality for now, but behind a config value rather than
    # hardcoded inline, per §1 "structure for, but do not implement".
    quality: int = 6  # 0 (fastest) to 9 (best)


def load() -> Config:
    """Read the config file, falling back to defaults for anything missing.

    A missing file produces defaults silently (no warning) — most users will
    never write a config file and should not see noise. A corrupt or
    unparseable file prints a single warning to stderr and returns defaults.
    Per-key validation: an unknown key or wrong type prints a warning for
    that key alone — the rest of the file is still applied.
    """
    cfg_path = paths.config_file()
    if not cfg_path.exists():
        return Config()

    try:
        with open(cfg_path, "rb") as f:
            raw = tomllib.load(f)
    except (tomllib.TOMLDecodeError, UnicodeDecodeError):
        print(f"monlet: {cfg_path} is unreadable, using defaults", file=sys.stderr)
        return Config()

    cfg = Config()
    valid_fields = get_type_hints(Config)

    for key, value in raw.items():
        if key not in valid_fields:
            print(
                f"monlet: unknown config key '{key}' in {cfg_path}, ignoring",
                file=sys.stderr,
            )
            continue

        expected_type = valid_fields[key]
        if not isinstance(value, expected_type):
            print(
                f"monlet: config key '{key}' expected {expected_type.__name__}, "
                f"got {type(value).__name__}, using default",
                file=sys.stderr,
            )
            continue

        setattr(cfg, key, value)

    return cfg


def save(config: Config) -> None:
    """Write the config file, creating the directory if needed.

    TODO(M7): needed by the config wizard.
    """
    raise NotImplementedError("config.save() lands with the wizard in M7")
