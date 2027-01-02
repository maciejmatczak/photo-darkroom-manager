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

WALK = darkroom_path("2026/2026-10 Walk")
CAMERA = darkroom_path("2026/2026-10 Walk/Camera")


@pytest.fixture
def overview(darkroom: Darkroom) -> Overview:
    return Overview(darkroom, TidyRecipe(darkroom), culling=True, editing=False)


@pytest.fixture
def tree(areas: Areas) -> Areas:
    camera = areas.darkroom / CAMERA
    write(camera / "PHOTOS" / "a.jpg")
    write(camera / "PHOTOS" / "a.xmp")
    write(camera / "VIDEOS" / "v.mp4")
    write(camera / "PUBLISH" / "p.jpg")
    write(camera / "notes.txt")
    write(areas.darkroom / "misc" / "x.jpg")
    write(areas.darkroom / "misc" / "deep" / "y.jpg")
    return areas


def test_the_whole_tree_has_a_kind_for_every_folder(
    overview: Overview, tree: Areas
) -> None:
    view = overview.folder(DARKROOM)
    assert (view.path, view.kind) == (DARKROOM, FolderKind.DARKROOM)
    year, misc = view.children
    assert (year.name, year.kind) == ("2026", FolderKind.YEAR)
    assert (misc.name, misc.kind) == ("misc", FolderKind.UNRECOGNISED)
    (walk,) = year.children
    assert walk.kind is FolderKind.BATCH
    (camera,) = walk.children
    assert camera.kind is FolderKind.DEVICE
    kinds = {c.name: c.kind for c in camera.children}
    assert kinds == {
        "PHOTOS": FolderKind.BUCKET,
        "PUBLISH": FolderKind.PUBLISH,
        "VIDEOS": FolderKind.BUCKET,
    }


def test_counts_are_here_and_in_total(overview: Overview, tree: Areas) -> None:
    camera = overview.folder(CAMERA)
    assert camera.here == Counts(other=1, files=1)
    # PUBLISH's export is not in the totals above it.
    assert camera.total == Counts(photos=1, videos=1, sidecars=1, other=1, files=4)
    photos = overview.folder(CAMERA / "PHOTOS")
    assert photos.here == Counts(photos=1, sidecars=1, files=2)
    exports = overview.folder(CAMERA / "PUBLISH")
    assert exports.here == exports.total == Counts(photos=1, files=1)


def test_an_unrecognised_folder_has_a_name_and_kind_only(
    overview: Overview, tree: Areas
) -> None:
    misc = overview.folder(darkroom_path("misc"))
    assert misc.kind is FolderKind.UNRECOGNISED
    assert (misc.here, misc.total, misc.children) == (None, None, ())
    assert (misc.untidy_here, misc.untidy_total) == (0, 0)
    assert overview.folder(DARKROOM).total == Counts(1, 1, 1, 1, 4)


@pytest.mark.parametrize(
    "path", ["", "2026", "2026/2026-10 Walk", "2026/2026-10 Walk/Camera"]
)
def test_publish_is_left_out_of_every_total_above_it(
    overview: Overview, tree: Areas, path: str
) -> None:
    before = overview.folder(darkroom_path(path)).total
    write(tree.darkroom / CAMERA / "PUBLISH" / "more.jpg")
    write(tree.darkroom / CAMERA / "PUBLISH" / "sub" / "deeper.jpg")
    assert overview.folder(darkroom_path(path)).total == before


def test_the_untidy_are_counted_up_the_tree(overview: Overview, tree: Areas) -> None:
    write(tree.darkroom / CAMERA / "new.jpg")
    view = overview.folder(DARKROOM)
    camera = overview.folder(CAMERA)
    assert (camera.untidy_here, camera.untidy_total) == (1, 1)
    assert overview.folder(CAMERA / "PUBLISH").untidy_total == 0
    assert overview.folder(CAMERA / "PHOTOS").untidy_total == 0
    assert (view.untidy_here, view.untidy_total) == (0, 1)


def test_a_tidy_darkroom_has_no_untidy_files(overview: Overview, tree: Areas) -> None:
    assert overview.folder(DARKROOM).untidy_total == 0


def test_a_part_read_again_replaces_its_old_self(
    overview: Overview, tree: Areas
) -> None:
    before = overview.folder(DARKROOM)
    write(tree.darkroom / CAMERA / "new.jpg")
    after = before.replaced(overview.folder(CAMERA))
    assert after == overview.folder(DARKROOM)
    assert after != before


def test_a_missing_folder_is_refused(overview: Overview, tree: Areas) -> None:
    with pytest.raises(NoSuchFolder) as raised:
        overview.folder(darkroom_path("2026/gone"))
    assert raised.value.path == darkroom_path("2026/gone")


def test_an_empty_darkroom_is_a_darkroom_with_nothing_in_it(
    overview: Overview,
) -> None:
    view = overview.folder(DARKROOM)
    assert (view.children, view.total) == ((), Counts())


def test_actions_are_the_kinds_less_what_is_not_set(
    overview: Overview, tree: Areas
) -> None:
    camera = overview.folder(CAMERA)
    assert overview.actions(camera) == camera.kind.actions - {Action.EDIT}
    assert Action.CULL in overview.actions(camera)
    year = overview.folder(darkroom_path("2026"))
    assert overview.actions(year) == {Action.OPEN}
    assert overview.actions(overview.folder(WALK)) == {
        Action.OPEN,
        Action.RENAME,
        Action.ADD_DEVICE,
        Action.TIDY,
        Action.PUBLISH,
        Action.ARCHIVE,
    }


def test_without_commands_neither_cull_nor_edit_is_offered(
    darkroom: Darkroom, tree: Areas
) -> None:
    bare = Overview(darkroom, TidyRecipe(darkroom))
    actions = bare.actions(bare.folder(CAMERA))
    assert not actions & {Action.CULL, Action.EDIT}
    assert Action.TIDY in actions


def test_actions_ask_the_view_not_the_disk(overview: Overview) -> None:
    gone = FolderView.of(darkroom_path("2026/2026-01 Gone"), FolderKind.BATCH, Counts())
    assert Action.RENAME in overview.actions(gone)


def test_a_folder_typed_in_another_case_is_shown_as_spelled_on_disk(
    overview: Overview, tree: Areas
) -> None:
    view = overview.folder(darkroom_path("2026/2026-10 walk/camera"))
    assert view.path.as_posix() == CAMERA.as_posix()


def test_files_directly_in_a_batch_are_counted_but_not_untidy(
    overview: Overview, tree: Areas
) -> None:
    write(tree.darkroom / WALK / "loose.jpg")
    walk = overview.folder(WALK)
    assert walk.here == Counts(photos=1, files=1)
    assert walk.total is not None and walk.total.photos == 2
    assert walk.untidy_total == 0


def test_files_waiting_to_be_published_are_counted_up_the_tree(
    overview: Overview, tree: Areas
) -> None:
    write(tree.darkroom / CAMERA / "PUBLISH" / "sub" / "deeper.jpg")
    batch = darkroom_path("2026/2026-10 Walk")
    write(tree.darkroom / batch / "PUBLISH" / "misplaced.jpg")
    paths = [
        CAMERA / "PUBLISH",
        CAMERA,
        batch,
        darkroom_path("2026"),
        darkroom_path(""),
    ]
    views = [overview.folder(p) for p in paths]
    assert [view.to_publish for view in views] == [1] * 5
    assert overview.folder(batch / "PUBLISH").to_publish == 0
    assert overview.folder(CAMERA / "PUBLISH" / "sub").to_publish == 0
