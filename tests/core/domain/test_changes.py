"""Tests for changes as values: their names and the answers they take."""

import pytest

from photo_darkroom_manager.core.domain.batch import BatchDate, NameChange
from photo_darkroom_manager.core.domain.changes import (
    AddDevices,
    AnswerNotAllowed,
    Archive,
    Change,
    NewBatch,
    Publish,
    Rename,
    Tidy,
    require_allowed,
)
from photo_darkroom_manager.core.domain.darkroom_path import darkroom_path
from photo_darkroom_manager.core.domain.refusal import Refusal
from photo_darkroom_manager.core.domain.runs import OnClash

BATCH = darkroom_path("2026/2026-10 Walk")
TIDY, PUBLISH, ARCHIVE = Tidy(BATCH), Publish(BATCH), Archive(BATCH)
RENAME = Rename(BATCH, NameChange(title="Hike"))
NEW = NewBatch(("Camera",), BatchDate(2026, 10))
ADD = AddDevices(BATCH, ("Phone",))


@pytest.mark.parametrize(
    ("change", "kind", "action", "answers"),
    [
        (TIDY, "tidy", "tidy", "stop skip"),
        (PUBLISH, "publish", "publish", "stop skip replace"),
        (ARCHIVE, "archive", "archive", "stop skip"),
        (RENAME, "rename", "rename", "stop"),
        (NEW, "new_batch", "new_batch", "stop"),
        # The run lock and the run logs know adding devices as a new batch.
        (ADD, "add_devices", "new_batch", "stop"),
    ],
)
def test_what_each_change_is_called_and_which_answers_it_takes(
    change: Change, kind: str, action: str, answers: str
) -> None:
    assert (change.kind, change.action) == (kind, action)
    allowed = {OnClash(value) for value in answers.split()}
    assert change.allows == allowed
    for answer in OnClash:
        if answer in allowed:
            require_allowed(change, answer)
        else:
            with pytest.raises(AnswerNotAllowed, match=answer.value) as refused:
                require_allowed(change, answer)
            assert isinstance(refused.value, Refusal)


@pytest.mark.parametrize(
    ("change", "file_by_file"),
    [
        (Tidy(BATCH), True),
        (Publish(BATCH), True),
        (Archive(BATCH), True),
        (Rename(BATCH, NameChange(None, "Hike")), False),
        (NewBatch(None, BatchDate.parse("2026-10")), False),
        (AddDevices(BATCH, ("Phone",)), False),
    ],
)
def test_which_changes_move_files_one_by_one(
    change: Change, file_by_file: bool
) -> None:
    assert change.file_by_file is file_by_file


def test_changes_are_values() -> None:
    assert Tidy(BATCH) == TIDY
    assert hash(Tidy(BATCH)) == hash(TIDY)
    assert Publish(BATCH) != TIDY
