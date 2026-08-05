"""Stub: KDE on X11. This can never work, and that is not a temporary state.

The tool that creates the virtual monitor checks the session type itself and
exits immediately on X11 with "Virtual Monitors are only supported on
Wayland". That is a deliberate check inside the binary, not a bug and not a
degraded mode — so there is nothing to implement here, ever, via this
approach. See docs/DECISIONS.md D1.
"""

from __future__ import annotations

from .base import UnsupportedBackend


class Backend(UnsupportedBackend):
    reason = (
        "monlet cannot create a virtual monitor on an X11 session. "
        "The underlying KDE tool supports Wayland only, by design — this is "
        "not a missing feature in monlet. Log out and choose the Wayland "
        "session at the login screen, then try again."
    )
