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
        (FolderKind.DARKROOM, Action.NEW_BATCH, True),
        (FolderKind.BATCH, Action.NEW_BATCH, False),
        (FolderKind.BATCH, Action.RENAME, True),
        (FolderKind.BATCH, Action.ADD_DEVICE, True),
        (FolderKind.DEVICE, Action.ADD_DEVICE, False),
        (FolderKind.BATCH, Action.TIDY, True),
        (FolderKind.BATCH, Action.ARCHIVE, True),
        (FolderKind.BATCH, Action.CULL, False),
        (FolderKind.DEVICE, Action.PUBLISH, True),
        (FolderKind.DEVICE, Action.ARCHIVE, True),
        (FolderKind.DEVICE, Action.RENAME, False),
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
    device = FolderView.of(
        darkroom_path("2026/2026-10/C"),
        FolderKind.DEVICE,
        Counts(1, 1, 0, 1, 3),
        children=(_leaf("2026/2026-10/C/a", 2), _leaf("2026/2026-10/C/b", 3)),
    )
    odd = FolderView.of(
        darkroom_path("2026/2026-10/PHOTOS"), FolderKind.UNRECOGNISED, None
    )
    return FolderView.of(
        darkroom_path("2026/2026-10"),
        FolderKind.BATCH,
        Counts(),
        children=(device, odd),
    )


def test_totals_add_up_and_skip_unrecognised_folders() -> None:
    tree = _tree()
    assert tree.total == Counts(6, 1, 0, 1, 8)
    assert tree.children[1].total is None
    assert tree.untidy_total == 0


def test_the_untidy_add_up_the_tree() -> None:
    device = FolderView.of(
        darkroom_path("2026/2026-10/C"),
        FolderKind.DEVICE,
        Counts(2, files=2),
        untidy_here=2,
        children=(
            _leaf("2026/2026-10/C/a", 3, untidy_here=3),
            _leaf("2026/2026-10/C/b", 4, untidy_here=4),
        ),
    )
    batch = FolderView.of(
        darkroom_path("2026/2026-10"), FolderKind.BATCH, Counts(), children=(device,)
    )
    assert (device.untidy_here, device.untidy_total) == (2, 9)
    assert (batch.untidy_here, batch.untidy_total) == (0, 9)
    after = batch.replaced(_leaf("2026/2026-10/C/a", 1, untidy_here=1))
    assert (after.untidy_total, after.children[0].untidy_total) == (7, 7)
    assert after.children[0].untidy_here == 2


def test_a_replaced_part_updates_the_sums_above_it() -> None:
    tree = _tree().replaced(_leaf("2026/2026-10/C/a", 10, untidy_here=10))
    assert tree.total == Counts(14, 1, 0, 1, 16)
    assert (tree.untidy_here, tree.untidy_total) == (0, 10)
    assert tree.children[0].untidy_total == 10


def test_a_new_folder_is_added_under_its_parent() -> None:
    tree = _tree().replaced(_leaf("2026/2026-10/C/aa", 1))
    names = [c.name for c in tree.children[0].children]
    assert names == ["a", "aa", "b"]
    assert tree.total == Counts(7, 1, 0, 1, 9)


def test_a_part_outside_the_tree_is_refused() -> None:
    with pytest.raises(KeyError):
        _tree().replaced(_leaf("2025/x/y", 1))


@pytest.mark.parametrize(
    "path",
    ["2026/2026-10/C/PUBLISH", "2026/2026-10/C/publish"],
    ids=["PUBLISH", "publish"],
)
def test_publish_adds_nothing_to_the_totals_above_it(path: str) -> None:
    exports = FolderView.of(
        darkroom_path(path), FolderKind.PUBLISH, Counts(2, 1, 1, 1, 5)
    )
    device = FolderView.of(
        darkroom_path("2026/2026-10/C"),
        FolderKind.DEVICE,
        Counts(1, files=1),
        children=(exports,),
    )
    batch = FolderView.of(
        darkroom_path("2026/2026-10"), FolderKind.BATCH, Counts(), children=(device,)
    )
    assert exports.total == Counts(2, 1, 1, 1, 5)
    assert device.total == batch.total == Counts(1, files=1)
    assert batch.replaced(exports).total == batch.total


def _of(
    path: str, kind: FolderKind, files: int = 0, *children: FolderView
) -> FolderView:
    here = None if kind is FolderKind.UNRECOGNISED else Counts(files=files)
    return FolderView.of(darkroom_path(path), kind, here, children=children)


def test_files_waiting_to_be_published_add_up_the_tree() -> None:
    inside = _of("2026/B/C/PUBLISH/sub", FolderKind.SUBFOLDER, 7)
    publish = _of("2026/B/C/PUBLISH", FolderKind.PUBLISH, 3, inside)
    camera = _of("2026/B/C", FolderKind.DEVICE, 5, publish)
    phone = _of(
        "2026/B/P",
        FolderKind.DEVICE,
        0,
        _of("2026/B/P/PUBLISH", FolderKind.PUBLISH, 2),
    )
    odd = _of("2026/B/PUBLISH", FolderKind.UNRECOGNISED)
    batch = _of("2026/B", FolderKind.BATCH, 4, camera, phone, odd)
    year = _of("2026", FolderKind.YEAR, 0, batch)

    assert (inside.to_publish, publish.to_publish, odd.to_publish) == (0, 3, 0)
    assert (camera.to_publish, phone.to_publish) == (3, 2)
    assert (batch.to_publish, year.to_publish) == (5, 5)
    again = year.replaced(_of("2026/B/C/PUBLISH", FolderKind.PUBLISH, 10))
    assert again.to_publish == 12


def test_a_cut_keeps_the_sums_and_how_many_are_below() -> None:
    tree = _tree()

    alone = tree.cut(0)
    one_level = tree.cut(1)

    assert (alone.children, alone.child_count) == ((), 2)
    assert (alone.total, alone.untidy_total) == (tree.total, tree.untidy_total)
    assert [c.name for c in one_level.children] == ["C", "PHOTOS"]
    assert [(c.children, c.child_count) for c in one_level.children] == [
        ((), 2),
        ((), 0),
    ]
    assert one_level.children[0].total == tree.children[0].total
    assert tree.cut(9) == tree
