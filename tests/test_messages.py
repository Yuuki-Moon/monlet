"""messages.py — the fixed, printed user-facing strings first_light.py shows.

Split out of tests/test_first_light.py in the same change that split
d7_warning()/firewall_hint() out of first_light.py into their own module
(docs/ROADMAP.md M6, PIN-display work) -- keeps the test file matching the
module it exercises one-to-one.
"""

from __future__ import annotations

from monlet import messages


def test_d7_warning_names_the_exposed_port():
    # docs/DECISIONS.md D7: krfb-virtualmonitor has no bind-address option
    # and always listens on 0.0.0.0. First Light prints a warning rather
    # than silently proceeding -- this checks the warning actually mentions
    # the real port number, not a generic unhelpful message.
    warning = messages.d7_warning(vnc_port=5905)
    assert "5905" in warning
    assert "LAN" in warning or "network" in warning.lower()


def test_firewall_hint_names_the_web_port_and_a_command():
    # docs/DECISIONS.md D24: a firewall (ufw, default-drop) silently blocked
    # a real tablet from ever loading the page, with no error anywhere --
    # this hint exists so a person hits a printed suggestion instead of a
    # silent dead end. Deliberately no firewall-type detection (that was
    # considered and rejected for auto-opening in D22 already) -- just a
    # fixed, generic-enough hint naming the real port.
    hint = messages.firewall_hint(web_port=7842)
    assert "7842" in hint
    assert "firewall" in hint.lower()
    assert "ufw" in hint.lower()
