"""capture — getting pixels from the virtual monitor to the browser.

One of the project's four seams (docs/BRIEF.md §5.11). Path A only for now:
krfb-virtualmonitor's own VNC server, bridged to WebSockets by websockify, and
displayed by the vendored noVNC client in novnc/. No Path B stub exists here —
BRIEF §5.11 rule 3 says speculative code is worse than none, and there is
nothing to abstract yet with exactly one implementation.

No KDE-specific string may appear here, and no websockify/novnc/gstreamer
string may appear outside here — see tests/test_leak.py and
tests/test_leak_capture.py.
"""
