"""Tests for the device filter: what one device sees of the darkroom."""

from photo_darkroom_manager.core.domain.darkroom_path import darkroom_path
from photo_darkroom_manager.core.domain.device_view import (
    devices_to_choose,
    for_device,
    withheld_actions,
)
from photo_darkroom_manager.core.domain.folder_view import (
    Action,
    Counts,
    FolderKind,
    FolderView,
)


def _folder(
    path: str,
    kind: FolderKind,
    *children: FolderView,
    photos: int = 0,
    untidy: int = 0,
    to_publish: int = 0,
) -> FolderView:
    if kind is FolderKind.UNRECOGNISED:
        return FolderView.of(darkroom_path(path), kind, None)
    here = Counts(photos, files=photos + to_publish)
    if kind is FolderKind.PUBLISH:
        here = Counts(photos=to_publish, files=to_publish)
    return FolderView.of(
        darkroom_path(path), kind, here, untidy_here=untidy, children=children
    )


def _unknown(path: str, kind: FolderKind) -> FolderView:
    return FolderView.of(darkroom_path(path), kind, None, problem="no permission")


def _device(batch: str, name: str, *, photos: int, publish: int = 0) -> FolderView:
    path = f"{batch}/{name}"
    exports = (
        (_folder(f"{path}/PUBLISH", FolderKind.PUBLISH, to_publish=publish),)
        if publish
        else ()
    )
    return _folder(path, FolderKind.DEVICE, *exports, photos=photos, untidy=photos)


def _batch(path: str, *children: FolderView, photos: int = 0) -> FolderView:
    return _folder(path, FolderKind.BATCH, *children, photos=photos)


def _darkroom(*children: FolderView) -> FolderView:
    return _folder("", FolderKind.DARKROOM, *children)


def _year(path: str, *children: FolderView) -> FolderView:
    return _folder(path, FolderKind.YEAR, *children)


LAKE = "2026/2026-08 Lake"
MOUNTAINS = "2026/2026-09 Mountains"
WALK = "2026/2026-10 Walk"


def _sample() -> FolderView:
    return _darkroom(
        _year(
            "2026",
            _batch(LAKE, _device(LAKE, "phone", photos=0, publish=5)),
            _batch(MOUNTAINS, _device(MOUNTAINS, "Camera", photos=374), photos=2),
            _batch(
                WALK,
                _device(WALK, "Camera", photos=12, publish=9),
                _device(WALK, "Phone", photos=20),
                _folder(f"{WALK}/Resolve", FolderKind.PROJECT, photos=5),
            ),
            _folder("2026/holiday pics", FolderKind.UNRECOGNISED),
        ),
        _year("2025", _batch("2025/2025-01 Old")),
    )


def _rows(folder: FolderView) -> list[str]:
    return [c.path.as_posix() for c in folder.children]


def test_a_batch_and_its_device_are_one_entry_and_other_batches_hidden() -> None:
    view = for_device(_sample(), "Camera")

    assert view.folder is not None
    (year,) = view.folder.children  # nothing of 2025 is left
    assert _rows(year) == [
        f"{MOUNTAINS}/Camera",
        f"{WALK}/Camera",
        "2026/holiday pics",
    ]
    assert (view.found, view.hidden) == (2, 2)
    walk = year.children[1]
    assert walk.kind is FolderKind.DEVICE
    assert walk.batch is not None
    assert walk.batch.path == darkroom_path(WALK)
    assert _rows(walk.batch) == [f"{WALK}/Camera", f"{WALK}/Phone", f"{WALK}/Resolve"]
    assert [c.children for c in walk.batch.children] == [(), (), ()]
    assert walk.batch.child_count == 3
    assert walk.children[0].path == darkroom_path(f"{WALK}/Camera/PUBLISH")


def test_a_devices_name_matches_in_any_letter_case() -> None:
    view = for_device(_sample(), "PHONE")
    assert view.folder is not None
    assert (view.found, view.hidden) == (2, 2)
    assert _rows(view.folder.children[0]) == [
        f"{LAKE}/phone",
        f"{WALK}/Phone",
        "2026/holiday pics",
    ]


def test_sums_are_of_what_is_left() -> None:
    whole = _sample()
    camera = for_device(whole, "Camera").folder
    phone = for_device(whole, "Phone").folder
    assert camera is not None
    assert phone is not None
    assert (whole.to_publish, camera.to_publish, phone.to_publish) == (14, 9, 5)
    assert camera.total == Counts(photos=386, files=386)
    assert camera.untidy_total == 386
    assert camera.children[0].total == camera.total
    assert camera.here == Counts()


def test_a_device_nobody_has_sees_an_empty_tree() -> None:
    view = for_device(_darkroom(_year("2026", _batch(WALK))), "Drone")
    assert view.folder is not None
    assert view.folder.children == ()
    assert view.folder.total == Counts()
    assert (view.found, view.hidden) == (0, 1)


def test_one_folder_can_be_asked_for() -> None:
    year, _ = _sample().children
    lake, _, walk, _ = year.children

    empty = for_device(year, "Drone")
    assert empty.folder is not None  # the year asked for stays, empty
    assert empty.folder.path == darkroom_path("2026")

    assert for_device(lake, "Camera").folder is None
    of_year = for_device(year, "Camera").folder
    assert of_year is not None
    assert for_device(walk, "camera").folder == of_year.children[1]

    camera, phone, resolve = walk.children
    assert for_device(camera, "CAMERA").folder is camera
    assert for_device(camera.children[0], "camera").folder is camera.children[0]
    assert for_device(phone, "Camera").folder is None
    assert for_device(resolve, "Camera").folder is None


def test_a_batch_never_read_stays_as_it_may_have_the_device() -> None:
    broken = _unknown(WALK, FolderKind.BATCH)
    darkroom = _darkroom(_year("2026", broken))

    view = for_device(darkroom, "Camera")

    assert view.folder is not None
    (entry,) = view.folder.children[0].children
    assert entry.path == darkroom_path(WALK)
    assert entry.batch is not None
    assert (view.found, view.hidden) == (0, 0)
    assert view.folder.unread == broken.unread
    assert withheld_actions(entry) == {Action.TIDY, Action.PUBLISH, Action.ARCHIVE}
    assert withheld_actions(broken) == frozenset()


def test_a_year_never_read_stays() -> None:
    year = _unknown("2026", FolderKind.YEAR)
    view = for_device(_darkroom(year), "Camera")
    assert view.folder is not None
    assert view.folder.children == (year,)
    assert view.folder.unread == year.unread


def test_what_is_not_known_of_a_hidden_batch_does_not_mark_the_sums() -> None:
    known = _batch(WALK, _unknown(f"{WALK}/Phone", FolderKind.DEVICE))
    view = for_device(_darkroom(_year("2026", known)), "Camera")
    assert view.folder is not None
    assert view.folder.unread == ()


def test_the_devices_to_choose_are_the_users_then_any_other_found() -> None:
    older = _batch(LAKE, _device(LAKE, "gopro", photos=0))
    newer = _batch(
        WALK,
        _device(WALK, "GoPro", photos=0),
        _device(WALK, "Camera", photos=0),
        _folder(f"{WALK}/Resolve", FolderKind.PROJECT),
    )
    darkroom = _darkroom(_year("2026", older, newer))

    assert devices_to_choose(darkroom, ["Drone", "camera"]) == (
        "Drone",
        "camera",
        "GoPro",
    )
    assert devices_to_choose(darkroom, []) == ("Camera", "GoPro")
