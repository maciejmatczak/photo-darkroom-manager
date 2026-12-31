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


def _leaf(path: str, photos: int, *, untidy: bool = False) -> FolderView:
    return FolderView.of(
        darkroom_path(path), FolderKind.SUBFOLDER, Counts(photos), untidy=untidy
    )


def _tree() -> FolderView:
    batch = FolderView.of(
        darkroom_path("C/2026/2026-10"),
        FolderKind.BATCH,
        Counts(1, 1, 1),
        children=(_leaf("C/2026/2026-10/a", 2), _leaf("C/2026/2026-10/b", 3)),
    )
    odd = FolderView.of(darkroom_path("C/2026/odd"), FolderKind.UNRECOGNISED, None)
    return FolderView.of(
        darkroom_path("C/2026"), FolderKind.YEAR, Counts(), children=(batch, odd)
    )


def test_totals_add_up_and_skip_unrecognised_folders() -> None:
    tree = _tree()
    assert tree.total == Counts(6, 1, 1)
    assert tree.children[1].total is None
    assert not tree.needs_attention


def test_a_replaced_part_updates_the_sums_above_it() -> None:
    tree = _tree().replaced(_leaf("C/2026/2026-10/a", 10, untidy=True))
    assert tree.total == Counts(14, 1, 1)
    assert tree.needs_attention
    assert not tree.untidy
    assert tree.children[0].needs_attention


def test_a_new_folder_is_added_under_its_parent() -> None:
    tree = _tree().replaced(_leaf("C/2026/2026-10/aa", 1))
    names = [c.name for c in tree.children[0].children]
    assert names == ["a", "aa", "b"]
    assert tree.total == Counts(7, 1, 1)


def test_a_part_outside_the_tree_is_refused() -> None:
    with pytest.raises(KeyError):
        _tree().replaced(_leaf("C/2025/x/y", 1))
