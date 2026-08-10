"""sizing — turns a client's raw screen report into a "sane" resolution.

Pure math, deliberately: no display, no network, no asyncio. It maps the
numbers the browser reports over the create-on-connect control channel
(docs/BRIEF.md §5.5) onto a resolution that display.base.DisplayBackend
.create() can be handed -- a width/height with a controllable aspect ratio,
a long edge that never exceeds what a tablet can show, and dimensions that
`kscreen-doctor addCustomMode` / `krfb-virtualmonitor --resolution` will
accept without complaint.

It owns the two judgment calls BRIEF leaves open, both recorded as a
decision in docs/DECISIONS.md:

1. ROUNDING -- "round to a sane mode rather than using odd client-reported
   numbers directly" (BRIEF §5.5) becomes "nearest multiple of 8". 8 is a
   small power of two -- common video/encoder alignment, easy to reason
   about, and never produces a 1-pixel-odd mode like 1917x1079.

2. WHAT devicePixelRatio MEANS -- a browser reports screen dimensions in CSS
   (layout) pixels; its PHYSICAL pixel count is screen-size * DPR. The
   aspect ratio is identical either way (DPR cancels), but the physical size
   is what decides how many pixels the screen can actually display. So this
   function converts to physical pixels, keeps the physical aspect ratio,
   and never produces a monitor whose long edge exceeds EITHER the device's
   own physical long edge OR the configured max_long_edge -- whichever is
   smaller. That way a small tablet gets a small monitor (no overshoot) and
   a 4K tablet gets capped at 1920 (BRIEF's "cap the long edge at 1920").

If the client failed to report (or reported something non-positive we cannot
trust), the configured fallback resolution is returned unchanged -- those
defaults are already sane, so no rounding mangles them.
"""

from __future__ import annotations

from . import config

# Nothing below 8 makes sense as a monitor mode (and rounding 1 up to the
# nearest multiple of 8 would otherwise produce 0). Peers with the /8 rule.
MIN_DIMENSION = 8


def _round_to_multiple_of_8(value: int) -> int:
    """Nearest multiple of 8, floored at 8 so a tiny value never rounds to 0.

    divmod gives us the quotient and remainder; adding half the step (4)
    before dividing rounds to nearest rather than truncating, then clamping
    to MIN_DIMENSION stops a 1 anyway from collapsing to 0.
    """
    return max(MIN_DIMENSION, ((value + 4) // 8) * 8)


def target_resolution(
    *,
    client_width: int | None,
    client_height: int | None,
    device_pixel_ratio: float,
    fallback_width: int | None = None,
    fallback_height: int | None = None,
    max_long_edge: int | None = None,
) -> tuple[int, int]:
    """Return the (width, height) a create() call should be handed.

    fallback_width/height and max_long_edge default to the configured values
    (docs/config.py); they are keyword overrideable so tests stay independent
    of config defaults and future callers can pass explicit values.

    client report is trusted only if both dimensions are positive integers.
    device_pixel_ratio must be positive (>=1 makes the physical screen at
    least as large as the CSS viewport); a value < 1 is treated as 1.0.
    """
    if fallback_width is None:
        fallback_width = config.load().fallback_width
    if fallback_height is None:
        fallback_height = config.load().fallback_height
    if max_long_edge is None:
        max_long_edge = config.load().max_long_edge

    # A missing or untrustworthy report gets the fallback unchanged.
    if client_width is None or client_height is None:
        return (fallback_width, fallback_height)
    if client_width <= 0 or client_height <= 0:
        return (fallback_width, fallback_height)

    # Physical pixels the screen can actually display. DPR cancels out of the
    # aspect ratio but decides the absolute size -- see module docstring.
    dpr = max(device_pixel_ratio, 1.0)
    phys_w = client_width * dpr
    phys_h = client_height * dpr

    # The longest edge we may use: the screen's own, or the cap -- whichever
    # is smaller. Preserves aspect ratio without overshooting small screens.
    device_long_edge = max(phys_w, phys_h)
    target_long_edge = min(device_long_edge, max_long_edge)

    # Scale the (physical) aspect ratio so the longer edge equals
    # target_long_edge, then snap both to the /8 grid.
    if phys_w >= phys_h:
        width = _round_to_multiple_of_8(int(round(target_long_edge)))
        height = _round_to_multiple_of_8(int(round(target_long_edge * phys_h / phys_w)))
    else:
        height = _round_to_multiple_of_8(int(round(target_long_edge)))
        width = _round_to_multiple_of_8(int(round(target_long_edge * phys_w / phys_h)))

    return (width, height)
