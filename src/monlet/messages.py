"""messages — the fixed, printed user-facing strings first_light.py shows.

Split out of first_light.py purely to keep that file under the project's
200-line cap (adding PIN display pushed it over). Pure text-formatting only
-- no I/O, no display, no network -- so these stay trivially unit-testable
without any of first_light.py's async/backend/runner machinery.
"""

from __future__ import annotations


def d7_warning(*, vnc_port: int) -> str:
    """The security warning printed before anything starts. See D7.

    Deliberately says "the virtual monitor's VNC server" rather than naming
    krfb-virtualmonitor directly -- this file lives outside display/, and
    display/kde_*.py is the only place that name is allowed to appear
    (tests/test_leak.py). The warning is just as clear to a user either way.
    """
    return (
        f"WARNING: the VNC port ({vnc_port}) has no bind-address option in "
        f"the virtual monitor's VNC server and listens on ALL network "
        f"interfaces, not just this machine. Anyone on your LAN who "
        f"guesses or captures the VNC password could connect directly, "
        f"bypassing this tool's own page entirely. Only the VNC password "
        f"(shown below, 8 characters, generated fresh this run) protects "
        f"it. This is a known gap, tracked in docs/DECISIONS.md D7, not "
        f"yet fixed."
    )


def firewall_hint(*, web_port: int) -> str:
    """A printed suggestion if the tablet can't connect. See D24.

    Deliberately does NOT try to detect which firewall is active or whether
    the port is actually blocked -- docs/DECISIONS.md D22 already weighed
    that for the VNC port and rejected it as its own rabbit hole across
    ufw/firewalld/nftables, with a false "you're fine" being worse than an
    unconditional hint. `ufw` is named as a concrete example command since
    it's what this project has actually hit (D24), not because it's
    guaranteed to be what any given machine uses.
    """
    return (
        f"If your tablet can't connect, a firewall may be blocking port "
        f"{web_port} (the page it needs to load first). Try:\n"
        f"  sudo ufw allow {web_port}/tcp\n"
        f"(or the equivalent command for your firewall, if not ufw)."
    )
