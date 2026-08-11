"""display/kde_windows.py — capture/restore window placement on rotation.

Known bug #2 (docs/ROADMAP.md): when rotation rebuilds the virtual monitor
via destroy()+create() (D36), KWin reassigns every window on the destroyed
output to the primary monitor, forgetting their placement. This module
bridges that gap with one-shot KWin scripts loaded over qdbus6.

Same FakeRunner pattern as test_kde_wayland.py: no real qdbus, KWin, or
journalctl ever runs from a test, per .opencode/skills/display-safety/
SKILL.md rule 3 (generalised from display commands to anything that
touches live system state). Tests assert on (a) the command shape
FakeRunner recorded and (b) the script bodies built by the pure
build_* helpers.
"""

from __future__ import annotations

from monlet.display import kde_windows
from monlet.result import Result
from monlet.runner import FakeRunner


class TestBuildCaptureScript:
    def test_includes_output_name_filter(self):
        body = kde_windows.build_capture_script(
            output_name="Virtual-monlet", tag="cap-deadbeef"
        )
        # Output filter: only windows whose output.name matches ours.
        assert "Virtual-monlet" in body
        # Tag each emitted line with the unique tag parse_internal_ids looks for.
        assert "cap-deadbeef" in body
        # The signature filters for normal+movable windows only — keeps
        # plasmashell panels/desktop out of the captured set (spike v2
        # confirmed moveableAcrossScreens==false on those).
        assert "moveableAcrossScreens" in body
        assert "normalWindow" in body
        # internalId is what we record and later re-find the window by.
        assert "internalId" in body
        # output.name is the join key across the Python and KWin-script sides.
        assert "output" in body and ".name" in body

    def test_quoting_is_js_safe(self):
        # If a malicious/garbage output_name contained a quote, the script
        # must NOT splice it in unsanitized — json.dumps makes a JS literal.
        body = kde_windows.build_capture_script(
            output_name='evil"; inject="PWN', tag="t"
        )
        # The full injected literal is JSON-encoded inside the JS, so a
        # quote can't terminate the string and inject JS.
        assert 'inject="PWN"' not in body


class TestCapturePlacement:
    def test_issues_loadscript_run_unloadscript_journalctl_in_order(self, monkeypatch):
        captured_paths: list = []
        monkeypatch.setattr(kde_windows, "_mktemp_script", _mktemp_to(captured_paths))
        # Make the random production tag deterministic so the fake journal
        # below can carry tagged lines we'll actually parse back.
        monkeypatch.setattr("secrets.token_hex", lambda n: "deadbeef")

        fake = FakeRunner()
        fake.results = [
            Result(command=[], returncode=0, stdout="19\n", stderr=""),
            Result(command=[], returncode=0, stdout="", stderr=""),
            Result(command=[], returncode=0, stdout="true\n", stderr=""),
            Result(
                command=[],
                returncode=0,
                stdout=(
                    "ago 11 00:44:30 host kwin_wayland[1013]: "
                    '{"tag":"monlet-cap-deadbeef","internalId":"{abc}"}\n'
                    "ago 11 00:44:30 host kwin_wayland[1013]: "
                    '{"tag":"monlet-cap-deadbeef","internalId":"{def}"}\n'
                    "ago 11 00:44:29 host kwin_wayland[1013]: "
                    "unrelated line from an earlier script\n"
                ),
                stderr="",
            ),
        ]

        ids = kde_windows.capture_placement(fake, output_name="Virtual-monlet")

        assert ids == ["{abc}", "{def}"]
        # Exactly four external commands, in order:
        assert len(fake.calls) == 4
        # loadScript with a .js path we generated.
        assert fake.calls[0][:4] == [
            "qdbus6",
            "org.kde.KWin",
            "/Scripting",
            "org.kde.kwin.Scripting.loadScript",
        ]
        assert fake.calls[0][4].endswith(".js")
        # Run via /Scripting/Script<id>.
        assert fake.calls[1] == [
            "qdbus6",
            "org.kde.KWin",
            "/Scripting/Script19",
            "org.kde.kwin.Script.run",
        ]
        # Unload by the same path.
        assert fake.calls[2][:4] == [
            "qdbus6",
            "org.kde.KWin",
            "/Scripting",
            "org.kde.kwin.Scripting.unloadScript",
        ]
        assert fake.calls[2][4] == fake.calls[0][4]
        # Journal fetch.
        assert fake.calls[3] == ["journalctl", "--user", "-b", "--no-pager"]
        # The script written to disk matches build_capture_script() with
        # the real production-generated tag (captured at write time — the
        # temp file is unlinked by the time we get here).
        expected = kde_windows.build_capture_script(
            output_name="Virtual-monlet",
            tag=captured_paths[0]["tag"],
        )
        assert captured_paths[0]["text"] == expected

    def test_returns_empty_when_loadscript_fails(self, monkeypatch):
        # qdbus missing or KWin not running: capture must not crash rotation.
        # The contract is "log a warning and degrade to []" so the rotation
        # later still proceeds (with windows left on primary, but no hang).
        monkeypatch.setattr(kde_windows, "_mktemp_script", _mktemp_to([]))
        fake = FakeRunner()
        fake.results = [
            Result(  # loadScript fails
                command=[], returncode=1, stdout="", stderr="kwin not running"
            ),
        ]

        ids = kde_windows.capture_placement(fake, output_name="Virtual-monlet")

        assert ids == []
        # Only the failed loadScript ran — no run/unload/journal fetch.
        assert len(fake.calls) == 1

    def test_returns_empty_when_journalctl_fails(self, monkeypatch):
        # Loaded fine, ran fine, journal unreadable: degrade to [].
        monkeypatch.setattr(kde_windows, "_mktemp_script", _mktemp_to([]))
        fake = FakeRunner()
        fake.results = [
            Result(command=[], returncode=0, stdout="7\n", stderr=""),
            Result(command=[], returncode=0, stdout="", stderr=""),
            Result(command=[], returncode=0, stdout="true\n", stderr=""),
            Result(command=[], returncode=1, stdout="", stderr="no journal"),
        ]

        ids = kde_windows.capture_placement(fake, output_name="Virtual-monlet")

        assert ids == []


