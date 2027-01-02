"""Tests for opening: the command rendered, refusals before any start."""

from pathlib import Path

import pytest

from photo_darkroom_manager.core.application.opening import (
    NoAreaFolder,
    NoImageFound,
    NoSuchFile,
    NotConfigured,
    Opening,
    OpenWhat,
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
    NotADeviceFolder,
)
from photo_darkroom_manager.core.domain.darkroom_path import (
    DARKROOM,
    darkroom_path,
)
from photo_darkroom_manager.core.domain.settings import AreaUnreachable
from photo_darkroom_manager.core.domain.showroom import Showroom
from photo_darkroom_manager.core.ports.external_apps import AppFailed

from .conftest import Areas, write

CAMERA = darkroom_path("2026/2026-10 Walk/Camera")


class FakeApps:
    """An ``ExternalApps`` that records what it is asked."""

    def __init__(self) -> None:
        self.started: list[str] = []
        self.shown: list[Path] = []
        self.viewed: list[Path] = []
        self.marked: list[Path] = []
        self.fail: AppFailed | None = None

    def start(self, command: str) -> None:
        if self.fail:
            raise self.fail
        self.started.append(command)

    def show_folder(self, path: Path) -> None:
        if self.fail:
            raise self.fail
        self.shown.append(path)

    def show_file(self, path: Path) -> None:
        if self.fail:
            raise self.fail
        self.marked.append(path)

    def view_file(self, path: Path) -> None:
        if self.fail:
            raise self.fail
        self.viewed.append(path)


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
def camera(areas: Areas) -> Path:
    folder = areas.darkroom / CAMERA
    folder.mkdir(parents=True)
    return folder


def test_the_file_manager_shows_the_full_path(
    darkroom: Darkroom, apps: FakeApps, camera: Path
) -> None:
    _opening(darkroom, apps).in_file_manager(CAMERA)
    assert apps.shown == [camera]
    assert apps.started == []


def test_the_darkroom_itself_can_be_shown(
    darkroom: Darkroom, apps: FakeApps, areas: Areas
) -> None:
    _opening(darkroom, apps).in_file_manager(DARKROOM)
    assert apps.shown == [areas.darkroom]


def test_culling_and_editing_start_their_own_command(
    darkroom: Darkroom, apps: FakeApps, camera: Path
) -> None:
    opening = _opening(darkroom, apps)
    opening.for_culling(CAMERA)
    opening.for_editing(CAMERA)
    assert apps.started == [f'cull "{camera}"', f'edit "{camera}"']


def test_enabled_follows_the_commands(darkroom: Darkroom, apps: FakeApps) -> None:
    both = _opening(darkroom, apps)
    assert (both.culling_enabled, both.editing_enabled) == (True, True)
    only_edit = _opening(darkroom, apps, cull=None)
    assert (only_edit.culling_enabled, only_edit.editing_enabled) == (False, True)


def test_a_command_not_set_is_refused(
    darkroom: Darkroom, apps: FakeApps, camera: Path
) -> None:
    opening = _opening(darkroom, apps, cull=None, edit=None)
    with pytest.raises(NotConfigured):
        opening.for_culling(CAMERA)
    with pytest.raises(NotConfigured):
        opening.for_editing(CAMERA)
    assert apps.started == []


def test_the_first_image_is_the_first_by_name_directly_in_the_folder(
    darkroom: Darkroom, apps: FakeApps, camera: Path
) -> None:
    write(camera / "b.jpg")
    write(camera / "a.jpg")
    write(camera / "notes.txt")
    write(camera / "PHOTOS" / "0.jpg")
    opening = _opening(darkroom, apps, cull="view {first_image_in_folder}")
    opening.for_culling(CAMERA)
    assert apps.started == [f"view {camera / 'a.jpg'}"]


def test_without_an_image_in_the_folder_the_first_one_in_its_photos_is_used(
    darkroom: Darkroom, apps: FakeApps, camera: Path
) -> None:
    write(camera / "PHOTOS" / "b.jpg")
    write(camera / "PHOTOS" / "a.jpg")
    write(camera / "other" / "0.jpg")
    opening = _opening(darkroom, apps, cull="view {first_image_in_folder}")
    opening.for_culling(CAMERA)
    assert apps.started == [f"view {camera / 'PHOTOS' / 'a.jpg'}"]


