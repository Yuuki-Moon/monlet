"""first_light_helpers.py — make_resize_handler: destroy+recreate on rotation.

Spike result (2026-08-10): live kscreen-doctor set_mode() does NOT cause
krfb-virtualmonitor to update its VNC framebuffer size.  Even a fresh VNC
connection after set_mode() reports the old size.  The only working path
is backend.destroy() + backend.create(new_w, new_h) + bridge restart.

Same real-backend + FakeRunner pattern as test_first_light_run.py.
"""

from __future__ import annotations

from conftest import backend_with, runner_that_finds_the_output
from monlet.first_light_helpers import make_resize_handler


class TestMakeResizeHandler:
    def test_no_op_when_resolution_is_unchanged(self, monkeypatch):
        monkeypatch.setenv("XDG_SESSION_TYPE", "wayland")
        fake = runner_that_finds_the_output(extra=20)
        fake.installed = {"krfb-virtualmonitor", "kscreen-doctor"}
        backend = backend_with(fake)
        backend.create(1080, 1920)
        bm = _FakeBridge()
        current_size = {"width": 1080, "height": 1920}
        bridge_ref: list = [bm.start()]

        cb = make_resize_handler(
            backend=backend,
            bridge_module=bm,
            runner=fake,
            bridge_port=6080,
            vnc_port=5905,
            current_size=current_size,
            bridge_ref=bridge_ref,
        )
        reply = cb(1080, 1920, 2.0)
        assert reply == {"ok": True, "bridgePort": 6080}
        assert bm.stop_calls == 0

    def test_destroys_and_recreates_when_resolution_changes(self, monkeypatch):
        monkeypatch.setenv("XDG_SESSION_TYPE", "wayland")
        fake = runner_that_finds_the_output(extra=20)
        fake.installed = {"krfb-virtualmonitor", "kscreen-doctor"}
        backend = backend_with(fake)
        backend.create(1080, 1920)
        bm = _FakeBridge()
        current_size = {"width": 1080, "height": 1920}
        bridge_ref: list = [bm.start()]

        cb = make_resize_handler(
            backend=backend,
            bridge_module=bm,
            runner=fake,
            bridge_port=6080,
            vnc_port=5905,
            current_size=current_size,
            bridge_ref=bridge_ref,
        )
        reply = cb(1920, 1080, 1.0)
        assert reply == {"ok": True, "bridgePort": 6080}
        assert bm.stop_calls == 1
        assert bm.start_calls == 2  # one from setup, one from resize
        assert backend.get_output_name() is not None

    def test_updates_current_size_after_resize(self, monkeypatch):
        monkeypatch.setenv("XDG_SESSION_TYPE", "wayland")
        fake = runner_that_finds_the_output(extra=20)
        fake.installed = {"krfb-virtualmonitor", "kscreen-doctor"}
        backend = backend_with(fake)
        backend.create(1920, 1080)
        bm = _FakeBridge()
        current_size = {"width": 1920, "height": 1080}
        bridge_ref: list = [bm.start()]

        cb = make_resize_handler(
            backend=backend,
            bridge_module=bm,
            runner=fake,
            bridge_port=6080,
            vnc_port=5905,
            current_size=current_size,
            bridge_ref=bridge_ref,
        )
        cb(1280, 720, 1.0)
        assert current_size == {"width": 1280, "height": 720}
        # Same-size follow-up is a no-op.
        cb(1280, 720, 1.0)
        assert bm.stop_calls == 1

    def test_bridge_port_in_reply(self):
        bridge_ref = []
        bm = _FakeBridge()
        bridge_ref.append(bm.start())  # bridge is up
        reply = make_resize_handler(
            backend=_BackendStub(),
            bridge_module=bm,
            runner=_FakeRunnerStub(),
            bridge_port=7842,
            vnc_port=5905,
            current_size={"width": 1920, "height": 1080},
            bridge_ref=bridge_ref,
        )(1080, 1920, 2.0)
        assert reply["bridgePort"] == 7842

    def test_resize_handler_importable(self):
        # The function exists — import already happened above.
        assert callable(make_resize_handler)
        import monlet.first_light_helpers

        assert monlet.first_light_helpers.make_resize_handler is make_resize_handler

    def test_capture_runs_before_destroy_restore_runs_after_create(self, monkeypatch):
        """Bug #2 fix (D38): on rotation, capture the windows that are on
        the virtual monitor BEFORE backend.destroy() — otherwise KWin has
        already moved them to the primary by the time we look — and
        restore them AFTER backend.create() returns — the new output must
        exist before sendClientToScreen can target it.

        This test injects a fake `kde_windows` module into first_light_helpers
        and asserts the ordering via the timeline each fake records.
        """
        import monlet.first_light_helpers as helpers_mod

        # Record capture/restore/destroy/create in one shared timeline so
        # their relative order is provable, not just pairwise.
        events: list = []

        class _FakeKdeWindows:
            def capture_placement(self, runner, output_name):
                events.append(("capture", output_name))
                return ["{abc}"]

            def restore_placement(self, runner, output_name, internal_ids):
                events.append(("restore", output_name, internal_ids))

        # Make first_light_helpers' `from .display import kde_windows` import
        # get the fake by patching the attribute on the already-imported
        # module. The resize handler does that import lazily inside the
        # function body, same pattern as the existing `from . import sizing`.
        monkeypatch.setattr(
            helpers_mod, "kde_windows", _FakeKdeWindows(), raising=False
        )

        class _RecordingBackend(_BackendStub):
            # Start with _output_name already set: the resize handler runs
            # AFTER the initial create-on-connect, so get_output_name()
            # must return "Virtual-monlet" when capture_placement reads it
            # PRE-destroy. _BackendStub only sets it inside create(), so we
            # simulate the "past-initial-create" state here.
            def __init__(self):
                self._output_name = "Virtual-monlet"

            def destroy(self):
                events.append(("destroy",))
                super().destroy()
                return True

            def create(self, w, h):
                events.append(("create", w, h))
                return super().create(w, h)

        bm = _FakeBridge()
        backend = _RecordingBackend()
        cb = make_resize_handler(
            backend=backend,
            bridge_module=bm,
            runner=_FakeRunnerStub(),
            bridge_port=6080,
            vnc_port=5905,
            current_size={"width": 1920, "height": 1080},
            bridge_ref=[bm.start()],
        )

        cb(1080, 1920, 2.0)  # force a rebuild (was 1920x1080, now 1080x1920)

        events_seq = [e[0] for e in events]
        # Strict required order: capture first, then destroy, then create,
        # then restore. Bridge.stop/start are not in this timeline — they
        # belong to a different module we don't control from here.
        assert events_seq == ["capture", "destroy", "create", "restore"]
        # Restore got the internalIds capture returned, not a stale copy.
        assert events[-1] == ("restore", "Virtual-monlet", ["{abc}"])

    def test_race_resize_before_initial_create_returns_error_not_crash(self):
        # Discovered while investigating the iOS rotation failure: bracket
        # access to current_size["width"] on a still-empty dict raised
        # KeyError. The handler must abort cleanly when the initial create
        # has not finished yet (resize raced the connect).
        backend = _BackendStub()
        bm = _FakeBridge()
        bridge_ref = []  # bridge not started yet
        cb = make_resize_handler(
            backend=backend,
            bridge_module=bm,
            runner=_FakeRunnerStub(),
            bridge_port=6080,
            vnc_port=5905,
            current_size={},  # not populated yet — the race
            bridge_ref=bridge_ref,
        )
        reply = cb(800, 1280, 2.0)
        assert reply["ok"] is False
        assert "not yet" in reply["error"]
        # Must not have started/destroyed anything.
        assert bm.stop_calls == 0
        assert backend.get_output_name() is None


# --- fakes ---------------------------------------------------------------


class _FakeBridge:
    def __init__(self):
        self.start_calls = 0
        self.stop_calls = 0
        self._handle = object()

    def start(self, runner=None, *, bridge_port=None, vnc_port=None):
        self.start_calls += 1
        return self._handle

    def stop(self, handle):
        self.stop_calls += 1
        return True


class _BackendStub:
    """Enough of DisplayBackend for the resize handler to call create/destroy."""

    def create(self, width, height):
        self._output_name = "Virtual-monlet"
        return self._output_name

    def destroy(self):
        self._output_name = None
        return True

    def get_output_name(self):
        return getattr(self, "_output_name", None)


class _FakeRunnerStub:
    def which(self, name):
        return "/usr/bin/" + name
