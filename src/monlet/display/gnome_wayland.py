"""Stub: GNOME on Wayland. Not implemented, and no code is written for it.

The file exists to hold the shape of the seam open and to give a clear error
instead of a stack trace. Writing speculative GNOME code here is explicitly
forbidden (docs/BRIEF.md §5.10) — it would be untested, unverifiable on this
machine, and would look like working code.
"""

from __future__ import annotations

from .base import UnsupportedBackend


class Backend(UnsupportedBackend):
    reason = (
        "monlet does not support GNOME yet. It currently works on KDE Plasma "
        "with a Wayland session only."
    )
