"""Tests for the shared run vocabulary, refusals and one run at a time."""

from pathlib import Path

import pytest

from photo_darkroom_manager.core.domain.batch import InvalidName
from photo_darkroom_manager.core.domain.command_template import TemplateBroken
from photo_darkroom_manager.core.domain.darkroom import NameTaken, NotABatch
from photo_darkroom_manager.core.domain.darkroom_path import DARKROOM, darkroom_path
from photo_darkroom_manager.core.domain.refusal import Refusal
from photo_darkroom_manager.core.domain.runs import (
    PlanChanged,
    RunInProgress,
    StopOrSkip,
    StopSkipOrReplace,
    exclusive,
)
from photo_darkroom_manager.core.domain.settings import (
    AreasOverlap,
    AreaUnreachable,
    NotReady,
)
from photo_darkroom_manager.core.filesystem.run_lock import LockHeld, RunLock


def test_only_publish_choices_can_replace() -> None:
    assert {c.name for c in StopOrSkip} == {"STOP", "SKIP"}
    assert StopSkipOrReplace.REPLACE.name == "REPLACE"


def test_plan_changed_names_the_folder() -> None:
    error = PlanChanged(darkroom_path("2026/2026-10"))
    assert "2026/2026-10" in str(error)


def test_a_second_run_is_refused_naming_the_first(tmp_path: Path) -> None:
    lock = RunLock(tmp_path)
    with (
        exclusive(lock, "archive"),
        pytest.raises(RunInProgress) as refused,
        exclusive(lock, "tidy"),
    ):
        pass
    assert isinstance(refused.value, Refusal)
    assert refused.value.action == "archive"
    assert "archive is already running" in str(refused.value)


def test_the_lock_is_free_after_the_run(tmp_path: Path) -> None:
    lock = RunLock(tmp_path)
    with exclusive(lock, "tidy"):
        pass
    with exclusive(lock, "publish"):
        pass


def test_an_error_inside_the_run_passes_through_and_frees_the_lock(
    tmp_path: Path,
) -> None:
    lock = RunLock(tmp_path)
    with pytest.raises(LockHeld), exclusive(lock, "tidy"):
        raise LockHeld("nested", None)
    with exclusive(lock, "tidy"):
        pass


@pytest.mark.parametrize(
    "refusal",
    [
        NotABatch(DARKROOM, "x"),
        NameTaken(DARKROOM, DARKROOM),
        InvalidName("date", "x"),
        PlanChanged(DARKROOM),
        AreasOverlap({}),
        AreaUnreachable("archive", Path("x")),
        NotReady({}),
        TemplateBroken("x"),
        RunInProgress(None, None),
    ],
)
def test_every_domain_refusal_is_a_refusal(refusal: Exception) -> None:
    assert isinstance(refusal, Refusal)