class TestRestorePlacement:
    def test_issues_loadscript_run_unloadscript_in_order(self, monkeypatch):
        captured_paths: list = []
        monkeypatch.setattr(kde_windows, "_mktemp_script", _mktemp_to(captured_paths))

        fake = FakeRunner()
        fake.results = [
            Result(command=[], returncode=0, stdout="23\n", stderr=""),
            Result(command=[], returncode=0, stdout="", stderr=""),
            Result(command=[], returncode=0, stdout="true\n", stderr=""),
            Result(command=[], returncode=0, stdout="", stderr=""),
            Result(command=[], returncode=0, stdout="", stderr=""),
        ]

        kde_windows.restore_placement(
            fake,
            output_name="Virtual-monlet",
            internal_ids=["{abc}", "{def}"],
        )

        # Three external commands: loadScript, run, unloadScript. Restore
        # does NOT read the journal back — it only writes into KWin.
        assert len(fake.calls) == 3
        assert fake.calls[1] == [
            "qdbus6",
            "org.kde.KWin",
            "/Scripting/Script23",
            "org.kde.kwin.Script.run",
        ]
        assert fake.calls[2][4] == fake.calls[0][4]

    def test_script_body_names_each_internal_id_and_target_output(self):
        body = kde_windows.build_restore_script(
            output_name="Virtual-monlet",
            internal_ids=["{abc}", "{def}"],
        )
        # Both captured internalIds are present in the script so the
        # restore pass can re-find each window by its stable id.
        assert "{abc}" in body
        assert "{def}" in body
        # Target output's lookup uses screenOrder[].name match.
        assert "Virtual-monlet" in body
        assert "screenOrder" in body
        # sendClientToScreen is the documented method (spike confirmed
        # it exists; signature verification was deferred to live test,
        # see DECISIONS.md D38).
        assert "sendClientToScreen" in body
        # Defends against moving windows ALREADY on the target — no-op
        # guard per D38 ("never depends on a no-op behaviour").
        assert "output.name ===" in body or "output.name==" in body

    def test_continues_when_qdbus_loadscript_fails(self, monkeypatch):
        monkeypatch.setattr(kde_windows, "_mktemp_script", _mktemp_to([]))
        fake = FakeRunner()
        fake.results = [
            Result(command=[], returncode=1, stdout="", stderr="no kwin"),
        ]
        # Must not raise — restore is best-effort.
        kde_windows.restore_placement(
            fake, output_name="Virtual-monlet", internal_ids=["{abc}"]
        )
        # Only the failed loadScript attempt ran.
        assert len(fake.calls) == 1


# --- helpers -------------------------------------------------------------------


def _mktemp_to(captured: list):
    """Returns a fake _mktemp_script that writes the script to a tmp_path
    file, records the (path, tag, text) triple in `captured` for the
    test to assert on, and returns the path.

    The text is captured at write time rather than re-read from the path
    later, because the production code's `_load_run_unload` unlinks the
    file in a finally block once the qdbus calls are done — by the time
    the test gets control back, the real file is gone.
    """
    from pathlib import Path

    def fake(text: str, tag: str = "") -> Path:
        import tempfile

        fd, p = tempfile.mkstemp(suffix=".js", prefix="monlet-test-")
        import os

        os.write(fd, text.encode("utf-8"))
        os.close(fd)
        captured.append({"path": Path(p), "tag": tag, "text": text})
        return Path(p)

    return fake
