"""assets — where the vendored noVNC client lives, and the URL that opens it.

Two things live here: finding novnc/ on disk (works both from a checkout and
from an installed package, via importlib.resources), and building the query
string vnc_lite.html reads on load.

READ vnc_lite.html BEFORE CHANGING ANYTHING HERE. Its `readQueryVariable`
function returns the raw string from the URL, or the Python-side default if
the parameter is missing -- it never parses "true"/"false" into a real
boolean. That is why view_only is only ever sent as the literal string
"true", never "false": a present-but-string-false value is truthy in
JavaScript and would silently defeat the viewport-only guarantee
(docs/BRIEF.md: no input ever travels back). See tests/test_capture_assets.py.
"""

from __future__ import annotations

import importlib.resources
from pathlib import Path
from urllib.parse import urlencode


def novnc_dir() -> Path:
    """Where the vendored noVNC client lives, as a real filesystem path.

    importlib.resources.files() works whether monlet is running from a git
    checkout (M2-M5's world so far) or from an installed package (pip's
    package-data, see pyproject.toml) -- one call covers both, instead of
    guessing a path relative to __file__.
    """
    return importlib.resources.files("monlet.capture") / "novnc"


def client_url(
    *,
    host: str,
    web_port: int,
    bridge_port: int,
    password: str,
    pin: str,
    quality: int | None = None,
) -> str:
    """The URL a tablet opens to view the virtual monitor.

    host/web_port: where the aiohttp server (capture/web.py) is serving
    vnc_lite.html and the rest of novnc/.
    bridge_port: where websockify (capture/bridge.py) is listening. This is
    the noVNC client's "port" parameter, not web_port -- they are two
    different listening sockets on purpose, so a static file being served
    can never be confused with a live VNC bridge.
    password: the per-run VNC password (D8) -- an internal implementation
    detail, capped at 8 characters, never shown to the user as their
    connection secret.
    pin: this run's pairing PIN (docs/BRIEF.md Sec5.6), embedded so a
    scanned QR code skips the PIN-entry page (capture/pairing.py) entirely
    -- "the QR-encoded URL includes the PIN as a token, so scanning skips
    typing it." A manually-typed URL has no pin here and hits the entry
    page instead, which is the intended fallback.
    quality: config.quality (0-9), matches noVNC's rfb.qualityLevel
    (core/rfb.js:384). When None (default), the parameter is omitted and
    vnc_lite.html falls back to its own literal default of 6 -- which
    matches config.py's default, so omitting is observably the same as
    passing 6. Default is None rather than 6 because every existing
    caller before this milestone is unaware of the parameter, and changing
    the URL shape of every existing call site just to add a redundant
    `quality=6` is churn with no effect. Production callers (daemon_cli,
    first_light_cli) always pass an int, so the omit path is exercised
    only by tests -- which is exactly what it documents.
    """
    query_dict = {
        "port": bridge_port,
        "password": password,
        "pin": pin,
        "view_only": "true",  # see module docstring -- never "false"
        "scale": "true",  # fit the stream to the tablet's viewport
    }
    if quality is not None:
        # Kept as a string here so urlencode treats it like the other
        # values -- it has no special meaning to urlencode but makes the
        # type match the other entries (str, not int) for consistency.
        query_dict["quality"] = str(quality)
    query = urlencode(query_dict)
    return f"http://{host}:{web_port}/vnc_lite.html?{query}"