def test_a_photos_folder_in_another_letter_case_is_found(
    darkroom: Darkroom, apps: FakeApps, camera: Path
) -> None:
    write(camera / "photos" / "a.jpg")
    opening = _opening(darkroom, apps, cull="view {first_image_in_folder}")
    opening.for_culling(CAMERA)
    assert apps.started == [f"view {camera / 'photos' / 'a.jpg'}"]


def test_no_image_in_the_folder_or_its_photos_is_refused(
    darkroom: Darkroom, apps: FakeApps, camera: Path
) -> None:
    write(camera / "other" / "a.jpg")
    write(camera / "PHOTOS" / "notes.txt")
    opening = _opening(darkroom, apps, cull="view {first_image_in_folder}")
    with pytest.raises(NoImageFound):
        opening.for_culling(CAMERA)
    assert apps.started == []


def test_images_are_not_looked_for_unless_the_template_asks(
    darkroom: Darkroom, apps: FakeApps, camera: Path
) -> None:
    _opening(darkroom, apps).for_culling(CAMERA)  # no image in the folder
    assert len(apps.started) == 1


@pytest.mark.parametrize("text", ["   ", "{nope}", "{folder"])
def test_a_broken_template_is_refused_before_any_start(
    darkroom: Darkroom, apps: FakeApps, camera: Path, text: str
) -> None:
    with pytest.raises(TemplateBroken):
        _opening(darkroom, apps, cull=text).for_culling(CAMERA)
    assert apps.started == []


def test_a_program_that_fails_is_the_ports_error(
    darkroom: Darkroom, apps: FakeApps, camera: Path
) -> None:
    apps.fail = AppFailed("Command exited with code 7", exit_code=7)
    with pytest.raises(AppFailed) as raised:
        _opening(darkroom, apps).for_editing(CAMERA)
    assert raised.value.exit_code == 7
    with pytest.raises(AppFailed):
        _opening(darkroom, apps).in_file_manager(CAMERA)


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
            open_it(CAMERA)
    assert (apps.shown, apps.started) == ([], [])


def test_a_folder_typed_in_another_case_opens_as_spelled_on_disk(
    areas: Areas, darkroom: Darkroom, apps: FakeApps
) -> None:
    write(areas.darkroom / CAMERA / "a.jpg")
    command = CommandTemplate("app {folder}")
    opening = _opening(darkroom, apps, command.text, command.text)
    typed = darkroom_path("2026/2026-10 walk/camera")
    assert opening.in_file_manager(typed).as_posix() == CAMERA.as_posix()
    assert opening.for_culling(typed).as_posix() == CAMERA.as_posix()
    assert opening.for_editing(typed).as_posix() == CAMERA.as_posix()
    assert str(apps.shown[0]) == str(areas.darkroom / CAMERA)
    assert all(str(areas.darkroom / CAMERA) in line for line in apps.started)


ALBUM = Path("2026") / "2026-10 Walk"
ARCHIVED = Path("2026") / "2026-10 Walk" / "Camera"


def test_the_album_and_the_archive_folder_are_shown(
    areas: Areas, darkroom: Darkroom, apps: FakeApps
) -> None:
    (areas.showroom / ALBUM).mkdir(parents=True)
    (areas.archive / ARCHIVED).mkdir(parents=True)
    opening = _opening(darkroom, apps)  # the batch need not be in the darkroom
    opening.album_in_file_manager(CAMERA)
    opening.archive_folder_in_file_manager(CAMERA)
    assert apps.shown == [areas.showroom / ALBUM, areas.archive / ARCHIVED]


def test_folders_in_another_letter_case_are_shown_as_spelled(
    areas: Areas, darkroom: Darkroom, apps: FakeApps
) -> None:
    (areas.showroom / "2026" / "2026-10 WALK").mkdir(parents=True)
    (areas.archive / "2026" / "2026-10 walk" / "camera").mkdir(parents=True)
    opening = _opening(darkroom, apps)
    opening.album_in_file_manager(CAMERA)
    opening.archive_folder_in_file_manager(CAMERA)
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
        opening.album_in_file_manager(CAMERA)
    with pytest.raises(NoAreaFolder, match="nothing of 2026-10 Walk/Camera"):
        opening.archive_folder_in_file_manager(CAMERA)
    assert list(areas.showroom.iterdir()) == []
    assert not (areas.archive / ARCHIVED).exists()
    assert apps.shown == []


