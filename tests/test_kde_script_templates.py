"""display/kde_script_templates.py — the pure build_*_script functions.

Split out of test_kde_windows.py purely to keep both files under the
project's 250-line cap, mirroring the source split
(kde_windows.py / kde_script_templates.py).

Every test here calls build_capture_script/build_restore_script directly
and asserts on the returned string — no runner, no I/O, no KWin. These
are the fastest, most reliable tests in this area because there is
nothing external to fake.
"""

from __future__ import annotations

from monlet.display import kde_windows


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

    def test_coerces_internalid_to_string(self):
        """The QUuid gotcha fix (D38 erratum). KWin's `window.internalId`
        is a `QUuid`, not a JS string — JSON.stringify coerces during
        capture (so capture looked fine on its own), but restore's
        indexOf(QUuid) === -1 silently matched nothing. The capture
        script must explicitly call String(w.internalId) so the recorded
        strings are by-construction what restore compares against.

        THIS ASSERTS ON SCRIPT TEXT, not KWin behaviour. FakeRunner
        replays canned strings; a Qt type mismatch inside KWin's JS
        engine is structurally invisible to it. That gap is what let
        the original bug through; pretending the fake catches it would
        repeat the mistake.
        """
        body = kde_windows.build_capture_script(output_name="V", tag="t")
        assert "String(w.internalId)" in body


class TestBuildRestoreScript:
    def test_names_each_internal_id_and_target_output(self):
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

    def test_coerces_internalid_to_string(self):
        """Same QUuid fix as capture's version — see
        TestBuildCaptureScript.test_coerces_internalid_to_string for the
        full explanation and the FakeRunner-can't-catch-this caveat.
        """
        body = kde_windows.build_restore_script(output_name="V", internal_ids=["{abc}"])
        assert "IDS.indexOf(String(w.internalId))" in body
