"""Tests for FileRunLog: one file per run, written as it goes, kept apart."""

from __future__ import annotations

import logging
import threading
from datetime import datetime
from pathlib import Path, PurePath

import pytest

from photo_darkroom_manager.core.adapters.file_run_log import (
    FileRunLog,
    log_file_path,
)

STARTED = datetime(2026, 11, 7, 14, 30, 12)


def _events(log_file: Path) -> list[str]:
    lines = log_file.read_text(encoding="utf-8").splitlines()
    return [line.split("event='")[1].split("'")[0] for line in lines]


def test_a_run_gets_its_own_file_named_after_it(tmp_path: Path) -> None:
    runs = FileRunLog(tmp_path / "runs")
    with runs.start("archive", PurePath("Camera/2026/2026-10 Walk")) as run_log:
        run_log.info("archive started", files=3)
    assert run_log.path is not None
    assert run_log.path.parent == tmp_path / "runs"
    assert run_log.path.name.endswith("_archive_Camera-2026-2026-10-Walk.log")
    line = run_log.path.read_text(encoding="utf-8")
    assert "event='archive started'" in line
    assert "files=3" in line and "level='info'" in line and "timestamp=" in line


def test_each_line_is_in_the_file_while_the_run_goes_on(tmp_path: Path) -> None:
    with FileRunLog(tmp_path).start("tidy", PurePath("b")) as run_log:
        run_log.warning("step_failed", reason="locked")
        assert run_log.path is not None
        assert _events(run_log.path) == ["step_failed"]


def test_the_file_is_closed_also_on_an_error(tmp_path: Path) -> None:
    with (
        pytest.raises(RuntimeError),
        FileRunLog(tmp_path).start("tidy", PurePath("b")) as run_log,
    ):
        raise RuntimeError("boom")
    assert run_log.path is not None
    run_log.path.unlink()  # Windows refuses to remove a file still open


def test_two_runs_in_the_same_second_get_two_files(tmp_path: Path) -> None:
    runs = FileRunLog(tmp_path)
    with (
        runs.start("tidy", PurePath("a")) as first,
        runs.start("tidy", PurePath("a")) as second,
    ):
        first.info("first_step")
        second.info("second_step")
    assert first.path != second.path
    assert first.path is not None and second.path is not None
    assert _events(first.path) == ["first_step"]
    assert _events(second.path) == ["second_step"]


def test_runs_on_two_threads_never_mix(tmp_path: Path) -> None:
    runs = FileRunLog(tmp_path)
    paths: dict[str, Path | None] = {}

    def run(name: str) -> None:
        with runs.start("tidy", PurePath(name)) as run_log:
            for _ in range(50):
                run_log.info(f"{name}_step")
        paths[name] = run_log.path

    threads = [threading.Thread(target=run, args=(n,)) for n in ("a", "b")]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(5)
    for name, path in paths.items():
        assert path is not None
        assert set(_events(path)) == {f"{name}_step"}


def test_the_run_log_stays_out_of_the_app_log(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    with FileRunLog(tmp_path).start("tidy", PurePath("a")) as run_log:
        run_log.info("only_in_the_run_log")
    assert "only_in_the_run_log" not in caplog.text


@pytest.mark.parametrize(
    ("action", "subject", "file"),
    [
        ("scan", "", "2026-11-07_143012_scan.log"),
        (
            "archive",
            "Camera/2026/2026-10 Walk",
            "2026-11-07_143012_archive_Camera-2026-2026-10-Walk.log",
        ),
        ("tidy", 'a: b"c?  d', "2026-11-07_143012_tidy_a-b-c-d.log"),
        ("tidy", "x" * 100, f"2026-11-07_143012_tidy_{'x' * 60}.log"),
        ("tidy", ".", "2026-11-07_143012_tidy.log"),
    ],
)
def test_file_names(tmp_path: Path, action: str, subject: str, file: str) -> None:
    assert log_file_path(tmp_path, STARTED, action, subject) == tmp_path / file


def test_a_taken_name_gets_a_number(tmp_path: Path) -> None:
    log_file_path(tmp_path, STARTED, "tidy", "a").touch()
    second = log_file_path(tmp_path, STARTED, "tidy", "a")
    assert second.name == "2026-11-07_143012_tidy_a_2.log"
