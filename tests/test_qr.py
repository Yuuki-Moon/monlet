"""qr.py — renders a pairing URL as an ASCII QR code.

No real terminal, no real segno rendering assumptions beyond "it produced
something QR-shaped and did not crash" -- asserting the exact block
characters would be a fragile test tied to segno's internal rendering
choices, not to anything this project actually depends on.
"""

from __future__ import annotations

from monlet import qr


def test_render_returns_a_nonempty_multiline_string():
    output = qr.render("http://192.168.X.X:7842/vnc_lite.html?port=6080")

    assert isinstance(output, str)
    assert output.strip()
    # A QR code is always more than one line -- if this is a single line,
    # something is wrong with the terminal-rendering call, not the URL.
    assert "\n" in output.strip()


def test_render_contains_block_characters():
    output = qr.render("http://192.168.X.X:7842/")

    # segno's terminal() renderer draws with Unicode block-element glyphs.
    # Checking for at least one full block is a cheap way to confirm it
    # actually rendered a QR code rather than, say, silently returning the
    # URL back unchanged.
    assert "\u2588" in output  # FULL BLOCK


def test_render_different_urls_produce_different_output():
    a = qr.render("http://192.168.X.X:7842/")
    b = qr.render("http://192.168.X.X:9999/")

    assert a != b
