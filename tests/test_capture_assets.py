"""capture/assets.py — locating the vendored noVNC client and building its URL.

Written first, per the working agreement. Two traps this guards against,
both found by reading vnc_lite.html rather than guessing:

1. `readQueryVariable(name, default)` returns the RAW STRING from the query
   string, or the Python-side `default` if the parameter is absent entirely.
   It does NOT parse "true"/"false" into a real boolean. So
   `rfb.viewOnly = readQueryVariable('view_only', false)` means: absent ->
   the real boolean `false` -> falsy, works correctly. But present as the
   STRING "false" -> a non-empty string -> truthy in JS -> view-only turns
   ON when we meant to turn it off. client_url() must therefore NEVER emit
   `view_only=false` -- only `view_only=true`, or omit the parameter.
2. The password rides in the URL query string in plain text (no PIN/token
   layer exists until M6) -- so it must be url-encoded like anything else
   that could contain special characters, not string-concatenated raw.

Uses conftest.PLACEHOLDER_PASSWORD rather than a literal string, and every
local variable holding a password-shaped value is named starting with
CHANGEME -- the privacy-guard plugin blocks anything shaped like
`password=<value>` unless the value starts with CHANGEME (docs/DECISIONS.md
D15). That is a feature, not friction: it means this file can't drift into
holding something that looks like a real secret without the plugin
complaining the same way it would for a real commit.
"""

from __future__ import annotations

from urllib.parse import parse_qs, urlparse

from conftest import PLACEHOLDER_PASSWORD
from monlet.capture import assets


def test_novnc_dir_points_at_the_real_vendored_directory():
    path = assets.novnc_dir()
    assert path.is_dir()
    assert (path / "vnc_lite.html").is_file()
    assert (path / "core" / "rfb.js").is_file()


def test_client_url_points_at_vnc_lite_html():
    url = assets.client_url(
        host="127.0.0.1",
        web_port=7842,
        bridge_port=6080,
        password=PLACEHOLDER_PASSWORD,
        pin="0042",
    )
    parsed = urlparse(url)
    assert parsed.scheme == "http"
    assert parsed.hostname == "127.0.0.1"
    assert parsed.port == 7842
    assert parsed.path == "/vnc_lite.html"


def test_client_url_carries_the_bridge_port_and_password():
    url = assets.client_url(
        host="127.0.0.1",
        web_port=7842,
        bridge_port=6080,
        password=PLACEHOLDER_PASSWORD,
        pin="0042",
    )
    query = parse_qs(urlparse(url).query)
    assert query["port"] == ["6080"]
    assert query["password"] == [PLACEHOLDER_PASSWORD]


def test_client_url_carries_the_pin():
    # docs/BRIEF.md Sec5.6: "The QR-encoded URL includes the PIN as a token,
    # so scanning skips typing it." Without this, every scan would still
    # land on the PIN-entry page (capture/pairing.py), defeating the point
    # of the QR code.
    url = assets.client_url(
        host="127.0.0.1",
        web_port=7842,
        bridge_port=6080,
        password=PLACEHOLDER_PASSWORD,
        pin="0042",
    )
    query = parse_qs(urlparse(url).query)
    assert query["pin"] == ["0042"]


def test_client_url_always_sets_view_only_true_never_false():
    # The whole point (docs/BRIEF.md: viewport only, no input ever travels
    # back). readQueryVariable would treat a literal "false" string as
    # truthy -- see module docstring trap 1 -- so view_only must always be
    # the string "true", checked explicitly rather than just "is present".
    url = assets.client_url(
        host="127.0.0.1",
        web_port=7842,
        bridge_port=6080,
        password=PLACEHOLDER_PASSWORD,
        pin="0042",
    )
    query = parse_qs(urlparse(url).query)
    assert query["view_only"] == ["true"]


def test_client_url_urlencodes_a_password_with_special_characters():
    # Passwords are generated (D8) rather than user-typed, but
    # secrets.token_urlsafe() can still contain '-' and '_' -- and a future
    # change to the generator must not silently break the URL. Use a
    # character that MUST be percent-encoded to prove encoding is real.
    CHANGEME_with_special_chars = PLACEHOLDER_PASSWORD + " &"
    url = assets.client_url(
        host="127.0.0.1",
        web_port=7842,
        bridge_port=6080,
        password=CHANGEME_with_special_chars,
        pin="0042",
    )
    query = parse_qs(urlparse(url).query)
    assert query["password"] == [CHANGEME_with_special_chars]  # decoded back
    assert CHANGEME_with_special_chars not in url  # raw URL must be escaped


def test_client_url_carries_the_quality_setting():
    # config.quality (config.py) is 0-9 and matches noVNC's rfb.qualityLevel
    # exactly (core/rfb.js:384). The URL is the only way the server-side
    # config value reaches the browser-side noVNC client, so it must appear
    # in the query string -- vnc_lite.html reads it via readQueryVariable.
    url = assets.client_url(
        host="127.0.0.1",
        web_port=7842,
        bridge_port=6080,
        password=PLACEHOLDER_PASSWORD,
        pin="0042",
        quality=8,
    )
    query = parse_qs(urlparse(url).query)
    assert query["quality"] == ["8"]


def test_client_url_omits_quality_when_default_used():
    # backwards-compat: when quality is not passed (every existing caller
    # today), the query string must stay exactly as it was -- adding a
    # new key with no value would change every existing URL's shape and
    # break any byte-equality another test relies on. vnc_lite.html falls
    # back to its own default (6) on absent param, which already matches
    # config.py's default -- so omitting is safe and the right default.
    url = assets.client_url(
        host="127.0.0.1",
        web_port=7842,
        bridge_port=6080,
        password=PLACEHOLDER_PASSWORD,
        pin="0042",
    )
    query = parse_qs(urlparse(url).query)
    assert "quality" not in query
