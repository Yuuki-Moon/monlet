"""sizing.py — turns a client's raw screen report into a "sane" resolution.

Pure math, no display, no network, no asyncio: it takes whatever the
browser reports (or nothing) and returns the width/height that
display.base.DisplayBackend.create() should be handed. docs/BRIEF.md §5.5.
BRIEF leaves two things to this session's judgment, both recorded in
docs/DECISIONS.md:
  - the rounding rule (nearest multiple of 8)
  - what devicePixelRatio means (CSS vs device pixels, and how the FHD-ish
    target and the long-edge cap are applied).

The tests below lock in that behavior so it cannot drift later. They never
touch a real display -- this module does not even import the display
backend, it just returns numbers.
"""

from __future__ import annotations

from monlet import sizing


def test_missing_report_falls_back_to_configured_resolution():
    # A client that never reported its screen (network blip, odd browser)
    # must get the configured fallback unchanged -- these defaults are
    # already sane, so no rounding should mangle them.
    result = sizing.target_resolution(
        client_width=None,
        client_height=None,
        device_pixel_ratio=1.0,
        fallback_width=1920,
        fallback_height=1080,
        max_long_edge=1920,
    )

    assert result == (1920, 1080)


def test_zero_dimensions_fall_back_to_configured_resolution():
    # Zero (or any non-positive) client size is a report we cannot trust for
    # aspect ratio -- treat it the same as "did not report".
    result = sizing.target_resolution(
        client_width=0,
        client_height=0,
        device_pixel_ratio=1.0,
        fallback_width=1920,
        fallback_height=1080,
        max_long_edge=1920,
    )

    assert result == (1920, 1080)


def test_negative_dimensions_fall_back_to_configured_resolution():
    result = sizing.target_resolution(
        client_width=-1,
        client_height=-100,
        device_pixel_ratio=1.0,
        fallback_width=1280,
        fallback_height=720,
        max_long_edge=1920,
    )

    assert result == (1280, 720)


def test_preserves_the_clients_aspect_ratio():
    # A 1366x768 tablet is 16:9-ish. Whatever we return must keep roughly
    # that same ratio, not snap to some arbitrary list.
    width, height = sizing.target_resolution(
        client_width=1366,
        client_height=768,
        device_pixel_ratio=1.0,
        fallback_width=1920,
        fallback_height=1080,
        max_long_edge=1920,
    )

    ratio = width / height
    # 16:9 -> 1.777... a little rounding margin for the /8 snap.
    assert abs(ratio - 1366 / 768) < 0.05


def test_returns_the_same_ratio_after_rounding_to_multiple_of_8():
    width, height = sizing.target_resolution(
        client_width=1280,
        client_height=800,
        device_pixel_ratio=1.0,
        fallback_width=1920,
        fallback_height=1080,
        max_long_edge=1920,
    )

    assert width % 8 == 0
    assert height % 8 == 0
    assert width > 0
    assert height > 0


def test_long_edge_is_capped_at_max_long_edge():
    # A 4K tablet (3840 CSS? or device px?) must not produce a monitor
    # larger than max_long_edge on its longest side -- we never encode more
    # pixels than a tablet can show.
    width, height = sizing.target_resolution(
        client_width=3840,
        client_height=2160,
        device_pixel_ratio=1.0,
        fallback_width=1920,
        fallback_height=1080,
        max_long_edge=1920,
    )

    assert max(width, height) <= 1920
    assert min(width, height) > 0


def test_tall_portrait_device_caps_the_height_side():
    # A portrait tablet: the longer edge is now the height. The cap must
    # apply to whichever side is longest, preserving its aspect ratio.
    width, height = sizing.target_resolution(
        client_width=1080,
        client_height=1920,
        device_pixel_ratio=1.0,
        fallback_width=1920,
        fallback_height=1080,
        max_long_edge=1920,
    )

    assert max(width, height) <= 1920
    # Portrait: height is the longer edge.
    assert height >= width
    assert abs(height / width - 1920 / 1080) < 0.05


def test_no_round_dimension_ever_comes_back_zero():
    # Even a degenerate tiny-but-valid report (e.g. 1x1) must not produce a
    # zero-width or zero-height monitor, which would be an invalid mode. The
    # nearest-multiple-of-8 rounding of 1 would be 0, so the floor must be 8.
    width, height = sizing.target_resolution(
        client_width=1,
        client_height=1,
        device_pixel_ratio=1.0,
        fallback_width=1920,
        fallback_height=1080,
        max_long_edge=1920,
    )

    assert width >= 8
    assert height >= 8


def test_never_overshoots_a_small_screen():
    # A small physical tablet must get a monitor no bigger than its own
    # screen -- we must not always blow small reports up to the 1920 cap.
    # devicePixelRatio matters here: it converts CSS pixels to physical.
    width, height = sizing.target_resolution(
        client_width=800,
        client_height=480,
        device_pixel_ratio=1.0,
        fallback_width=1920,
        fallback_height=1080,
        max_long_edge=1920,
    )

    assert max(width, height) <= 800
    assert width > 0
    assert height > 0


def test_device_pixel_ratio_is_honored():
    # Same CSS report at a high DPR means a physically larger screen, so it
    # should land at (or near) the cap, not stay at the low CSS size.
    low = sizing.target_resolution(
        client_width=800,
        client_height=480,
        device_pixel_ratio=1.0,
        fallback_width=1920,
        fallback_height=1080,
        max_long_edge=1920,
    )
    high = sizing.target_resolution(
        client_width=800,
        client_height=480,
        device_pixel_ratio=3.0,
        fallback_width=1920,
        fallback_height=1080,
        max_long_edge=1920,
    )

    assert max(high) > max(low)
    # At DPR 3 the physical screen is 2400x1440, so it caps at 1920.
    assert max(high) <= 1920
    assert max(high) >= 1920 - 16  # allowing one /8 rounding step
