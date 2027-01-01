"""Tests for opening: the command rendered, refusals before any start."""

from pathlib import Path

import pytest

from photo_darkroom_manager.core.application.opening import (
    NoAreaFolder,
    NoImageFound,
    NotConfigured,
    Opening,
)
from photo_darkroom_manager.core.domain.archive import Archive
from photo_darkroom_manager.core.domain.command_template import (
    CommandTemplate,
    TemplateBroken,
)
from photo_darkroom_manager.core.domain.darkroom import (
    Darkroom,
    NoSuchFolder,
    NotABatch,
)
from photo_darkroom_manager.core.domain.darkroom_path import (
    DARKROOM,
    darkroom_path,
)
from photo_darkroom_manager.core.domain.settings import AreaUnreachable
from photo_darkroom_manager.core.domain.showroom import Showroom
from photo_darkroom_manager.core.ports.external_apps import AppFailed

from .conftest import Areas, write

BATCH = darkroom_path("Camera/2026/2026-10 Walk")


class FakeApps:
    """An ``ExternalApps`` that records what it is asked."""

    def __init__(self) -> None:
        self.started: list[str] = []
        self.shown: list[Path] = []
        self.fail: AppFailed | None = None

    def start(self, command: str) -> None:
        if self.fail:
            raise self.fail
        self.started.append(command)

    def show_folder(self, path: Path) -> None:
        if self.fail:
            raise self.fail
        self.shown.append(path)


@pytest.fixture
def apps() -> FakeApps:
    return FakeApps()


def _opening(
    darkroom: Darkroom,
    apps: FakeApps,
    cull: str | None = 'cull "{folder}"',
    edit: str | None = 'edit "{folder}"',
) -> Opening:
    return Opening(
        darkroom,
        apps,
        CommandTemplate(cull) if cull is not None else None,
        CommandTemplate(edit) if edit is not None else None,
        Showroom(darkroom.root.parent / "showroom"),
        Archive(darkroom.root.parent / "archive"),
    )


@pytest.fixture
def batch(areas: Areas) -> Path:
    folder = areas.darkroom / BATCH
    folder.mkdir(parents=True)
    return folder


def test_the_file_manager_shows_the_full_path(
    darkroom: Darkroom, apps: FakeApps, batch: Path
) -> None:
    _opening(darkroom, apps).in_file_manager(BATCH)
    assert apps.shown == [batch]
    assert apps.started == []


def test_the_darkroom_itself_can_be_shown(
    darkroom: Darkroom, apps: FakeApps, areas: Areas
) -> None:
    _opening(darkroom, apps).in_file_manager(DARKROOM)
    assert apps.shown == [areas.darkroom]


def test_culling_and_editing_start_their_own_command(
    darkroom: Darkroom, apps: FakeApps, batch: Path
) -> None:
    opening = _opening(darkroom, apps)
    opening.for_culling(BATCH)
    opening.for_editing(BATCH)
    assert apps.started == [f'cull "{batch}"', f'edit "{batch}"']


def test_enabled_follows_the_commands(darkroom: Darkroom, apps: FakeApps) -> None:
    both = _opening(darkroom, apps)
    assert (both.culling_enabled, both.editing_enabled) == (True, True)
    only_edit = _opening(darkroom, apps, cull=None)
    assert (only_edit.culling_enabled, only_edit.editing_enabled) == (False, True)


def test_a_command_not_set_is_refused(
    darkroom: Darkroom, apps: FakeApps, batch: Path
) -> None:
    opening = _opening(darkroom, apps, cull=None, edit=None)
    with pytest.raises(NotConfigured):
        opening.for_culling(BATCH)
    with pytest.raises(NotConfigured):
        opening.for_editing(BATCH)
    assert apps.started == []


def test_the_first_image_is_the_first_by_name_directly_in_the_folder(
    darkroom: Darkroom, apps: FakeApps, batch: Path
) -> None:
    write(batch / "b.jpg")
    write(batch / "a.jpg")
    write(batch / "notes.txt")
    write(batch / "PHOTOS" / "0.jpg")
    opening = _opening(darkroom, apps, cull="view {first_image_in_folder}")
    opening.for_culling(BATCH)
    assert apps.started == [f"view {batch / 'a.jpg'}"]


def test_without_an_image_in_the_folder_the_first_one_in_its_photos_is_used(
    darkroom: Darkroom, apps: FakeApps, batch: Path
) -> None:
    write(batch / "PHOTOS" / "b.jpg")
    write(batch / "PHOTOS" / "a.jpg")
    write(batch / "other" / "0.jpg")
    opening = _opening(darkroom, apps, cull="view {first_image_in_folder}")
    opening.for_culling(BATCH)
    assert apps.started == [f"view {batch / 'PHOTOS' / 'a.jpg'}"]


def test_a_photos_folder_in_another_letter_case_is_found(
    darkroom: Darkroom, apps: FakeApps, batch: Path
) -> None:
    write(batch / "photos" / "a.jpg")
    opening = _opening(darkroom, apps, cull="view {first_image_in_folder}")
    opening.for_culling(BATCH)
    assert apps.started == [f"view {batch / 'photos' / 'a.jpg'}"]


def test_no_image_in_the_folder_or_its_photos_is_refused(
    darkroom: Darkroom, apps: FakeApps, batch: Path
) -> None:
    write(batch / "other" / "a.jpg")
    write(batch / "PHOTOS" / "notes.txt")
    opening = _opening(darkroom, apps, cull="view {first_image_in_folder}")
    with pytest.raises(NoImageFound):
        opening.for_culling(BATCH)
    assert apps.started == []


