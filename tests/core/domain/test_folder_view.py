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


# Folders that cannot be read.


def _node(path: str, kind: FolderKind, *children: FolderView) -> FolderView:
    return FolderView.of(darkroom_path(path), kind, Counts(), children=children)


def _unknown(path: str, kind: FolderKind, why: str = "no permission") -> FolderView:
    return FolderView.of(darkroom_path(path), kind, None, problem=why)


def _device(name: str, photos: int) -> FolderView:
    return FolderView.of(
        darkroom_path(f"2026/2026-10/{name}"),
        FolderKind.DEVICE,
        Counts(photos, files=photos),
        untidy_here=photos,
    )


def _darkroom(*batches: FolderView) -> FolderView:
    return _node("", FolderKind.DARKROOM, _node("2026", FolderKind.YEAR, *batches))


def _batch(*children: FolderView) -> FolderView:
    return _node("2026/2026-10", FolderKind.BATCH, *children)


def test_sums_are_of_what_is_known_and_say_what_is_not() -> None:
    broken = _unknown("2026/2026-10/B", FolderKind.DEVICE)
    tree = _darkroom(_batch(broken, _device("C", 2)))

    assert (broken.here, broken.total) == (None, None)
    assert tree.total == Counts(2, files=2)
    assert tree.untidy_total == 2
    assert tree.unread == broken.unread
    assert [(u.path.as_posix(), u.reason) for u in tree.unread] == [
        ("2026/2026-10/B", "no permission")
    ]
    (year,) = tree.children
    assert year.problem is None  # only the folder itself has it


def test_swapping_a_folder_keeps_what_the_folders_above_did_not_see() -> None:
    year = _unknown("2026", FolderKind.YEAR)
    tree = _node("", FolderKind.DARKROOM, year)
    part = _unknown("2026", FolderKind.YEAR, "gone to sleep")
    assert tree.replaced(part).unread == part.unread


def test_what_was_known_of_a_folder_stays_and_is_marked() -> None:
    before = _darkroom(_batch(_device("B", 3), _device("C", 2)))
    now = _darkroom(_unknown("2026/2026-10", FolderKind.BATCH))

    tree = now.remembering(before)

    (batch,) = tree.children[0].children
    assert batch.problem == "no permission"
    assert batch.total == Counts(5, files=5)
    assert [c.name for c in batch.children] == ["B", "C"]
    assert [c.problem for c in batch.children] == [None, None]
    assert all(c.unread == batch.unread for c in batch.children)
    assert tree.total == Counts(5, files=5)
    assert tree.untidy_total == 5
    assert tree.unread == batch.unread


def test_remembering_again_changes_nothing() -> None:
    before = _darkroom(_batch(_device("B", 3)))
    now = _darkroom(_unknown("2026/2026-10", FolderKind.BATCH))
    once = now.remembering(before)
    assert once.remembering(before) == once
    assert now.remembering(once) == once
    assert once.remembering(once) is once


def test_a_new_reason_replaces_the_old_one() -> None:
    known = _darkroom(_batch(_device("B", 3)))
    first = _darkroom(_unknown("2026/2026-10", FolderKind.BATCH)).remembering(known)
    later = _darkroom(_unknown("2026/2026-10", FolderKind.BATCH, "asleep"))
    tree = later.remembering(first)
    assert [u.reason for u in tree.unread] == ["asleep"]
    assert tree.total == Counts(3, files=3)


def test_a_folder_never_read_stays_unknown() -> None:
    now = _darkroom(_unknown("2026/2026-10", FolderKind.BATCH))
    assert now.remembering(None) is now
    assert now.remembering(_darkroom()) == now
    assert now.remembering(now) is now


def test_only_what_cannot_be_read_is_taken_from_before() -> None:
    before = _darkroom(_batch(_device("B", 3), _device("C", 2)))
    now = _darkroom(_batch(_unknown("2026/2026-10/B", FolderKind.DEVICE)))

    tree = now.remembering(before)

    assert tree.total == Counts(3, files=3)  # C is gone, not unknown
    (batch,) = tree.children[0].children
    assert [c.name for c in batch.children] == ["B"]


def test_a_folder_that_can_be_read_again_is_not_marked() -> None:
    before = _darkroom(_batch(_device("B", 3)))
    marked = _darkroom(_unknown("2026/2026-10", FolderKind.BATCH)).remembering(before)
    after = _darkroom(_batch(_device("B", 4)))
    assert after.remembering(marked) is after


def test_below_a_folder_that_was_unknown_nothing_new_is_known() -> None:
    known = _darkroom(_batch(_unknown("2026/2026-10/B", FolderKind.DEVICE)))
    now = _darkroom(_unknown("2026/2026-10", FolderKind.BATCH))

    (batch,) = now.remembering(known).children[0].children

    assert batch.unread == (batch.unread[0],)
    assert batch.unread[0].path == darkroom_path("2026/2026-10")
    (device,) = batch.children
    assert (device.total, device.problem) == (None, "no permission")
