"""The leak test — what keeps the display seam honest as the code grows.

BRIEF §5.10 and docs/ARCHITECTURE.md: no KDE-specific string may appear
outside display/kde_*.py. This test greps the source and fails if one does.
It is what stops the abstraction rotting the moment someone adds a quick
kscreen-doctor call somewhere convenient.

TWO DELIBERATE NARROWINGS OF THE RULE AS BRIEF §5.10 WROTE IT. Both are here
because the literal rule was never compatible with code that already exists
and is verified working, and quietly ignoring that would be worse:

1. COMMENTS AND DOCSTRINGS ARE NOT CHECKED. The rule is about coupling —
   code that invokes KDE tools. A comment explaining *why* stopping the
   process needs SIGTERM rather than SIGINT (measured, see D5) is valuable
   knowledge, and deleting it to satisfy a grep would make the codebase
   worse. Only real code is checked.

2. THE PRODUCT'S OWN TAGLINE IS NOT A DEPENDENCY. monlet is a KDE tool; its
   --help text saying "for KDE Plasma" is a true description shown to users,
   not a call into KDE. The exact phrase "KDE Plasma" is therefore allowed.

Plus a two-file allowlist for the --recover path — see ALLOWED_OUTSIDE_DISPLAY
below for exactly why. See D20.
"""

from __future__ import annotations

import io
import tokenize
from pathlib import Path

# The strings that must not escape the KDE backend.
KDE_STRINGS = ["kscreen-doctor", "krfb-virtualmonitor", "kwin", "plasma"]

# The product's own name. Describing what monlet is for is not coupling.
PRODUCT_TAGLINE = "kde plasma"

SRC = Path(__file__).parent.parent / "src" / "monlet"

# Files allowed to name KDE tools despite living outside display/.
#
# state.py and recover.py are the --recover path. --recover must work over a
# bare SSH session with no graphical login, and D18 records exactly what goes
# wrong when that path depends on the environment: WAYLAND_DISPLAY is unset
# there, and kscreen-doctor aborted with a Qt platform-plugin error until the
# snapshot carried the value explicitly. XDG_CURRENT_DESKTOP — which is what
# display/registry.py reads to choose a backend — is unset in that same shell
# for the same reason.
#
# So routing recovery through the registry would reintroduce the class of bug
# the user found by breaking their own display over SSH. The emergency path
# stays deliberately dumb and direct. See D20.
#
# A literal list, not a pattern: a NEW file that leaks still fails.
ALLOWED_OUTSIDE_DISPLAY = {"state.py", "recover.py"}


def code_without_comments(path: Path) -> str:
    """Return the file's code with comments and docstrings removed.

    Uses Python's own tokenizer rather than guessing with regexes, so it
    cannot be fooled by a `#` inside a string or a quote inside a comment.

    A STRING token at the start of a logical line is a docstring (nothing
    uses its value), so it is dropped. A string used as a real value — like
    the command list `["kscreen-doctor", "-j"]` — never sits there, so it
    survives and is still checked. That is the distinction this test cares
    about: prose versus code.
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

        if token.type in (tokenize.NEWLINE, tokenize.NL, tokenize.INDENT):
            at_line_start = True
        elif token.type not in (tokenize.COMMENT, tokenize.DEDENT):
            at_line_start = False

    return "\n".join(kept).lower()


def find_leaks(path: Path) -> list[str]:
    """Names of KDE strings genuinely used in `path`'s code."""
    code = code_without_comments(path).replace(PRODUCT_TAGLINE, "")
    return [needle for needle in KDE_STRINGS if needle in code]


def python_files_outside_display() -> list[Path]:
    return [
        p
        for p in SRC.rglob("*.py")
        if "display" not in p.parts and "__pycache__" not in p.parts
    ]


def test_no_kde_strings_leak_outside_the_display_backend():
    leaks = []
    for path in python_files_outside_display():
        if path.name in ALLOWED_OUTSIDE_DISPLAY:
            continue
        for needle in find_leaks(path):
            leaks.append(f"{path.relative_to(SRC)} uses {needle!r}")

    assert not leaks, (
        "KDE-specific strings escaped the display seam:\n  "
        + "\n  ".join(leaks)
        + "\n\nPut KDE-specific code in display/kde_*.py. If the file truly "
        "belongs on the emergency --recover path, add it to "
        "ALLOWED_OUTSIDE_DISPLAY and say why out loud."
    )


def test_kde_strings_stay_inside_files_named_kde_star():
    # Within display/, only kde_*.py may name KDE tools. base.py and
    # registry.py must stay generic or the seam is purely decorative.
    leaks = []
    for path in (SRC / "display").rglob("*.py"):
        if path.name.startswith("kde_") or "__pycache__" in path.parts:
            continue
        for needle in find_leaks(path):
            leaks.append(f"display/{path.name} uses {needle!r}")

    assert not leaks, "KDE strings in display/ outside kde_*.py:\n  " + "\n  ".join(
        leaks
    )


def test_the_display_seam_actually_exists():
    # Guards the test above from passing vacuously: rglob over a missing
    # directory finds nothing and reports success, which would look identical
    # to a clean result.
    assert (SRC / "display").is_dir(), "display/ package is missing"


def test_the_allowlist_stays_small_and_deliberate():
    # A guard on the guard. If this grows, the seam has stopped meaning much,
    # and that should be a conscious decision with a decision record rather
    # than a quiet edit. Changing the list means changing this test too.
    assert ALLOWED_OUTSIDE_DISPLAY == {"state.py", "recover.py"}


def test_allowlisted_files_still_exist():
    # If either is renamed the exemption silently stops applying, and this
    # says so rather than letting it rot into a meaningless string.
    for name in ALLOWED_OUTSIDE_DISPLAY:
        assert (SRC / name).exists(), f"allowlisted {name} no longer exists"


def test_detects_a_leak_in_real_code(tmp_path):
    # Proves the detector is not vacuous. Without this, a broken checker
    # would make every test above pass for the wrong reason — precisely the
    # failure a leak test exists to prevent.
    leaky = tmp_path / "leaky.py"
    leaky.write_text('runner.run(["kscreen-doctor", "-j"])\n')

    assert find_leaks(leaky) == ["kscreen-doctor"]


def test_ignores_a_mention_in_a_comment_or_docstring(tmp_path):
    # The narrowing documented at the top of this file, pinned by a test so
    # it stays a deliberate decision rather than an accident.
    prose = tmp_path / "prose.py"
    prose.write_text(
        '"""Stops the krfb-virtualmonitor process."""\n'
        "# kscreen-doctor is not called here.\n"
        "x = 1\n"
    )

    assert find_leaks(prose) == []


def test_does_not_flag_the_product_tagline(tmp_path):
    tagline = tmp_path / "tagline.py"
    tagline.write_text('help_text = "a second monitor for KDE Plasma"\n')

    assert find_leaks(tagline) == []