def test_images_are_not_looked_for_unless_the_template_asks(
    darkroom: Darkroom, apps: FakeApps, batch: Path
) -> None:
    _opening(darkroom, apps).for_culling(BATCH)  # no image in the folder
    assert len(apps.started) == 1


@pytest.mark.parametrize("text", ["   ", "{nope}", "{folder"])
def test_a_broken_template_is_refused_before_any_start(
    darkroom: Darkroom, apps: FakeApps, batch: Path, text: str
) -> None:
    with pytest.raises(TemplateBroken):
        _opening(darkroom, apps, cull=text).for_culling(BATCH)
    assert apps.started == []


def test_a_program_that_fails_is_the_ports_error(
    darkroom: Darkroom, apps: FakeApps, batch: Path
) -> None:
    apps.fail = AppFailed("Command exited with code 7", exit_code=7)
    with pytest.raises(AppFailed) as raised:
        _opening(darkroom, apps).for_editing(BATCH)
    assert raised.value.exit_code == 7
    with pytest.raises(AppFailed):
        _opening(darkroom, apps).in_file_manager(BATCH)


def test_a_removed_folder_is_refused_naming_it(
    darkroom: Darkroom, apps: FakeApps
) -> None:
    opening = _opening(darkroom, apps)
    for open_it in (
        opening.in_file_manager,
        opening.for_culling,
        opening.for_editing,
    ):
        with pytest.raises(NoSuchFolder, match="2026-10 Walk"):
            open_it(BATCH)
    assert (apps.shown, apps.started) == ([], [])


def test_a_folder_typed_in_another_case_opens_as_spelled_on_disk(
    areas: Areas, darkroom: Darkroom, apps: FakeApps
) -> None:
    write(areas.darkroom / BATCH / "a.jpg")
    command = CommandTemplate("app {folder}")
    opening = _opening(darkroom, apps, command.text, command.text)
    typed = darkroom_path("camera/2026/2026-10 walk")
    assert opening.in_file_manager(typed).as_posix() == BATCH.as_posix()
    assert opening.for_culling(typed).as_posix() == BATCH.as_posix()
    assert opening.for_editing(typed).as_posix() == BATCH.as_posix()
    assert str(apps.shown[0]) == str(areas.darkroom / BATCH)
    assert all(str(areas.darkroom / BATCH) in line for line in apps.started)


ALBUM = Path("2026") / "2026-10 Walk"
ARCHIVED = Path("2026") / "2026-10 Walk" / "Camera"


def test_the_album_and_the_archive_folder_are_shown(
    areas: Areas, darkroom: Darkroom, apps: FakeApps
) -> None:
    (areas.showroom / ALBUM).mkdir(parents=True)
    (areas.archive / ARCHIVED).mkdir(parents=True)
    opening = _opening(darkroom, apps)  # the batch need not be in the darkroom
    opening.album_in_file_manager(BATCH)
    opening.archive_folder_in_file_manager(BATCH)
    assert apps.shown == [areas.showroom / ALBUM, areas.archive / ARCHIVED]


def test_folders_in_another_letter_case_are_shown_as_spelled(
    areas: Areas, darkroom: Darkroom, apps: FakeApps
) -> None:
    (areas.showroom / "2026" / "2026-10 WALK").mkdir(parents=True)
    (areas.archive / "2026" / "2026-10 walk" / "camera").mkdir(parents=True)
    opening = _opening(darkroom, apps)
    opening.album_in_file_manager(BATCH)
    opening.archive_folder_in_file_manager(BATCH)
    assert [str(p.relative_to(areas.app.parent)) for p in apps.shown] == [
        str(Path("showroom/2026/2026-10 WALK")),
        str(Path("archive/2026/2026-10 walk/camera")),
    ]


def test_a_folder_that_is_not_there_is_refused_and_not_made(
    areas: Areas, darkroom: Darkroom, apps: FakeApps
) -> None:
    (areas.archive / "2026" / "2026-10 Walk" / "Phone").mkdir(parents=True)
    opening = _opening(darkroom, apps)
    with pytest.raises(NoAreaFolder, match="no album for 2026-10 Walk"):
        opening.album_in_file_manager(BATCH)
    with pytest.raises(NoAreaFolder, match="nothing of Camera's 2026-10 Walk"):
        opening.archive_folder_in_file_manager(BATCH)
    assert list(areas.showroom.iterdir()) == []
    assert not (areas.archive / ARCHIVED).exists()
    assert apps.shown == []


def test_a_file_where_the_folder_should_be_is_refused(
    areas: Areas, darkroom: Darkroom, apps: FakeApps
) -> None:
    write(areas.showroom / ALBUM)
    with pytest.raises(NoAreaFolder, match="a file is where a folder should be"):
        _opening(darkroom, apps).album_in_file_manager(BATCH)
    assert apps.shown == []


def test_an_unreachable_area_is_refused_and_the_other_still_opens(
    areas: Areas, darkroom: Darkroom, apps: FakeApps
) -> None:
    areas.showroom.rmdir()
    (areas.archive / ARCHIVED).mkdir(parents=True)
    opening = _opening(darkroom, apps)
    with pytest.raises(AreaUnreachable, match="showroom is not reachable"):
        opening.album_in_file_manager(BATCH)
    opening.archive_folder_in_file_manager(BATCH)
    assert apps.shown == [areas.archive / ARCHIVED]
    assert not areas.showroom.exists()


def test_only_a_batch_has_an_album(
    darkroom: Darkroom, apps: FakeApps, batch: Path
) -> None:
    with pytest.raises(NotABatch):
        _opening(darkroom, apps).album_in_file_manager(BATCH / "PHOTOS")
    with pytest.raises(NotABatch):
        _opening(darkroom, apps).archive_folder_in_file_manager(DARKROOM)
    assert apps.shown == []
