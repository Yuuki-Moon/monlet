"""Tests for display/kde_outputs.py — finding the virtual output by polling.

WHY POLLING AND NOT A SLEEP: the virtual output takes about a second to
register after the process starts (measured, RESEARCH.md Block C). A fixed
sleep is either a race on a slow machine or wasted time on a fast one.

WHY WE SEARCH AT ALL: the output's real name is NOT what we asked for.
Requesting `--name testscreen` produced an output called `Virtual-testscreen`
(measured). Code that builds the name from the argument is wrong; it must
look at what actually appeared.

Every test uses FakeRunner. Nothing here runs a real display command.
"""

from __future__ import annotations

from conftest import outputs_json, runner_returning
from monlet.display import kde_outputs
from monlet.runner import FakeRunner, Result


class TestListOutputNames:
    def test_reads_every_output_name(self):
        fake = runner_returning(outputs_json("HDMI-A-1", "Virtual-monlet"))

        names = kde_outputs.list_output_names(fake)

        assert names == ["HDMI-A-1", "Virtual-monlet"]

    def test_returns_empty_list_when_the_command_fails(self):
        # A failure here must not crash the caller: it is polled in a loop,
        # and a transient failure should just mean "not yet".
        fake = FakeRunner(
            results=[Result(command=[], returncode=1, stdout="", stderr="boom")]
        )

        assert kde_outputs.list_output_names(fake) == []

    def test_returns_empty_list_on_unparseable_output(self):
        fake = runner_returning("this is not json")

        assert kde_outputs.list_output_names(fake) == []


class TestFindVirtualOutput:
    def test_finds_the_output_by_its_real_prefixed_name(self):
        # Asked for "monlet", KDE creates "Virtual-monlet". Measured.
        fake = runner_returning(outputs_json("HDMI-A-1", "Virtual-monlet"))

        found = kde_outputs.find_virtual_output(fake, "monlet", timeout=1.0)

        assert found == "Virtual-monlet"

    def test_returns_none_when_it_never_appears(self):
        fake = runner_returning(outputs_json("HDMI-A-1"))

        found = kde_outputs.find_virtual_output(fake, "monlet", timeout=0.2)

        assert found is None

    def test_keeps_polling_until_the_output_shows_up(self):
        # The real case: it is absent for the first second or so, then
        # appears. Two empty answers, then a good one.
        fake = runner_returning(
            outputs_json("HDMI-A-1"),
            outputs_json("HDMI-A-1"),
            outputs_json("HDMI-A-1", "Virtual-monlet"),
        )

        found = kde_outputs.find_virtual_output(fake, "monlet", timeout=2.0)

        assert found == "Virtual-monlet"
        assert len(fake.calls) == 3

    def test_does_not_match_a_different_virtual_output(self):
        # Another tool's virtual monitor must never be mistaken for ours —
        # we would end up resizing or destroying something we do not own.
        fake = runner_returning(outputs_json("HDMI-A-1", "Virtual-someoneelse"))

        found = kde_outputs.find_virtual_output(fake, "monlet", timeout=0.2)

        assert found is None

    def test_does_not_match_a_real_output_with_a_similar_name(self):
        fake = runner_returning(outputs_json("monlet"))

        found = kde_outputs.find_virtual_output(fake, "monlet", timeout=0.2)

        assert found is None

    def test_uses_the_read_only_json_form_of_the_command(self):
        # `-j` alone, never `-o -j`: the latter prints valid JSON followed by
        # ANSI-coloured text, which breaks json.loads(). Measured directly;
        # the same trap already corrected in BRIEF §5.3 for state.py.
        fake = runner_returning(outputs_json("Virtual-monlet"))

        kde_outputs.find_virtual_output(fake, "monlet", timeout=1.0)

        assert fake.calls[0] == ["kscreen-doctor", "-j"]

    def test_passes_the_environment_through(self):
        # Needs WAYLAND_DISPLAY to reach the compositor, same as everything
        # else that talks to it. See D18.
        fake = runner_returning(outputs_json("Virtual-monlet"))

        kde_outputs.find_virtual_output(
            fake, "monlet", timeout=1.0, env={"WAYLAND_DISPLAY": "wayland-0"}
        )

        assert fake.envs[0] == {"WAYLAND_DISPLAY": "wayland-0"}


class TestWaitUntilGone:
    def test_returns_true_once_the_output_disappears(self):
        fake = runner_returning(
            outputs_json("HDMI-A-1", "Virtual-monlet"),
            outputs_json("HDMI-A-1"),
        )

        assert kde_outputs.wait_until_gone(fake, "Virtual-monlet", timeout=2.0) is True

    def test_returns_true_immediately_when_it_was_never_there(self):
        # Teardown runs on the error path too, where it may already be gone.
        fake = runner_returning(outputs_json("HDMI-A-1"))

        assert kde_outputs.wait_until_gone(fake, "Virtual-monlet", timeout=1.0) is True

    def test_returns_false_when_it_lingers(self):
        fake = runner_returning(*[outputs_json("HDMI-A-1", "Virtual-monlet")] * 10)

        assert kde_outputs.wait_until_gone(fake, "Virtual-monlet", timeout=0.2) is False
