"""Shared test fixtures and helpers.

Split out because several test files need the same fake snapshot builder and
the same KDE-backend scaffolding — duplicating them would risk the copies
drifting apart.

The redirect_xdg_dirs fixture below is autouse, so EVERY test in the suite
writes its snapshots into a temporary directory rather than the developer's
real one. That is a safety property, not a convenience.
"""

from __future__ import annotations

import io
import json
import tokenize
from pathlib import Path

import pytest

from monlet import state
from monlet.runner import FakeRunner, Result

# A password placeholder. Never a real secret — git history is permanent
# (docs/DECISIONS.md D15).
PLACEHOLDER_PASSWORD = "CHANGEME"

# The source tree the leak tests grep. Shared here because two files need
# it: test_leak.py (KDE strings) and test_leak_capture.py (capture strings).
SRC = Path(__file__).parent.parent / "src" / "monlet"


@pytest.fixture(autouse=True)
def redirect_xdg_dirs(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(tmp_path / "run"))


def a_snapshot(**overrides) -> state.Snapshot:
    """A realistic snapshot: one real output, one leftover virtual one."""
    defaults = dict(
        outputs=[
            state.OutputInfo(
                name="HDMI-A-1",
                enabled=True,
                width=1920,
                height=1080,
                refresh_rate=60,
                mode_name="1920x1080@60",
                x=0,
                y=0,
            ),
            state.OutputInfo(
                name="Virtual-testscreen",
                enabled=True,
                width=1280,
                height=720,
                refresh_rate=60,
                mode_name="1280x720@60",
                x=1920,
                y=0,
            ),
        ],
        pids=[4242],
        wayland_display="wayland-0",
    )
    defaults.update(overrides)
    return state.Snapshot(**defaults)


def joined_calls(fake: FakeRunner) -> list[str]:
    return [" ".join(c) for c in fake.calls]


# --- Leak-test machinery ---------------------------------------------------
#
# Shared by test_leak.py (KDE strings must stay in display/kde_*.py) and
# test_leak_capture.py (websockify/novnc/gstreamer must stay in capture/).
# Both files check "did a real seam-specific string escape into code that
# should be generic", just for a different seam — so the detector lives once,
# here, rather than as two copies that could quietly drift apart.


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


# --- KDE display-backend helpers -----------------------------------------
#
# Shaped from real `kscreen-doctor -j` output measured on the dev machine,
# trimmed to the fields the code actually reads.


def outputs_json(*names: str) -> str:
    """Fake `kscreen-doctor -j` output containing exactly `names`."""
    return json.dumps(
        {
            "outputs": [
                {
                    "name": name,
                    "enabled": True,
                    "currentModeId": "1",
                    "pos": {"x": 0, "y": 0},
                    "modes": [
                        {
                            "id": "1",
                            "name": "1920x1080@60",
                            "refreshRate": 60,
                            "size": {"width": 1920, "height": 1080},
                        }
                    ],
                }
                for name in names
            ]
        }
    )


def runner_returning(*payloads: str) -> FakeRunner:
    """A FakeRunner returning each payload in turn from run()."""
    return FakeRunner(
        results=[
            Result(command=[], returncode=0, stdout=p, stderr="") for p in payloads
        ]
    )


def runner_that_finds_the_output(extra: int = 6) -> FakeRunner:
    """A fake whose kscreen-doctor calls report our virtual output present.

    The first result answers the snapshot's own kscreen-doctor call; the rest
    answer the polling loop and any commands that follow.
    """
    payload = outputs_json("HDMI-A-1", "Virtual-monlet")
    return runner_returning(*[payload] * (1 + extra))


def runner_without_our_output(count: int = 12) -> FakeRunner:
    """A fake where our virtual output never registers — the failure case."""
    return runner_returning(*[outputs_json("HDMI-A-1")] * count)


def backend_with(fake: FakeRunner, **kwargs):
    """A KDE backend wired to a fake runner, with test-friendly timeouts."""
    from monlet.display import kde_wayland

    defaults = dict(port=5905, password=PLACEHOLDER_PASSWORD, timeout=0.5)
    defaults.update(kwargs)
    return kde_wayland.Backend(runner=fake, **defaults)