def test_a_file_where_the_folder_should_be_is_refused(
    areas: Areas, darkroom: Darkroom, apps: FakeApps
) -> None:
    write(areas.showroom / ALBUM)
    with pytest.raises(NoAreaFolder, match="a file is where a folder should be"):
        _opening(darkroom, apps).album_in_file_manager(CAMERA)
    assert apps.shown == []


def test_an_unreachable_area_is_refused_and_the_other_still_opens(
    areas: Areas, darkroom: Darkroom, apps: FakeApps
) -> None:
    areas.showroom.rmdir()
    (areas.archive / ARCHIVED).mkdir(parents=True)
    opening = _opening(darkroom, apps)
    with pytest.raises(AreaUnreachable, match="showroom is not reachable"):
        opening.album_in_file_manager(CAMERA)
    opening.archive_folder_in_file_manager(CAMERA)
    assert apps.shown == [areas.archive / ARCHIVED]
    assert not areas.showroom.exists()


def test_a_batch_has_an_album_and_an_archive_folder_of_its_own(
    areas: Areas, darkroom: Darkroom, apps: FakeApps
) -> None:
    (areas.showroom / ALBUM).mkdir(parents=True)
    (areas.archive / ARCHIVED).mkdir(parents=True)
    walk = darkroom_path("2026/2026-10 Walk")
    opening = _opening(darkroom, apps)
    opening.album_in_file_manager(walk)
    opening.archive_folder_in_file_manager(walk)
    assert apps.shown == [areas.showroom / ALBUM, areas.archive / ALBUM]


def test_above_a_batch_there_is_no_album_or_archive_folder(
    darkroom: Darkroom, apps: FakeApps, camera: Path
) -> None:
    opening = _opening(darkroom, apps)
    for path in (DARKROOM, darkroom_path("2026")):
        with pytest.raises(NotABatch):
            opening.album_in_file_manager(path)
        with pytest.raises(NotABatch):
            opening.archive_folder_in_file_manager(path)
    assert apps.shown == []


# -- the two files of a publish clash ------------------------------------------


@pytest.fixture
def clash(areas: Areas, camera: Path) -> tuple[Path, Path]:
    """Ours in PUBLISH and the showroom's, under one name in another case."""
    ours = write(camera / "Publish" / "a.jpg", "ours")
    theirs = write(areas.showroom / "2026" / "2026-10 Walk" / "A.JPG", "theirs")
    return ours, theirs


def test_either_side_of_a_clash_is_opened_by_its_name(
    darkroom: Darkroom, apps: FakeApps, clash: tuple[Path, Path]
) -> None:
    opening = _opening(darkroom, apps)
    typed = darkroom_path("2026/2026-10 walk/camera")
    assert opening.file_to_publish(typed, "a.jpg").as_posix() == CAMERA.as_posix()
    opening.file_in_album(CAMERA, "a.jpg")
    assert apps.viewed == list(clash)
    assert apps.started == apps.shown == apps.marked == []


def test_a_video_is_viewed(darkroom: Darkroom, apps: FakeApps, camera: Path) -> None:
    video = write(camera / "PUBLISH" / "clip.MP4")
    _opening(darkroom, apps).file_to_publish(CAMERA, "clip.MP4")
    assert apps.viewed == [video]


@pytest.mark.parametrize(
    "name", ["run.bat", "setup.exe", "photo.jpg.lnk", "script.py", "a.xmp", "noext"]
)
def test_a_file_that_is_not_media_is_only_shown_never_opened(
    darkroom: Darkroom, apps: FakeApps, camera: Path, name: str
) -> None:
    file = write(camera / "PUBLISH" / name)
    _opening(darkroom, apps).file_to_publish(CAMERA, name)
    assert apps.marked == [file]
    assert apps.viewed == apps.started == []


def test_a_folder_of_that_name_is_shown(
    darkroom: Darkroom, areas: Areas, apps: FakeApps, camera: Path
) -> None:
    folder = areas.showroom / "2026" / "2026-10 Walk" / "a.jpg"
    folder.mkdir(parents=True)
    _opening(darkroom, apps).file_in_album(CAMERA, "a.jpg")
    assert apps.shown == [folder]
    assert apps.viewed == []


