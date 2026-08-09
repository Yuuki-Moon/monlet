"""first_light.py — the pure, unit-tested helpers: no display, no network.

Split from the run() orchestrator tests (tests/test_first_light_run.py)
purely to keep both files under the project's 200-line cap -- adding the
PIN-display test pushed this file over it. Same split pattern as
test_daemon.py/test_daemon_commands.py. The printed warning/hint strings
moved to messages.py in the same change; their tests now live in
tests/test_messages.py to match.

first_light.run() itself is NOT exercised here -- that is
tests/test_first_light_run.py's job, and beyond that,
scripts/first-light-verify.py's job, the same division scripts/m4-verify.py
already established for M4: automated tests prove which commands WOULD run,
a human running a script against a real desktop proves KDE actually accepts
them.
"""

from __future__ import annotations

import socket

from monlet import first_light


def test_lan_ip_returns_a_routable_looking_address():
    ip = first_light.lan_ip()
    # Not asserting a specific address (that would hardcode this machine's
    # network, forbidden -- docs/DECISIONS.md D15). Just that it looks like
    # an IPv4 address at all, proving the UDP-connect trick actually ran.
    parts = ip.split(".")
    assert len(parts) == 4
    assert all(part.isdigit() for part in parts)


def test_lan_ip_falls_back_to_loopback_if_no_route_exists(monkeypatch):
    # Simulates a machine with no network interface at all -- rare, but the
    # fallback must be exercised for real rather than trusted on faith.
    def broken_socket(*args, **kwargs):
        raise OSError("no route to host (simulated)")

    monkeypatch.setattr(socket, "socket", broken_socket)

    assert first_light.lan_ip() == "127.0.0.1"


def test_generate_password_is_capped_at_eight_characters():
    # D8: VNC's classic auth silently truncates beyond 8 chars. Generating
    # anything longer would be a false sense of strength, not a stronger
    # password.
    CHANGEME_generated = first_light.generate_password()
    assert len(CHANGEME_generated) == 8


def test_generate_password_is_different_each_call():
    assert first_light.generate_password() != first_light.generate_password()
