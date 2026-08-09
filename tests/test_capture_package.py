"""Proves the vendored noVNC actually ships as part of the installed package.

WHY THIS EXISTS: `[tool.setuptools.package-data]` in pyproject.toml names
"monlet.capture" as the package to attach the vendored files to. That only
works if setuptools' package finder actually discovers `monlet.capture` as a
package — which requires an `__init__.py`. Without one, `find_packages()`
silently skips the directory and the package-data entry points at nothing
that exists. It happened to still work by accident (setuptools fell back to
a namespace-package scan), but "works by accident" is exactly the kind of
claim docs/DECISIONS.md D14 says must be corrected, not left alone because
it happens to pass today.

Also re-checks that the cursor patch (docs/DECISIONS.md D3,
patches/novnc-no-cursor-shape.patch) is still present in the vendored copy —
a future re-vendor that forgets to reapply it would otherwise pass silently.
"""

from __future__ import annotations

from pathlib import Path

SRC = Path(__file__).parent.parent / "src" / "monlet"


def test_capture_is_a_real_python_package():
    # Not just "the directory exists" -- an actual __init__.py, so
    # setuptools.find_packages() (not just find_namespace_packages()) can
    # see it. See pyproject.toml's package-data comment.
    assert (SRC / "capture" / "__init__.py").is_file()


def test_setuptools_find_packages_discovers_capture():
    # Import setuptools directly rather than shelling out to a build tool --
    # this is exactly the function pip uses under the hood, and it fails
    # instantly if __init__.py goes missing again.
    #
    # novnc/ itself is deliberately NOT a Python package (no __init__.py) --
    # it's vendored JS, not importable code. The package-data glob
    # "novnc/**/*" in pyproject.toml picks up its files as DATA belonging to
    # the "monlet.capture" package, which is the thing that must exist.
    from setuptools import find_packages

    packages = find_packages(where=str(SRC.parent))
    assert "monlet.capture" in packages


def test_vendored_novnc_client_page_exists():
    assert (SRC / "capture" / "novnc" / "vnc_lite.html").is_file()


def test_cursor_patch_is_still_applied():
    # Guards against a future re-vendor of noVNC silently reintroducing the
    # cursor-shape REQUEST the patch removes (D3). The patch only deletes the
    # two encs.push(...) lines that ask the server for cursor-shape data --
    # it does not (and should not) delete the dead _handleCursor() code that
    # would run if a server ever sent it anyway. So this checks the request
    # is gone, not that the string never appears in the file at all.
    rfb_js = (SRC / "capture" / "novnc" / "core" / "rfb.js").read_text()
    assert "monlet patch" in rfb_js
    assert "encs.push(encodings.pseudoEncodingCursor)" not in rfb_js
    assert "encs.push(encodings.pseudoEncodingVMwareCursor)" not in rfb_js