def test_a_file_that_is_gone_is_refused(
    darkroom: Darkroom, apps: FakeApps, clash: tuple[Path, Path]
) -> None:
    opening = _opening(darkroom, apps)
    for file in clash:
        file.unlink()
    with pytest.raises(NoSuchFile, match="a.jpg is not in PUBLISH"):
        opening.file_to_publish(CAMERA, "a.jpg")
    with pytest.raises(NoSuchFile, match="a.jpg is not in the album"):
        opening.file_in_album(CAMERA, "a.jpg")
    assert apps.viewed == apps.marked == apps.shown == []


@pytest.mark.parametrize(
    "name",
    [
        "../secret.jpg",
        "..\\secret.jpg",
        "PUBLISH/../../secret.jpg",
        "..",
        ".",
        "",
        "/etc/passwd",
        "C:\\Windows\\notepad.exe",
        "a.jpg:stream",
    ],
)
def test_a_name_cannot_leave_publish_or_the_album(
    darkroom: Darkroom,
    areas: Areas,
    apps: FakeApps,
    clash: tuple[Path, Path],
    name: str,
) -> None:
    write(areas.darkroom / CAMERA / "secret.jpg")
    write(areas.showroom / "2026" / "secret.jpg")
    opening = _opening(darkroom, apps)
    for ask in (opening.file_to_publish, opening.file_in_album):
        with pytest.raises(NoSuchFile):
            ask(CAMERA, name)
    assert apps.viewed == apps.marked == apps.shown == []


def test_an_absolute_name_is_not_followed(
    darkroom: Darkroom, apps: FakeApps, clash: tuple[Path, Path]
) -> None:
    ours, _theirs = clash
    with pytest.raises(NoSuchFile):
        _opening(darkroom, apps).file_in_album(CAMERA, str(ours))
    assert apps.viewed == []


def test_the_files_of_a_clash_need_their_places(
    darkroom: Darkroom, areas: Areas, apps: FakeApps, camera: Path
) -> None:
    with pytest.raises(NotADeviceFolder):
        _opening(darkroom, apps).file_to_publish(CAMERA / "PHOTOS", "a.jpg")
    areas.showroom.rmdir()
    with pytest.raises(AreaUnreachable, match="showroom"):
        _opening(darkroom, apps).file_in_album(CAMERA, "a.jpg")


def test_the_archive_folder_of_a_folder_in_a_batch_is_shown(
    darkroom: Darkroom, areas: Areas, apps: FakeApps, camera: Path
) -> None:
    there = areas.archive / ARCHIVED / "PHOTOS"
    there.mkdir(parents=True)
    _opening(darkroom, apps).archive_folder_in_file_manager(CAMERA / "PHOTOS")
    assert apps.shown == [there]


def test_one_call_opens_each_thing(
    areas: Areas, darkroom: Darkroom, apps: FakeApps, clash: tuple[Path, Path]
) -> None:
    (areas.showroom / ALBUM).mkdir(parents=True, exist_ok=True)
    (areas.archive / ARCHIVED).mkdir(parents=True)
    folder = areas.darkroom / CAMERA
    opening = _opening(darkroom, apps)
    for what in (OpenWhat.FOLDER, OpenWhat.CULL, OpenWhat.EDIT):
        assert opening.open(CAMERA, what) == CAMERA
    opening.open(CAMERA, OpenWhat.ALBUM)
    opening.open(CAMERA, OpenWhat.ARCHIVE_FOLDER)
    opening.open(CAMERA, OpenWhat.FILE_TO_PUBLISH, "a.jpg")
    opening.open(CAMERA, OpenWhat.FILE_IN_ALBUM, "a.jpg")

    assert apps.shown == [folder, areas.showroom / ALBUM, areas.archive / ARCHIVED]
    assert apps.started == [f'cull "{folder}"', f'edit "{folder}"']
    assert apps.viewed == list(clash)


@pytest.mark.parametrize("what", [OpenWhat.FILE_TO_PUBLISH, OpenWhat.FILE_IN_ALBUM])
def test_a_side_of_a_clash_needs_the_file_s_name(
    darkroom: Darkroom, apps: FakeApps, what: OpenWhat
) -> None:
    with pytest.raises(ValueError, match="no file name"):
        _opening(darkroom, apps).open(CAMERA, what)
