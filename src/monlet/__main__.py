"""Lets the package run as `python -m monlet`.

Useful when the `monlet` script isn't on PATH — including during recovery.
"""

from .cli import main

raise SystemExit(main())
