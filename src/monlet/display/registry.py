"""registry — look at the environment and pick a display backend.

This is the whole of the seam's machinery: two environment variables, a
lookup, and a clear error if nothing matches. Not a plugin system.

The two variables are standard on Linux desktops:
  XDG_CURRENT_DESKTOP — which desktop is running, e.g. "KDE". Specified as a
                        colon-separated list in preference order, so "KDE" and
                        "KDE:GNOME" are both legitimate.
  XDG_SESSION_TYPE    — "wayland" or "x11".

IMPORTANT: --recover MUST NOT go through this module. A bare SSH session has
neither variable set, so detection would fail exactly when recovery matters
most. That is not hypothetical — the same class of bug was found live when
kscreen-doctor could not reach the compositor over SSH (docs/DECISIONS.md
D18). The emergency path stays deliberately dumb and direct. See D20.
"""

from __future__ import annotations

import os

from .base import DisplayBackend, UnsupportedEnvironment

# What we tell the user we support, in the error message.
SUPPORTED = "KDE Plasma with a Wayland session"


def _read_desktops() -> list[str]:
    """The desktop names from XDG_CURRENT_DESKTOP, lowercased.

    Returns a list because the variable is specified as colon-separated, and
    some setups genuinely set more than one.
    """
    raw = os.environ.get("XDG_CURRENT_DESKTOP", "")
    return [part.strip().lower() for part in raw.split(":") if part.strip()]


def _read_session_type() -> str:
    return os.environ.get("XDG_SESSION_TYPE", "").strip().lower()


def detect_backend() -> type[DisplayBackend]:
    """Return the backend CLASS for this environment.

    Returns the class rather than an instance because constructing a real
    backend needs arguments this module has no business knowing about (the
    port and password for the streaming process). The caller builds it.

    Raises UnsupportedEnvironment, naming what was found and what is
    supported, rather than returning None — a caller that forgets to check
    None would fail much later and much more confusingly.
    """
    desktops = _read_desktops()
    session = _read_session_type()

    if "kde" in desktops and session == "wayland":
        # Imported here, not at the top of the file, so that merely asking
        # "what is supported?" never pulls in KDE-specific code. It also
        # keeps this module honest about the leak test: no KDE strings in
        # the generic parts of the seam.
        from . import kde_wayland

        return kde_wayland.Backend

    raise UnsupportedEnvironment(_explain(desktops, session))


def _explain(desktops: list[str], session: str) -> str:
    """Build the error message. Names what was detected AND what works.

    Required by docs/BRIEF.md §5.10: "a clear message naming what was
    detected and what is supported — never a stack trace." "Unsupported
    environment" alone tells the user nothing about what to do next.
    """
    # Report the raw value, not the parsed one, so the user recognises what
    # they would see in their own shell.
    found_desktop = os.environ.get("XDG_CURRENT_DESKTOP") or "(not set)"
    found_session = os.environ.get("XDG_SESSION_TYPE") or "(not set)"

    message = (
        f"monlet cannot run here.\n"
        f"  Detected desktop: {found_desktop}\n"
        f"  Detected session: {found_session}\n"
        f"  Supported:        {SUPPORTED}"
    )

    # A bare SSH session has neither set, which looks alarming but usually
    # just means "you are not on the desktop machine's own session".
    if not desktops and not session:
        message += (
            "\n\nBoth variables are not set, which usually means this is an "
            "SSH session rather than a graphical login. Run monlet from the "
            "desktop session itself.\n"
            "(monlet --recover deliberately does not need these, and still "
            "works here.)"
        )
    elif "kde" in desktops and session == "x11":
        message += (
            "\n\nYou are on KDE, but with an X11 session. Virtual monitors "
            "are only supported on Wayland — this is a limitation of the "
            "underlying KDE tool, not of monlet. Log out and pick the "
            "Wayland session at the login screen."
        )

    return message
