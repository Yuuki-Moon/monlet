"""Tests for auth — the PIN + device-token seam (docs/BRIEF.md §5.6).

Every XDG path is redirected into tmp_path, same pattern as
tests/test_state_snapshot.py, so these tests never touch a real home
directory. This module knows nothing about HTTP, cookies, or aiohttp -- that
wiring is separate, later work. Here we only test the pure PIN/token logic.
"""

from __future__ import annotations

import pytest

from monlet import auth, paths


@pytest.fixture(autouse=True)
def redirect_xdg_dirs(tmp_path, monkeypatch):
    """Point every XDG path at tmp_path so tests never touch a real home dir."""
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(tmp_path / "run"))


def test_generate_pin_is_four_digits():
    pin = auth.generate_pin()

    assert len(pin) == 4
    assert pin.isdigit()


def test_generate_pin_is_zero_padded():
    # A PIN like "7" must come back as "0007", not "7" -- fixed width matters
    # for display and for comparing against what the user typed.
    seen_short = False
    for _ in range(500):
        if auth.generate_pin().startswith("0"):
            seen_short = True
            break
    assert seen_short, "never saw a zero-padded PIN in 500 tries -- suspicious"


def test_generate_token_is_reasonably_long():
    token = auth.generate_token()

    assert len(token) >= 32


def test_generate_token_differs_each_call():
    assert auth.generate_token() != auth.generate_token()


def test_store_then_load_roundtrip():
    auth.store_token("abc123")

    assert auth.load_token() == "abc123"


def test_load_with_no_file_returns_none():
    assert auth.load_token() is None


def test_load_with_corrupt_file_returns_none_not_raise():
    path = paths.device_token_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("{not valid json")

    assert auth.load_token() is None


def test_storing_a_new_token_overwrites_not_appends():
    # Exactly one remembered device (docs/BRIEF.md §5.6) -- pairing a new
    # device replaces the old token, it never accumulates a list.
    auth.store_token("first-token")
    auth.store_token("second-token")

    assert auth.load_token() == "second-token"


def test_clear_token_removes_the_file():
    auth.store_token("abc123")

    auth.clear_token()

    assert auth.load_token() is None
    assert not paths.device_token_file().exists()


def test_clear_token_when_nothing_stored_does_not_raise():
    auth.clear_token()  # no exception expected


def test_check_pin_matches():
    assert auth.check_pin("1234", "1234") is True


def test_check_pin_rejects_wrong_value():
    assert auth.check_pin("0000", "1234") is False


def test_check_token_matches():
    assert auth.check_token("abc123", "abc123") is True


def test_check_token_rejects_wrong_value():
    assert auth.check_token("wrong", "abc123") is False


def test_check_token_rejects_when_nothing_stored():
    # stored=None means no device has ever paired -- must never match
    # anything, including an empty string presented by a malicious client.
    assert auth.check_token("anything", None) is False


def test_check_token_rejects_when_nothing_presented():
    # presented=None happens on every real request with no cookie sent at
    # all (the normal case for a first-ever visit) -- request.cookies.get()
    # returns None, not "". Found live while wiring capture/pairing.py:
    # secrets.compare_digest(None, stored) raises TypeError instead of
    # returning False, which would have crashed every unauthenticated
    # request instead of politely rejecting it.
    auth.store_token("abc123")
    assert auth.check_token(None, "abc123") is False
    assert auth.check_token("", None) is False
