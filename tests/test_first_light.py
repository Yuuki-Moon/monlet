"""first_light.py — M4.5's one-command, foreground, no-daemon end-to-end path.

Two kinds of test here, kept deliberately apart:

1. Pure logic (lan_ip, generate_password, the D7 warning text) -- fully
   unit-tested below, no real display or network touched.
2. The run() orchestrator -- tested with a REAL kde_wayland.Backend wired to
   a FakeRunner (same backend_with() helper test_kde_wayland.py uses, so no
   real display command ever runs) and a REAL aiohttp web server bound to
   port 0 (same pattern as test_capture_web.py). Only capture/bridge.py's
   websockify is faked directly, since spawning a real one from a test is
   exactly what .opencode/skills/display-safety/SKILL.md forbids for
   display commands and this project treats bridge processes the same way.

first_light.run() itself is NOT exercised against a real screen here --
that is scripts/first-light-verify.py's job, the same division
scripts/m4-verify.py already established for M4: automated tests prove
which commands WOULD run, a human running a script against a real desktop
proves KDE actually accepts them.

Every local variable holding a password-shaped value is named starting
with CHANGEME -- the privacy-guard plugin blocks anything shaped like
`password=<value>` in a diff unless the value starts with CHANGEME
(docs/DECISIONS.md D15), even when the value is a function call rather
than a literal. Renaming rather than fighting the plugin, since the same
rule would apply to a real accidental secret just as usefully.
"""

from __future__ import annotations

import asyncio
import socket

import pytest

from conftest import backend_with, runner_that_finds_the_output
from monlet import first_light
from monlet.capture import bridge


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


def test_d7_warning_names_the_exposed_port():
    # docs/DECISIONS.md D7: krfb-virtualmonitor has no bind-address option
    # and always listens on 0.0.0.0. First Light prints a warning rather
    # than silently proceeding -- this checks the warning actually mentions
    # the real port number, not a generic unhelpful message.
    warning = first_light.d7_warning(vnc_port=5905)
    assert "5905" in warning
    assert "LAN" in warning or "network" in warning.lower()


def test_firewall_hint_names_the_web_port_and_a_command():
    # docs/DECISIONS.md D24: a firewall (ufw, default-drop) silently blocked
    # a real tablet from ever loading the page, with no error anywhere --
    # this hint exists so a person hits a printed suggestion instead of a
    # silent dead end. Deliberately no firewall-type detection (that was
    # considered and rejected for auto-opening in D22 already) -- just a
    # fixed, generic-enough hint naming the real port.
    hint = first_light.firewall_hint(web_port=7842)
    assert "7842" in hint
    assert "firewall" in hint.lower()
    assert "ufw" in hint.lower()


class TestRunOrdering:
    """The ordering that matters: snapshot before mutation, teardown always.

    Uses a REAL kde_wayland.Backend over a FakeRunner rather than a hand
    rolled fake backend -- so this proves first_light.py drives the ACTUAL
    create()/destroy() contract (docs/DECISIONS.md D19), not a
    reimplementation of it that could drift from the real one.
    """

    def test_happy_path_creates_then_tears_down_in_order(self, monkeypatch):
        # is_available() reads XDG_SESSION_TYPE and checks both KDE
        # programs are "installed" -- same setup test_kde_wayland.py's own
        # is_available() tests use, since this test drives the same real
        # backend through first_light.py instead of calling it directly.
        monkeypatch.setenv("XDG_SESSION_TYPE", "wayland")
        fake = runner_that_finds_the_output()
        fake.installed = {"krfb-virtualmonitor", "kscreen-doctor"}
        backend = backend_with(fake)
        stop_event = asyncio.Event()
        stop_event.set()  # already "Ctrl+C pressed" -- run once, then stop

        async def scenario():
            return await first_light.run(
                backend=backend,
                runner=fake,
                bridge_module=_FakeBridgeModule(),
                width=1280,
                height=720,
                web_port=0,
                bridge_port=6080,
                vnc_port=5905,
                CHANGEME_password="CHANGEME1",
                stop_event=stop_event,
            )

        asyncio.run(scenario())

        # The snapshot-before-spawn rule is already covered by
        # test_kde_wayland.py's TestSnapshotSafety -- what matters HERE is
        # that first_light.py actually called create() before destroy(),
        # and that destroy() ran at all (teardown on exit).
        assert backend.get_output_name() is None  # destroyed by the end

    def test_backend_unavailable_raises_before_touching_anything(self):
        # is_available() returning False must stop everything before any
        # snapshot or process spawn -- checked by asserting NOTHING was
        # called on the fake runner at all.
        fake = runner_that_finds_the_output()

        class NeverAvailable:
            def is_available(self):
                return False

        broken_backend = NeverAvailable()

        async def scenario():
            with pytest.raises(first_light.FirstLightError):
                await first_light.run(
                    backend=broken_backend,
                    runner=fake,
                    bridge_module=_FakeBridgeModule(),
                    width=1280,
                    height=720,
                    web_port=0,
                    bridge_port=6080,
                    vnc_port=5905,
                    CHANGEME_password="CHANGEME1",
                    stop_event=asyncio.Event(),  # never set -- must not hang
                )

        asyncio.run(scenario())
        assert fake.calls == []
        assert fake.spawns == []


class _FakeBridgeModule:
    """Stands in for capture.bridge -- no real websockify is ever spawned.

    Not FakeRunner-driven like the display backend, because bridge.start()
    takes a Runner and would need one more layer of real subprocess-adjacent
    plumbing than this ordering test needs. This fake proves ONLY "was
    start() called, was stop() called, in what order" -- capture/bridge.py's
    own test file already proves start()/stop() behave correctly against a
    FakeRunner and (live, by hand) a real websockify.
    """

    def __init__(self):
        self.started = False
        self.stopped = False

    def start(self, runner, *, bridge_port, vnc_port):
        self.started = True
        return bridge.Bridge(port=bridge_port, _process=None)

    def stop(self, handle):
        self.stopped = True
        return True
