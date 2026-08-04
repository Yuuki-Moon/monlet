"""config — the one place settings are read.

One of the project's four seams (docs/BRIEF.md §5.11): adding a setting should
be a one-line change here, not a hunt through the codebase.

Defaults live in this file. Reading and writing the TOML file comes later.

TODO(M5/M7): implement load() and save(). Nothing reads these yet.
"""

from __future__ import annotations

from dataclasses import dataclass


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

    TODO(M5): read paths.config_file(). A missing or corrupt file must produce
    defaults plus a warning, never a crash — this runs on the recovery path.
    """
    return Config()


def save(config: Config) -> None:
    """Write the config file, creating the directory if needed.

    TODO(M7): needed by the config wizard.
    """
    raise NotImplementedError("config.save() lands with the wizard in M7")
