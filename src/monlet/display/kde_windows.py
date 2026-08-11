"""kde_windows — capture/restore window placement across rotation's destroy+create.

Stub for failing-test step. Real implementation lands in the next commit
once the tests below are shown failing. See docs/DECISIONS.md D38 for
the spike result that shapes this module's API.
"""

from __future__ import annotations


def build_capture_script(*, output_name: str, tag: str) -> str:
    raise NotImplementedError


def build_restore_script(*, output_name: str, internal_ids: list[str]) -> str:
    raise NotImplementedError


def capture_placement(runner, output_name: str) -> list[str]:
    raise NotImplementedError


def restore_placement(runner, output_name: str, internal_ids: list[str]) -> None:
    raise NotImplementedError


def _mktemp_script(text: str, tag: str = ""):
    raise NotImplementedError