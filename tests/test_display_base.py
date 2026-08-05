"""Tests for display/base.py — the shape of the display seam.

These tests are about the INTERFACE, not about creating anything. They pin
the seam's size so it cannot quietly grow: BRIEF §5.11 warns that a widening
interface is the sign of a wrong abstraction, and a test is the only thing
that makes "keep it small" enforceable rather than aspirational.

Nothing here touches a real display.
"""

from __future__ import annotations

import inspect

import pytest

from monlet.display import gnome_wayland, kde_x11, wlroots
from monlet.display.base import DisplayBackend, UnsupportedEnvironment

# The six methods a backend must provide.
#
# BRIEF §5.10 specified EIGHT, including snapshot() and restore(). Those two
# are deliberately absent: state.py already captures and restores snapshots,
# it is used by --recover, and the user verified it live twice by breaking
# their own display over SSH. Duplicating it behind the seam would mean two
# code paths for one job, and every backend's version would be identical —
# which BRIEF §5.10 itself names as the signal an abstraction is wrong.
# Recorded as D19; BRIEF §5.10 corrected in place per D14.
REQUIRED_METHODS = [
    "is_available",
    "create",
    "destroy",
    "get_output_name",
    "set_mode",
    "set_position",
]


class TestInterfaceShape:
    def test_defines_exactly_the_required_methods(self):
        defined = {
            name
            for name, _ in inspect.getmembers(DisplayBackend, inspect.isfunction)
            if not name.startswith("_")
        }

        assert defined == set(REQUIRED_METHODS)

    def test_the_interface_does_not_grow_past_six_methods(self):
        # The number is the point. If a backend seems to need a seventh, that
        # is a signal the abstraction is wrong — say so rather than widening
        # it (BRIEF §5.10). Changing this means changing this test.
        assert len(REQUIRED_METHODS) == 6

    def test_snapshot_and_restore_are_not_part_of_the_seam(self):
        # They live in state.py, on the --recover path. See D19.
        assert not hasattr(DisplayBackend, "snapshot")
        assert not hasattr(DisplayBackend, "restore")

    def test_create_takes_width_and_height(self):
        # Port and password are constructor arguments, not create() ones:
        # they are per-session settings, not per-creation. Keeping them out
        # means the GNOME and wlroots stubs never see VNC details they have
        # no use for.
        params = list(inspect.signature(DisplayBackend.create).parameters)

        assert params == ["self", "width", "height"]


class TestStubs:
    """Stubs raise a clear error and contain nothing else (BRIEF §5.11 #3)."""

    @pytest.mark.parametrize(
        "module", [kde_x11, gnome_wayland, wlroots], ids=lambda m: m.__name__
    )
    def test_stub_backend_is_never_available(self, module):
        backend = module.Backend()

        assert backend.is_available() is False

    @pytest.mark.parametrize(
        "module", [kde_x11, gnome_wayland, wlroots], ids=lambda m: m.__name__
    )
    def test_creating_from_a_stub_raises_a_clear_error(self, module):
        backend = module.Backend()

        with pytest.raises(UnsupportedEnvironment):
            backend.create(1920, 1080)

    def test_the_x11_stub_explains_that_x11_is_impossible_not_merely_missing(self):
        # D1: this is not "not written yet". krfb-virtualmonitor refuses to
        # start on X11 by design, so no amount of work makes this stub real.
        # A user reading the message should understand that.
        with pytest.raises(UnsupportedEnvironment) as excinfo:
            kde_x11.Backend().create(1920, 1080)

        assert "wayland" in str(excinfo.value).lower()

    def test_stubs_stay_tiny(self):
        # "A stub containing speculative logic is worse than no stub, because
        # it looks like working code" — BRIEF §5.11 rule 3.
        for module in (kde_x11, gnome_wayland, wlroots):
            source_lines = len(inspect.getsource(module).splitlines())
            assert source_lines < 40, f"{module.__name__} is growing logic"
