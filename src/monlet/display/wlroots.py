"""Stub: wlroots compositors (Sway, Hyprland, river). Not implemented.

Exists to hold the shape of the seam open and to give a clear error rather
than a stack trace. No speculative code here — see docs/BRIEF.md §5.10.
"""

from __future__ import annotations

from .base import UnsupportedBackend


class Backend(UnsupportedBackend):
    reason = (
        "monlet does not support wlroots compositors (Sway, Hyprland, river) "
        "yet. It currently works on KDE Plasma with a Wayland session only."
    )
