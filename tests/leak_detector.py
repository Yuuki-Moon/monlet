"""leak_detector — shared machinery behind test_leak.py and test_leak_capture.py.

Split out of conftest.py (which was sitting exactly at the 200-line cap)
purely to keep it under that cap. Both leak tests check the same shape of
thing -- "did a seam-specific string escape into code that should be
generic" -- for a different seam (KDE strings vs. websockify/novnc/
gstreamer), so the detector lives once, here, rather than as two copies
that could quietly drift apart.

FIXED A REAL BUG WHILE WRITING first_light.py (docs/DECISIONS.md D14: wrong
facts on disk get corrected in place, out loud). code_without_comments()
only ever collected tokenize.STRING and tokenize.NAME tokens. On Python
3.12+ (this project runs 3.14, see pyproject.toml requires-python and
AGENTS.md), an f-string's literal text is NOT a STRING token -- PEP 701
tokenizes it as FSTRING_START / FSTRING_MIDDLE / FSTRING_END instead, so
`f"krfb-virtualmonitor is broken"` tokenized to nothing being checked at
all. Confirmed directly: a leak test written to include that exact string
outside display/kde_*.py passed when it should have failed. Both leak
tests were silently unable to catch a leak hidden inside an f-string this
whole time. Fixed by also collecting FSTRING_MIDDLE. Guarded with
getattr() rather than a bare import, since FSTRING_MIDDLE does not exist
before Python 3.12 and this project's own requires-python floor is 3.11.
"""

from __future__ import annotations

import io
import tokenize
from pathlib import Path

# The source tree the leak tests grep. Shared here because two files need
# it: test_leak.py (KDE strings) and test_leak_capture.py (capture strings).
SRC = Path(__file__).parent.parent / "src" / "monlet"

# None on Python < 3.12, where f-strings still tokenize as plain STRING
# tokens and this extra check is simply never needed.
_FSTRING_MIDDLE = getattr(tokenize, "FSTRING_MIDDLE", None)


def code_without_comments(path: Path) -> str:
    """Return the file's code with comments and docstrings removed.

    Uses Python's own tokenizer rather than guessing with regexes, so it
    cannot be fooled by a `#` inside a string or a quote inside a comment.

    A STRING token at the start of a logical line is a docstring (nothing
    uses its value), so it is dropped. A string used as a real value — like
    the command list `["kscreen-doctor", "-j"]` — never sits there, so it
    survives and is still checked. That is the distinction this test cares
    about: prose versus code.

    f-string literal text (FSTRING_MIDDLE) is always kept, never treated as
    a docstring candidate — an f-string can never legally be a docstring, so
    the "at start of line" exemption doesn't apply to it.
    """
    kept: list[str] = []
    at_line_start = True

    for token in tokenize.generate_tokens(io.StringIO(path.read_text()).readline):
        if token.type == tokenize.COMMENT:
            continue
        if token.type == tokenize.STRING and at_line_start:
            continue  # a docstring: its value is never used
        if token.type == tokenize.STRING:
            kept.append(token.string)
        elif token.type == tokenize.NAME:
            kept.append(token.string)
        elif _FSTRING_MIDDLE is not None and token.type == _FSTRING_MIDDLE:
            kept.append(token.string)

        if token.type in (tokenize.NEWLINE, tokenize.NL, tokenize.INDENT):
            at_line_start = True
        elif token.type not in (tokenize.COMMENT, tokenize.DEDENT):
            at_line_start = False

    return "\n".join(kept).lower()


def find_leaks(path: Path, needles: list[str], exempt: str = "") -> list[str]:
    """Which of `needles` genuinely appear in `path`'s code (not comments).

    `exempt` is lowercased and stripped out before checking — used to let a
    product tagline like "KDE Plasma" through without flagging every file
    that describes what monlet is for.
    """
    code = code_without_comments(path)
    if exempt:
        code = code.replace(exempt, "")
    return [needle for needle in needles if needle in code]


def python_files_outside(dirname: str) -> list[Path]:
    """.py files under src/monlet, excluding one subdirectory and caches."""
    return [
        p
        for p in SRC.rglob("*.py")
        if dirname not in p.parts and "__pycache__" not in p.parts
    ]
