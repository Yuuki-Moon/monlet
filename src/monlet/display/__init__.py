"""display — creating and destroying the virtual monitor.

One of the project's four seams (docs/BRIEF.md §5.11). The shape is: one
small interface in base.py, one file per implementation, and one registry
function that picks one. Nothing more — no plugin loader, no dependency
injection, no config option naming a backend.

Only KDE-on-Wayland is implemented. The other files are one-liner stubs that
exist to give a clear error, not to hold half-written code.
"""
