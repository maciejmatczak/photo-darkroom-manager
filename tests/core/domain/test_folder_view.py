"""Tests for the folder view: what kinds allow, and how sums add up."""

import pytest

from photo_darkroom_manager.core.domain.darkroom_path import darkroom_path
from photo_darkroom_manager.core.domain.folder_view import (
    Action,
    Counts,
    FolderKind,
    FolderView,
)


@pytest.mark.parametrize(
    ("kind", "action", "allowed"),
    [
        (FolderKind.BATCH, Action.PUBLISH, True),
        (FolderKind.BATCH, Action.NEW_BATCH, False),
        (FolderKind.DEVICE, Action.NEW_BATCH, True),
        (FolderKind.BUCKET, Action.TIDY, True),
        (FolderKind.SUBFOLDER, Action.RENAME, False),
        (FolderKind.UNRECOGNISED, Action.OPEN, True),
        (FolderKind.UNRECOGNISED, Action.TIDY, False),
    ],
)
def test_a_kind_says_what_it_allows(
    kind: FolderKind, action: Action, allowed: bool
) -> None:
    assert kind.allows(action) is allowed
    assert (action in kind.actions) is allowed


def test_every_folder_can_be_opened() -> None:
    assert all(kind.allows(Action.OPEN) for kind in FolderKind)


def _leaf(path: str, photos: int, *, untidy_here: int = 0) -> FolderView:
    return FolderView.of(
        darkroom_path(path),
        FolderKind.SUBFOLDER,
        Counts(photos, files=photos),
        untidy_here=untidy_here,
    )


def _tree() -> FolderView:
    batch = FolderView.of(
        darkroom_path("C/2026/2026-10"),
        FolderKind.BATCH,
        Counts(1, 1, 0, 1, 3),
        children=(_leaf("C/2026/2026-10/a", 2), _leaf("C/2026/2026-10/b", 3)),
    )
    odd = FolderView.of(darkroom_path("C/2026/odd"), FolderKind.UNRECOGNISED, None)
    return FolderView.of(
        darkroom_path("C/2026"), FolderKind.YEAR, Counts(), children=(batch, odd)
    )


def test_totals_add_up_and_skip_unrecognised_folders() -> None:
    tree = _tree()
    assert tree.total == Counts(6, 1, 0, 1, 8)
    assert tree.children[1].total is None
    assert tree.untidy_total == 0


def test_the_untidy_add_up_the_tree() -> None:
    batch = FolderView.of(
        darkroom_path("C/2026/2026-10"),
        FolderKind.BATCH,
        Counts(2, files=2),
        untidy_here=2,
        children=(
            _leaf("C/2026/2026-10/a", 3, untidy_here=3),
            _leaf("C/2026/2026-10/b", 4, untidy_here=4),
        ),
    )
    year = FolderView.of(
        darkroom_path("C/2026"), FolderKind.YEAR, Counts(), children=(batch,)
    )
    assert (batch.untidy_here, batch.untidy_total) == (2, 9)
    assert (year.untidy_here, year.untidy_total) == (0, 9)
    after = year.replaced(_leaf("C/2026/2026-10/a", 1, untidy_here=1))
    assert (after.untidy_total, after.children[0].untidy_total) == (7, 7)
    assert after.children[0].untidy_here == 2


def test_a_replaced_part_updates_the_sums_above_it() -> None:
    tree = _tree().replaced(_leaf("C/2026/2026-10/a", 10, untidy_here=10))
    assert tree.total == Counts(14, 1, 0, 1, 16)
    assert (tree.untidy_here, tree.untidy_total) == (0, 10)
    assert tree.children[0].untidy_total == 10


def test_a_new_folder_is_added_under_its_parent() -> None:
    tree = _tree().replaced(_leaf("C/2026/2026-10/aa", 1))
    names = [c.name for c in tree.children[0].children]
    assert names == ["a", "aa", "b"]
    assert tree.total == Counts(7, 1, 0, 1, 9)


def test_a_part_outside_the_tree_is_refused() -> None:
    with pytest.raises(KeyError):
        _tree().replaced(_leaf("C/2025/x/y", 1))


@pytest.mark.parametrize(
    "path", ["C/2026/b/PUBLISH", "C/2026/b/publish"], ids=["PUBLISH", "publish"]
)
def test_publish_adds_nothing_to_the_totals_above_it(path: str) -> None:
    exports = FolderView.of(
        darkroom_path(path), FolderKind.PUBLISH, Counts(2, 1, 1, 1, 5)
    )
    batch = FolderView.of(
        darkroom_path("C/2026/b"),
        FolderKind.BATCH,
        Counts(1, files=1),
        children=(exports,),
    )
    year = FolderView.of(
        darkroom_path("C/2026"), FolderKind.YEAR, Counts(), children=(batch,)
    )
    assert exports.total == Counts(2, 1, 1, 1, 5)
    assert batch.total == year.total == Counts(1, files=1)
    assert year.replaced(exports).total == year.total
