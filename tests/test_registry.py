"""Tests for display/registry.py — choosing a backend from the environment.

The registry reads XDG_CURRENT_DESKTOP and XDG_SESSION_TYPE and returns the
right backend class. Only KDE-on-Wayland is implemented; everything else must
produce a clear message naming what was detected and what is supported —
never a stack trace (BRIEF §5.10).

Every test sets the environment explicitly. None of them touch a real display.
"""

from __future__ import annotations

import pytest

from monlet.display import registry
from monlet.display.base import DisplayBackend, UnsupportedEnvironment


def set_env(monkeypatch, desktop: str | None, session: str | None) -> None:
    """Put the two detection variables in a known state.

    Deletes rather than blanks when None: an unset variable and an empty one
    are different situations, and a bare SSH session genuinely has them
    unset.
    """
    for name, value in (
        ("XDG_CURRENT_DESKTOP", desktop),
        ("XDG_SESSION_TYPE", session),
    ):
        if value is None:
            monkeypatch.delenv(name, raising=False)
        else:
            monkeypatch.setenv(name, value)


class TestDetection:
    def test_kde_on_wayland_is_supported(self, monkeypatch):
        set_env(monkeypatch, "KDE", "wayland")

        backend = registry.detect_backend()

        assert issubclass(backend, DisplayBackend)

    def test_desktop_name_is_matched_case_insensitively(self, monkeypatch):
        # Distros disagree on capitalisation. Measured "KDE" on this machine,
        # but the spec allows any case and it is not worth a bug report.
        set_env(monkeypatch, "kde", "wayland")

        assert registry.detect_backend() is not None

    def test_colon_separated_desktop_list_is_handled(self, monkeypatch):
        # XDG_CURRENT_DESKTOP is specified as a colon-separated list of
        # names in preference order, and some setups really do set several.
        set_env(monkeypatch, "KDE:GNOME", "wayland")

        assert registry.detect_backend() is not None

    def test_trailing_whitespace_does_not_break_detection(self, monkeypatch):
        set_env(monkeypatch, " KDE ", " wayland ")

        assert registry.detect_backend() is not None


class TestUnsupportedEnvironments:
    def test_kde_on_x11_is_rejected(self, monkeypatch):
        # D1: krfb-virtualmonitor exits immediately on X11 with "Virtual
        # Monitors are only supported on Wayland". A deliberate check in the
        # binary, not a degraded mode — there is no X11 path at all.
        set_env(monkeypatch, "KDE", "x11")

        with pytest.raises(UnsupportedEnvironment):
            registry.detect_backend()

    def test_gnome_on_wayland_is_rejected(self, monkeypatch):
        set_env(monkeypatch, "GNOME", "wayland")

        with pytest.raises(UnsupportedEnvironment):
            registry.detect_backend()

    def test_unset_environment_is_rejected_not_crashed(self, monkeypatch):
        # A bare SSH session has neither variable set. This must be a clear
        # message, not a TypeError on None.
        set_env(monkeypatch, None, None)

        with pytest.raises(UnsupportedEnvironment):
            registry.detect_backend()

    def test_the_error_names_what_was_detected_and_what_is_supported(self, monkeypatch):
        # BRIEF §5.10 requires this specifically. "Unsupported environment"
        # on its own tells the user nothing about how to fix it.
        set_env(monkeypatch, "GNOME", "x11")

        with pytest.raises(UnsupportedEnvironment) as excinfo:
            registry.detect_backend()

        message = str(excinfo.value)
        assert "GNOME" in message
        assert "x11" in message
        assert "wayland" in message.lower()

    def test_the_error_says_when_nothing_was_detected(self, monkeypatch):
        set_env(monkeypatch, None, None)

        with pytest.raises(UnsupportedEnvironment) as excinfo:
            registry.detect_backend()

        # "not set" is far more actionable than an empty gap in a sentence.
        assert "not set" in str(excinfo.value).lower()

    def test_unsupported_environment_is_not_a_bare_exception(self):
        # Callers need to catch this specifically to print it nicely rather
        # than swallowing every error in the process.
        assert issubclass(UnsupportedEnvironment, Exception)
