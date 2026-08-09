"""qr — renders the pairing URL as an ASCII QR code for the terminal.

Pulled forward from M7 into M6 (docs/DECISIONS.md D26), the same way the
firewall hint was pulled forward from M7 into M4.5 (D24): typing a LAN URL
by hand on a tablet's on-screen keyboard is annoying enough that this was
worth doing early, even though the rest of M7's terminal UX (PIN display,
config wizard, countdown) is not built yet.

This module does NOT know about PIN or device tokens (docs/BRIEF.md §5.6) --
it just renders whatever URL it's given. Right now that URL has no PIN in
it (the auth seam doesn't exist yet), so scanning the code only saves
typing; it grants no more access than knowing the URL already did.
"""

from __future__ import annotations

import io

import segno


def render(url: str) -> str:
    """Return an ASCII QR code for `url`, ready to print().

    compact=True halves the vertical size by packing two rows of QR modules
    into one line of text (each character cell becomes a half-block glyph).
    A terminal QR code is already wide; without this a modest URL produces
    a code taller than many terminal windows, forcing a scroll before the
    user can even see the whole thing.

    Returns a string instead of printing directly so callers (and tests)
    control exactly when and how it reaches the terminal -- consistent with
    every other user-facing string in this codebase (d7_warning(),
    firewall_hint()) being a plain function that returns text.
    """
    qr = segno.make(url)
    buf = io.StringIO()
    qr.terminal(out=buf, compact=True)
    return buf.getvalue()
