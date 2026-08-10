"""pairing — the PIN/cookie gate in front of vnc_lite.html (docs/BRIEF.md Sec5.6).

The one place capture/web.py touches auth.py, per auth.py's own docstring
("capture/web.py's job, once it exists"). Three ways a request to
/vnc_lite.html can go, checked in this order:

1. A valid `monlet_device_token` cookie -- the remembered-device path.
   Admitted immediately, no PIN, no QR (BRIEF: "the client is admitted
   immediately"). This is the whole point of the token: BRIEF explicitly
   forbids adding expiry or a fingerprint check on top of it.
2. A `pin` query parameter matching this run's PIN -- the pairing path. A
   scanned QR code lands here directly (assets.client_url() embeds the PIN
   in the URL); a manually-typed URL does not. Admits the request and, if
   remember_device is on, mints and stores a new device token, replacing
   any previous one (BRIEF: "exactly one remembered device at a time").
3. Neither -- serve a small PIN-entry form instead of the real page.

NO HTTPS ANYWHERE IN THIS PROJECT (LAN-only, by design) -- the cookie
therefore has no `Secure` flag (it would silently never be sent without
HTTPS) and travels in plain text, the same trust model the VNC password
already has (docs/DECISIONS.md D8). `HttpOnly` still keeps it out of reach
of any JS running on the page; `SameSite=Lax` is a reasonable default with
no real cross-site risk on a single-origin LAN app.
"""

from __future__ import annotations

from html import escape

from aiohttp import web

from .. import auth

COOKIE_NAME = "monlet_device_token"
# ~1 year. BRIEF explicitly rejects adding expiry as a "safety" feature on
# top of the token (Sec5.6) -- forget/remember_device=False are the only
# intended ways to end a pairing -- so this exists only so the cookie
# survives ordinary browser housekeeping, not as a real expiry mechanism.
COOKIE_MAX_AGE = 60 * 60 * 24 * 365

_ENTRY_FORM = """<!DOCTYPE html>
<html lang="en">
<head><meta charset="utf-8"><title>monlet — enter PIN</title></head>
<body>
<h1>Enter the PIN shown in the terminal</h1>
<form method="get">
<input type="text" name="pin" inputmode="numeric" pattern="[0-9]*"
       autofocus maxlength="4">
HIDDEN_FIELDS_PLACEHOLDER
<button type="submit">Connect</button>
</form>
</body>
</html>
"""

# Params vnc_lite.html reads from the URL that must survive PIN entry.
# An HTML GET form REPLACES the whole query string, so anything not
# re-submitted as a hidden field is silently lost -- and vnc_lite.html
# defaults `scale` and `view_only` to false, which renders the framebuffer
# 1:1 (a grey screen on a phone) and drops the viewport-only guarantee.
# Found live 2026-08-10; see tests/test_capture_pairing_params.py.
_CARRIED_PARAMS = ("port", "password", "view_only", "scale", "host", "path")


def _hidden_fields(query, *, defaults: dict[str, str]) -> str:
    """Re-emit the connection params as hidden inputs, HTML-escaped.

    Two sources, in priority order:
      1. the request's own query string -- a QR-scanned URL that landed
         here (e.g. wrong PIN) keeps exactly what it arrived with;
      2. server-supplied defaults -- for a BARE hand-typed URL there is
         nothing to round-trip, and only the server knows the VNC password
         and the intended viewport settings.

    Measured 2026-08-10: without (2), typing the URL by hand produced a
    page with no password (noVNC prompt(), invisible on mobile) and
    scale/view_only false (1:1 framebuffer = grey screen, and input not
    suppressed).

    Only a fixed allowlist is emitted: a hostile query param must not be
    able to inject arbitrary fields into this form.
    """
    rows = []
    for name in _CARRIED_PARAMS:
        value = query.get(name) or defaults.get(name)
        if value:
            rows.append(
                f'<input type="hidden" name="{name}" '
                f'value="{escape(str(value), quote=True)}">'
            )
    return "\n".join(rows)


def is_authenticated(request: web.Request, pin: str) -> bool:
    """True if the request carries a valid token cookie or PIN query param.

    Extracted so the create-on-connect control channel (capture/control.py)
    can reuse the same auth logic without duplicating it -- two copies of the
    same security check are how these things quietly drift apart. The
    cookie-minting on successful PIN pairing is deliberately NOT here: the
    control channel has no reason to mint a cookie, and that logic is specific
    to /vnc_lite.html's pairing flow.
    """
    presented_token = request.cookies.get(COOKIE_NAME)
    if auth.check_token(presented_token, auth.load_token()):
        return True
    presented_pin = request.query.get("pin", "")
    if auth.check_pin(presented_pin, pin):
        return True
    return False


def make_handler(
    *,
    pin: str,
    remember_device: bool,
    novnc_dir,
    vnc_password: str = "",
    bridge_port: int | None = None,
):
    """Build the aiohttp route handler for GET /vnc_lite.html.

    pin/remember_device/novnc_dir are captured in this closure rather than
    read from module-level state, so a fresh handler (and fresh PIN) exists
    per server -- important for tests, which start many short-lived servers
    with different PINs in the same process.

    vnc_password/bridge_port are the server-side defaults the PIN form
    falls back to when the incoming URL carried no params at all (a bare
    hand-typed address). Only the server knows these; the user cannot be
    expected to type them. See _hidden_fields.
    """
    # Viewport defaults must match assets.client_url()'s -- "true" strings,
    # never "false": vnc_lite.html's readQueryVariable does no boolean
    # parsing, so any present-but-false value is truthy in JS and would
    # silently defeat the viewport-only guarantee (see assets.py docstring).
    form_defaults = {"view_only": "true", "scale": "true"}
    if vnc_password:
        form_defaults["password"] = vnc_password
    if bridge_port is not None:
        form_defaults["port"] = str(bridge_port)

    async def handle_vnc_lite(request: web.Request) -> web.Response:
        if is_authenticated(request, pin):
            response = web.FileResponse(novnc_dir / "vnc_lite.html")
            # Mint a cookie only on the PIN path (the remembered-device
            # cookie path already has one). is_authenticated() confirms
            # the PIN matched; we need to check separately whether this
            # was the PIN path rather than the cookie path, so we don't
            # mint a new token every time a remembered device reconnects.
            presented_token = request.cookies.get(COOKIE_NAME)
            if not auth.check_token(presented_token, auth.load_token()):
                # This was the PIN path -- a fresh pairing.
                if remember_device:
                    token = auth.generate_token()
                    auth.store_token(token)
                    response.set_cookie(
                        COOKIE_NAME,
                        token,
                        httponly=True,
                        samesite="Lax",
                        path="/",
                        max_age=COOKIE_MAX_AGE,
                    )
            return response

        return web.Response(
            text=_ENTRY_FORM.replace(
                "HIDDEN_FIELDS_PLACEHOLDER",
                _hidden_fields(request.query, defaults=form_defaults),
            ),
            content_type="text/html",
        )

    return handle_vnc_lite
