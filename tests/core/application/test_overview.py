"""Tests for the overview: the tree, its counts, attention and actions."""

import pytest

from photo_darkroom_manager.core.application.overview import Overview
from photo_darkroom_manager.core.domain.darkroom import Darkroom, NoSuchFolder
from photo_darkroom_manager.core.domain.darkroom_path import DARKROOM, darkroom_path
from photo_darkroom_manager.core.domain.folder_view import (
    Action,
    Counts,
    FolderKind,
    FolderView,
)
from photo_darkroom_manager.core.domain.tidy_recipe import TidyRecipe

from .conftest import Areas, write

BATCH = darkroom_path("Camera/2026/2026-10 Walk")


@pytest.fixture
def overview(darkroom: Darkroom) -> Overview:
    return Overview(darkroom, TidyRecipe(darkroom), culling=True, editing=False)


@pytest.fixture
def tree(areas: Areas) -> Areas:
    batch = areas.darkroom / BATCH
    write(batch / "PHOTOS" / "a.jpg")
    write(batch / "PHOTOS" / "a.xmp")
    write(batch / "VIDEOS" / "v.mp4")
    write(batch / "PUBLISH" / "p.jpg")
    write(batch / "notes.txt")
    write(areas.darkroom / "Camera" / "misc" / "x.jpg")
    write(areas.darkroom / "Camera" / "misc" / "deep" / "y.jpg")
    return areas


def test_the_whole_tree_has_a_kind_for_every_folder(
    overview: Overview, tree: Areas
) -> None:
    view = overview.darkroom()
    assert (view.path, view.kind) == (DARKROOM, FolderKind.DARKROOM)
    (device,) = view.children
    assert device.kind is FolderKind.DEVICE
    year, misc = device.children
    assert (year.name, year.kind) == ("2026", FolderKind.YEAR)
    assert (misc.name, misc.kind) == ("misc", FolderKind.UNRECOGNISED)
    (batch,) = year.children
    assert batch.kind is FolderKind.BATCH
    kinds = {c.name: c.kind for c in batch.children}
    assert kinds == {
        "PHOTOS": FolderKind.BUCKET,
        "PUBLISH": FolderKind.PUBLISH,
        "VIDEOS": FolderKind.BUCKET,
    }


def test_counts_are_here_and_in_total(overview: Overview, tree: Areas) -> None:
    batch = overview.folder(BATCH)
    assert batch.here == Counts(other=1, files=1)
    # PUBLISH's export is not in the totals above it.
    assert batch.total == Counts(photos=1, videos=1, sidecars=1, other=1, files=4)
    photos = overview.folder(BATCH / "PHOTOS")
    assert photos.here == Counts(photos=1, sidecars=1, files=2)
    exports = overview.folder(BATCH / "PUBLISH")
    assert exports.here == exports.total == Counts(photos=1, files=1)


def test_an_unrecognised_folder_has_a_name_and_kind_only(
    overview: Overview, tree: Areas
) -> None:
    misc = overview.folder(darkroom_path("Camera/misc"))
    assert misc.kind is FolderKind.UNRECOGNISED
    assert (misc.here, misc.total, misc.children) == (None, None, ())
    assert (misc.untidy_here, misc.untidy_total) == (0, 0)
    assert overview.darkroom().total == Counts(1, 1, 1, 1, 4)


@pytest.mark.parametrize(
    "path", ["", "Camera", "Camera/2026", "Camera/2026/2026-10 Walk"]
)
def test_publish_is_left_out_of_every_total_above_it(
    overview: Overview, tree: Areas, path: str
) -> None:
    before = overview.folder(darkroom_path(path)).total
    write(tree.darkroom / BATCH / "PUBLISH" / "more.jpg")
    write(tree.darkroom / BATCH / "PUBLISH" / "sub" / "deeper.jpg")
    assert overview.folder(darkroom_path(path)).total == before


def test_the_untidy_are_counted_up_the_tree(overview: Overview, tree: Areas) -> None:
    write(tree.darkroom / BATCH / "new.jpg")
    view = overview.darkroom()
    batch = overview.folder(BATCH)
    assert (batch.untidy_here, batch.untidy_total) == (1, 1)
    assert overview.folder(BATCH / "PUBLISH").untidy_total == 0
    assert overview.folder(BATCH / "PHOTOS").untidy_total == 0
    assert (view.untidy_here, view.untidy_total) == (0, 1)


def test_a_tidy_darkroom_has_no_untidy_files(overview: Overview, tree: Areas) -> None:
    assert overview.darkroom().untidy_total == 0


def test_a_part_read_again_replaces_its_old_self(
    overview: Overview, tree: Areas
) -> None:
    before = overview.darkroom()
    write(tree.darkroom / BATCH / "new.jpg")
    after = before.replaced(overview.folder(BATCH))
    assert after == overview.darkroom()
    assert after != before


def test_a_missing_folder_is_refused(overview: Overview, tree: Areas) -> None:
    with pytest.raises(NoSuchFolder) as raised:
        overview.folder(darkroom_path("Camera/2026/gone"))
    assert raised.value.path == darkroom_path("Camera/2026/gone")


def test_an_empty_darkroom_is_a_darkroom_with_nothing_in_it(
    overview: Overview,
) -> None:
    view = overview.darkroom()
    assert (view.children, view.total) == ((), Counts())


def test_actions_are_the_kinds_less_what_is_not_set(
    overview: Overview, tree: Areas
) -> None:
    batch = overview.folder(BATCH)
    assert overview.actions(batch) == batch.kind.actions - {Action.EDIT}
    assert Action.CULL in overview.actions(batch)
    year = overview.folder(darkroom_path("Camera/2026"))
    assert overview.actions(year) == {Action.OPEN}


def test_without_commands_neither_cull_nor_edit_is_offered(
    darkroom: Darkroom, tree: Areas
) -> None:
    bare = Overview(darkroom, TidyRecipe(darkroom))
    actions = bare.actions(bare.folder(BATCH))
    assert not actions & {Action.CULL, Action.EDIT}
    assert Action.TIDY in actions


def test_actions_ask_the_view_not_the_disk(overview: Overview) -> None:
    gone = FolderView.of(
        darkroom_path("Camera/2026/2026-01 Gone"), FolderKind.BATCH, Counts()
    )
    assert Action.RENAME in overview.actions(gone)


def test_a_folder_typed_in_another_case_is_shown_as_spelled_on_disk(
    overview: Overview, tree: Areas
) -> None:
    view = overview.folder(darkroom_path("camera/2026/2026-10 walk"))
    assert view.path.as_posix() == BATCH.as_posix()
