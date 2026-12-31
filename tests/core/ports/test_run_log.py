"""Tests for the run logger every run is handed."""

from __future__ import annotations

from pathlib import Path

from photo_darkroom_manager.core.ports.run_log import RunLogger


def test_lines_go_to_the_logger_with_their_fields(lines) -> None:
    run_log = RunLogger(lines, Path("run.log"))
    run_log.info("tidy started", photos=3)
    run_log.warning("step_failed", reason="locked")
    assert lines.lines == [
        ("info", "tidy started", {"photos": 3}),
        ("warning", "step_failed", {"reason": "locked"}),
    ]
    assert run_log.path == Path("run.log")


def test_a_run_logger_need_not_have_a_file(lines) -> None:
    assert RunLogger(lines).path is None
