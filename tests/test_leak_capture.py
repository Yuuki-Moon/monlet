"""The capture leak test — same idea as test_leak.py, different seam.

docs/ARCHITECTURE.md: "Same rule for capture: no `websockify`, `novnc`, or
`gstreamer` outside `capture/`." docs/ROADMAP.md's M6 section says this test
should exist BEFORE any capture code, because the KDE version of this rule
arrived AFTER state.py and recover.py already shipped in M3/M4 and had to be
narrowed with an allowlist to fit code that already existed (D20). Writing
the rule first, while capture/ is still empty, means the seam is honest from
its first commit instead of bent to fit around one.

This is filed under M4.5 (First Light) rather than M6, because M4.5 is where
the first capture code actually gets written — see docs/ROADMAP.md.

ONE NARROWING, for the same reason D20 narrowed the KDE version:
recover.py's STRAY_PROCESS_PATTERNS already names "websockify" by string, so
--recover can force-kill a stray one even with no capture/ module loaded and
no daemon alive. That is the same bare-SSH-shell requirement that exempted
state.py and recover.py from the KDE rule. See ALLOWED_OUTSIDE_CAPTURE below.

Uses the shared detector in conftest.py (code_without_comments, find_leaks) —
see that file's "Leak-test machinery" section. Comments and docstrings are
not checked, for the same reason test_leak.py doesn't check them: a comment
explaining why recover.py needs to know "websockify" by name is knowledge
worth keeping, not coupling to delete.
"""

from __future__ import annotations

from leak_detector import SRC, find_leaks, python_files_outside

# The strings that must not escape the capture backend.
CAPTURE_STRINGS = ["websockify", "novnc", "gstreamer"]

# Files allowed to name capture tools despite living outside capture/.
#
# recover.py force-kills stray websockify processes by name (alongside
# krfb-virtualmonitor) so --recover works even with capture/ never having
# been imported — e.g. a previous run's daemon died and left one orphaned.
# Routing that through capture/registry.py would need the daemon's own
# config to know which backend was in use, which may not be available to
# the emergency path. Same reasoning as D20's KDE allowlist, applied here.
#
# A literal list, not a pattern: a NEW file that leaks still fails.
ALLOWED_OUTSIDE_CAPTURE = {"recover.py"}


def test_no_capture_strings_leak_outside_the_capture_backend():
    leaks = []
    for path in python_files_outside("capture"):
        if path.name in ALLOWED_OUTSIDE_CAPTURE:
            continue
        for needle in find_leaks(path, CAPTURE_STRINGS):
            leaks.append(f"{path.relative_to(SRC)} uses {needle!r}")

    assert not leaks, (
        "Capture-specific strings escaped the capture seam:\n  "
        + "\n  ".join(leaks)
        + "\n\nPut websockify/novnc/gstreamer code in capture/. If the file "
        "truly belongs on the emergency --recover path, add it to "
        "ALLOWED_OUTSIDE_CAPTURE and say why out loud."
    )


def test_the_allowlist_stays_small_and_deliberate():
    # A guard on the guard, same as test_leak.py's version. If this grows,
    # that should be a conscious, documented decision, not a quiet edit.
    assert ALLOWED_OUTSIDE_CAPTURE == {"recover.py"}


def test_allowlisted_files_still_exist():
    for name in ALLOWED_OUTSIDE_CAPTURE:
        assert (SRC / name).exists(), f"allowlisted {name} no longer exists"


def test_detects_a_leak_in_real_code(tmp_path):
    # Proves the detector actually greps rather than passing vacuously.
    leaky = tmp_path / "leaky.py"
    leaky.write_text('runner.spawn(["websockify", "--web", novnc_dir])\n')

    assert find_leaks(leaky, CAPTURE_STRINGS) == ["websockify", "novnc"]


def test_ignores_a_mention_in_a_comment_or_docstring(tmp_path):
    prose = tmp_path / "prose.py"
    prose.write_text(
        '"""Starts websockify to bridge the VNC port to a browser."""\n'
        "# novnc and gstreamer are not used here.\n"
        "x = 1\n"
    )

    assert find_leaks(prose, CAPTURE_STRINGS) == []
