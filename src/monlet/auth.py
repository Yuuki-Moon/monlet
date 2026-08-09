"""auth — the PIN + device-token seam (docs/BRIEF.md §5.6).

Two ways for a client to get in: a 4-digit PIN typed or scanned fresh every
run, or a long-lived token from a previous pairing that skips the PIN
entirely (the "remembered device"). This module is deliberately the ONE
place both checks live -- BRIEF.md §5.6 asks for that explicitly, so a
stronger auth scheme can replace this file later without anything else in
the codebase needing to change.

WHAT THIS MODULE DOES NOT DO: it knows nothing about HTTP, cookies, or
aiohttp. It has no idea how the PIN or token reach the browser -- that is
capture/web.py's job, once it exists (still a TODO, see that file). Kept
separate on purpose: the logic of "does this PIN/token match" should be
testable without spinning up a web server.

Storage: exactly one remembered device at a time (BRIEF.md §5.6) -- storing
a new token always overwrites the old one, there is no list. Lives in
paths.device_token_file(), NOT the snapshot file -- see that function's own
docstring for why.
"""

from __future__ import annotations

import json
import os
import secrets

from . import paths


def generate_pin() -> str:
    """A fresh 4-digit PIN, zero-padded (e.g. "0042"), regenerated every run.

    secrets.randbelow(), not random.randint() -- this gates real access to
    the client page, so it needs to be unguessable, not just "look random".
    """
    return f"{secrets.randbelow(10000):04d}"


def generate_token() -> str:
    """A long random device token, generated once per successful pairing.

    token_urlsafe(32) gives ~43 characters of URL-safe text from 32 random
    bytes -- long enough that guessing it is not a realistic attack, and
    safe to embed directly in a cookie value with no extra encoding.
    """
    return secrets.token_urlsafe(32)


def store_token(token: str) -> None:
    """Remember `token` as the one paired device, replacing any previous one.

    Reuses the same "write to a temp file, then rename over the real path"
    trick as state.py's _atomic_write -- a crash mid-write must never leave
    a half-written token file behind.
    """
    path = paths.device_token_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(path.suffix + ".tmp")
    tmp_path.write_text(json.dumps({"token": token}))
    os.replace(tmp_path, path)


def load_token() -> str | None:
    """Read back the remembered token, or None if there isn't one (yet).

    Never raises: a missing file (nothing paired yet) and a corrupt file
    (should never happen, but a checked-in bug or a killed write half-done
    both must not crash the daemon) are treated the same way -- no
    remembered device, fall back to asking for the PIN.
    """
    path = paths.device_token_file()
    if not path.exists():
        return None
    try:
        raw = json.loads(path.read_text())
        return raw["token"]
    except (json.JSONDecodeError, KeyError, TypeError):
        return None


def clear_token() -> None:
    """Forget the remembered device. Safe to call when nothing is stored.

    This is what `monlet forget` will call once it stops being a stub
    (docs/ROADMAP.md M6) -- not wired up yet, this is only the primitive.
    """
    path = paths.device_token_file()
    path.unlink(missing_ok=True)


def check_pin(presented: str, expected: str) -> bool:
    """True if `presented` matches this run's PIN.

    secrets.compare_digest instead of `==` -- a plain string comparison
    returns as soon as it finds a mismatched character, which leaks timing
    information an attacker could use to guess the PIN one digit at a time.
    compare_digest always takes the same time regardless of where the
    strings first differ.
    """
    return secrets.compare_digest(presented, expected)


def check_token(presented: str | None, stored: str | None) -> bool:
    """True if `presented` matches the remembered device's token.

    `stored` is None when no device has ever paired -- must reject
    everything in that case, including an empty string, rather than letting
    two "nothing"s accidentally compare equal.

    `presented` is also None on every real request with no cookie sent at
    all (the normal, majority case) -- a browser's request.cookies.get()
    returns None, not "", when the cookie is absent. secrets.compare_digest
    requires two str/bytes arguments and raises TypeError on None, so both
    None cases are checked before it's ever called.
    """
    if stored is None or presented is None:
        return False
    return secrets.compare_digest(presented, stored)
