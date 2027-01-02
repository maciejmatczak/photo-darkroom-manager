"""Tests for publishing: the preview, the three choices, and the report."""

import os
from datetime import UTC, datetime
from pathlib import Path

import pytest
from conftest import link_dir

from photo_darkroom_manager.core.application.publishing import Publishing
from photo_darkroom_manager.core.domain.changes import Publish
from photo_darkroom_manager.core.domain.darkroom import (
    Darkroom,
    NoSuchFolder,
    NotABatch,
    NotADeviceFolder,
)
from photo_darkroom_manager.core.domain.darkroom_path import darkroom_path
from photo_darkroom_manager.core.domain.publish_recipe import PublishRecipe
from photo_darkroom_manager.core.domain.runs import (
    Failure,
    OnClash,
    Outcome,
    StoppedOnClashes,
)
from photo_darkroom_manager.core.domain.settings import (
    AreasOverlap,
    AreaUnreachable,
)
from photo_darkroom_manager.core.domain.showroom import Showroom
from photo_darkroom_manager.core.domain.unreadable import Unreadable
from photo_darkroom_manager.core.filesystem.content import ComparisonStopped

from .conftest import Areas, FakeRunLog, FakeTransfer, every_file, write

CAMERA = darkroom_path("2026/2026-10 Walk/Camera")
STOP, SKIP, REPLACE = OnClash


@pytest.fixture
def showroom(areas: Areas) -> Showroom:
    return Showroom(areas.showroom)


@pytest.fixture
def publishing(
    darkroom: Darkroom,
    showroom: Showroom,
    transfer: FakeTransfer,
    fake_run_log: FakeRunLog,
) -> Publishing:
    recipe = PublishRecipe(darkroom, showroom)
    return Publishing(darkroom, showroom, recipe, transfer, fake_run_log)


@pytest.fixture
def publish(areas: Areas) -> Path:
    folder = areas.darkroom / CAMERA / "PUBLISH"
    folder.mkdir(parents=True)
    return folder


@pytest.fixture
def target(areas: Areas) -> Path:
    return areas.showroom / "2026" / "2026-10 Walk"


def _preview(publishing: Publishing, path=CAMERA):
    return publishing.plan(Publish(path)).preview


def _run(publishing: Publishing, watch, choice=STOP, path=CAMERA):
    return publishing.plan(Publish(path)).do(choice, watch)


def test_the_preview_shows_where_files_land(
    publishing: Publishing, publish: Path, target: Path
) -> None:
    write(publish / "a.jpg")
    write(publish / "b.jpg")
    preview = _preview(publishing)
    assert (preview.path, preview.showroom_path) == (CAMERA, target)
    assert (preview.new, preview.already_there, preview.clashes) == (2, 0, ())
    assert preview.needs_confirmation


def test_nothing_to_publish_is_an_empty_preview(
    publishing: Publishing, areas: Areas
) -> None:
    (areas.darkroom / CAMERA).mkdir(parents=True)
    preview = _preview(publishing)
    assert preview.new == 0
    assert not preview.needs_confirmation


@pytest.mark.parametrize("path", ["2026", "2026/2026-10 Walk/Camera/a"])
def test_a_path_that_is_neither_a_batch_nor_a_device_folder_is_refused(
    publishing: Publishing, path: str
) -> None:
    with pytest.raises((NotABatch, NotADeviceFolder)):
        _preview(publishing, darkroom_path(path))


def test_an_unreachable_showroom_is_refused(
    darkroom: Darkroom,
    areas: Areas,
    transfer: FakeTransfer,
    fake_run_log: FakeRunLog,
    publish: Path,
) -> None:
    offline = Showroom(areas.showroom / "offline")
    recipe = PublishRecipe(darkroom, offline)
    publishing = Publishing(darkroom, offline, recipe, transfer, fake_run_log)
    with pytest.raises(AreaUnreachable, match="showroom"):
        _preview(publishing)


def test_a_showroom_that_links_into_the_darkroom_is_refused(
    darkroom: Darkroom,
    areas: Areas,
    transfer: FakeTransfer,
    fake_run_log: FakeRunLog,
    publish: Path,
    tmp_path: Path,
) -> None:
    link_dir(tmp_path / "linked", areas.darkroom)
    linked = Showroom(tmp_path / "linked")
    recipe = PublishRecipe(darkroom, linked)
    publishing = Publishing(darkroom, linked, recipe, transfer, fake_run_log)
    with pytest.raises(AreasOverlap, match="showroom"):
        _preview(publishing)


def test_the_run_publishes(
    publishing: Publishing, publish: Path, target: Path, watch
) -> None:
    write(publish / "a.jpg")
    report = _run(publishing, watch)
    assert (target / "a.jpg").exists()
    assert not (publish / "a.jpg").exists()
    assert (report.published, report.replaced, report.failed) == (1, 0, ())
    assert report.changed == (CAMERA,)
    assert report.log is not None


def _with_a_clash(publish: Path, target: Path) -> None:
    write(publish / "a.jpg", "new a")
    write(publish / "b.jpg", "new b")
    write(target / "A.JPG", "old a")


def test_planning_can_be_stopped_while_files_are_compared(
    publishing: Publishing, publish: Path, target: Path, areas: Areas
) -> None:
    write(publish / "a.jpg", "same")
    write(target / "a.jpg", "same")
    before = every_file(areas)
    with pytest.raises(ComparisonStopped):
        publishing.plan(Publish(CAMERA), lambda: True)
    assert every_file(areas) == before


def test_the_same_clash_in_another_darkroom_is_another_plan(
    darkroom: Darkroom,
    areas: Areas,
    transfer: FakeTransfer,
    fake_run_log: FakeRunLog,
    publish: Path,
    target: Path,
    tmp_path: Path,
) -> None:
    """With only clashes no file would be moved, but replacing one would write
    the other darkroom's file over the showroom's."""
    write(publish / "a.jpg", "ours")
    write(target / "a.jpg", "theirs")
    there = Darkroom(tmp_path / "other")
    write(there.root / CAMERA / "PUBLISH" / "a.jpg", "ours")
    # Alike in size and date, as a copy of the darkroom is.
    date = (publish / "a.jpg").stat().st_mtime_ns
    os.utime(there.root / CAMERA / "PUBLISH" / "a.jpg", ns=(date, date))
    showroom = Showroom(areas.showroom)

    prints = [
        Publishing(d, showroom, PublishRecipe(d, showroom), transfer, fake_run_log)
        .plan(Publish(CAMERA))
        .preview.fingerprint
        for d in (darkroom, there)
    ]

    assert prints[0] != prints[1]


def test_a_clash_holds_both_sides(
    publishing: Publishing, publish: Path, target: Path
) -> None:
    _with_a_clash(publish, target)
    preview = _preview(publishing)
    (clash,) = preview.clashes
    assert clash.file == CAMERA / "PUBLISH" / "a.jpg"
    assert clash.taken_by == target / "A.JPG"
    assert preview.new == 1


def test_stop_on_clashes_is_refused_and_changes_nothing(
    publishing: Publishing,
    areas: Areas,
    publish: Path,
    target: Path,
    watch,
    fake_run_log: FakeRunLog,
) -> None:
    _with_a_clash(publish, target)
    before = every_file(areas)
    with pytest.raises(StoppedOnClashes):
        _run(publishing, watch, STOP)
    assert fake_run_log.started == []
    assert every_file(areas) == before


def test_skip_leaves_the_clash(
    publishing: Publishing, publish: Path, target: Path, watch
) -> None:
    _with_a_clash(publish, target)
    report = _run(publishing, watch, SKIP)
    assert (report.published, report.skipped) == (1, 1)
    assert (target / "A.JPG").read_text(encoding="utf-8") == "old a"
    assert (publish / "a.jpg").exists()


def test_replace_writes_over_the_showroom_s_own_name(
    publishing: Publishing, publish: Path, target: Path, watch
) -> None:
    _with_a_clash(publish, target)
    report = _run(publishing, watch, REPLACE)
    assert (report.published, report.replaced, report.skipped) == (1, 1, 0)
    assert (target / "A.JPG").read_text(encoding="utf-8") == "new a"
    assert sorted(p.name for p in target.iterdir()) == ["A.JPG", "b.jpg"]


def test_an_interrupted_move_is_already_there_and_finished(
    publishing: Publishing, publish: Path, target: Path, watch
) -> None:
    write(publish / "a.jpg", "same")
    write(target / "a.jpg", "same")
    preview = _preview(publishing)
    assert (preview.new, preview.already_there, preview.clashes) == (0, 1, ())
    assert preview.needs_confirmation
    report = _run(publishing, watch)
    assert report.published == 1
    assert not (publish / "a.jpg").exists()


def test_a_subfolder_of_publish_is_left_alone(
    publishing: Publishing, publish: Path
) -> None:
    write(publish / "extra" / "c.jpg")
    (left,) = _preview(publishing).left_alone
    assert left.file == CAMERA / "PUBLISH" / "extra"


def test_a_changed_batch_makes_another_plan(
    publishing: Publishing, publish: Path
) -> None:
    write(publish / "a.jpg")
    agreed = _preview(publishing).fingerprint
    assert _preview(publishing).fingerprint == agreed
    write(publish / "b.jpg")
    assert _preview(publishing).fingerprint != agreed


def test_failures_are_named_in_the_darkroom(
    publishing: Publishing, publish: Path, watch, transfer: FakeTransfer
) -> None:
    write(publish / "a.jpg")
    transfer.fail["a.jpg"] = "NAS gone"
    report = _run(publishing, watch)
    assert report.failed == (Failure(CAMERA / "PUBLISH" / "a.jpg", "NAS gone"),)


def test_a_missing_batch_is_refused_naming_it(
    publishing: Publishing, areas: Areas
) -> None:
    with pytest.raises(NoSuchFolder, match="2026-10 Walk"):
        _preview(publishing)
    assert list(areas.showroom.iterdir()) == []


def test_a_batch_typed_in_another_case_publishes_as_spelled_on_disk(
    publishing: Publishing, publish: Path, target: Path, watch
) -> None:
    write(publish / "a.jpg")
    typed = darkroom_path("2026/2026-10 walk/camera")
    preview = _preview(publishing, typed)
    assert preview.path.as_posix() == CAMERA.as_posix()
    assert str(preview.showroom_path) == str(target)
    report = _run(publishing, watch, path=typed)
    assert report.path.as_posix() == CAMERA.as_posix()
    assert [p.as_posix() for p in report.changed] == [CAMERA.as_posix()]


def test_the_run_log_is_named_by_the_batch_and_records_the_target(
    publishing: Publishing,
    publish: Path,
    target: Path,
    fake_run_log: FakeRunLog,
    watch,
) -> None:
    write(publish / "a.jpg")
    _run(publishing, watch)
    assert fake_run_log.started == [("publish", CAMERA)]
    (started,) = fake_run_log.lines.events("publish_started")
    assert started["showroom"] == str(target)


# -- a clash that changes after the preview ------------------------------------


def _rewrite(file: Path) -> None:
    """Other content of the same size, written a moment later."""
    written = file.stat().st_mtime_ns
    file.write_bytes(file.read_bytes()[::-1])
    os.utime(file, ns=(written, written + 1_000_000_000))


def _touch(file: Path) -> None:
    written = file.stat().st_mtime_ns
    os.utime(file, ns=(written, written + 1_000_000_000))


def _contents(*folders: Path) -> list[bytes]:
    return sorted(
        f.read_bytes() for folder in folders for f in folder.rglob("*") if f.is_file()
    )


@pytest.mark.parametrize("side", ["ours", "theirs"])
@pytest.mark.parametrize("change", [_rewrite, _touch], ids=["content", "date alone"])
def test_a_clashing_file_that_changed_makes_another_plan(
    publishing: Publishing, publish: Path, target: Path, side: str, change
) -> None:
    _with_a_clash(publish, target)
    agreed = _preview(publishing).fingerprint
    change(publish / "a.jpg" if side == "ours" else target / "A.JPG")
    assert _preview(publishing).fingerprint != agreed


def test_a_clash_says_how_big_and_how_old_both_files_are(
    publishing: Publishing, publish: Path, target: Path
) -> None:
    write(publish / "a.jpg", "a longer new one")
    write(target / "a.jpg", "old")
    os.utime(target / "a.jpg", (1_000_000_000, 1_000_000_000))
    (clash,) = _preview(publishing).clashes
    assert clash.name == "a.jpg"
    assert (clash.ours.size, clash.theirs.size) == (16, 3)
    assert clash.theirs.modified == datetime(2001, 9, 9, 1, 46, 40, tzinfo=UTC)
    assert clash.ours.modified > clash.theirs.modified


def test_two_devices_publishing_one_name_to_one_album(
    publishing: Publishing, areas: Areas, publish: Path, target: Path, watch
) -> None:
    phone = darkroom_path("2026/2026-10 Walk/Phone")
    write(publish / "a.jpg", "from the camera")
    write(areas.darkroom / phone / "PUBLISH" / "a.jpg", "from the phone")
    _run(publishing, watch)

    preview = _preview(publishing, phone)
    (clash,) = preview.clashes
    assert clash.taken_by == target / "a.jpg"
    report = _run(publishing, watch, SKIP, phone)

    assert (report.published, report.skipped) == (0, 1)
    assert (target / "a.jpg").read_text(encoding="utf-8") == "from the camera"
    assert (areas.darkroom / phone / "PUBLISH" / "a.jpg").is_file()


def test_only_clashes_and_skip_moves_nothing_and_opens_no_log(
    publishing: Publishing,
    publish: Path,
    target: Path,
    watch,
    fake_run_log: FakeRunLog,
) -> None:
    write(publish / "a.jpg", "new")
    write(target / "a.jpg", "old!")
    report = _run(publishing, watch, SKIP)
    assert (report.published, report.skipped, report.log) == (0, 1, None)
    assert fake_run_log.started == []


WALK = darkroom_path("2026/2026-10 Walk")


def test_a_whole_batch_is_published_as_one_run(
    publishing: Publishing, areas: Areas, target: Path, fake_run_log, watch
) -> None:
    walk = areas.darkroom / WALK
    write(walk / "Camera" / "PUBLISH" / "a.jpg", "camera")
    write(walk / "Phone" / "PUBLISH" / "b.jpg", "phone")
    write(walk / "Camera" / "PUBLISH" / "same.jpg", "1")
    write(walk / "Phone" / "PUBLISH" / "same.jpg", "2")
    write(walk / "PUBLISH" / "lost.jpg", "3")

    preview = _preview(publishing, WALK)
    report = _run(publishing, watch, path=WALK)

    assert preview.devices == ("Camera", "Phone")
    assert report.published == 2
    assert [left.file.as_posix() for left in report.left_alone] == [
        "2026/2026-10 Walk/Camera/PUBLISH/same.jpg",
        "2026/2026-10 Walk/Phone/PUBLISH/same.jpg",
        "2026/2026-10 Walk/PUBLISH",
    ]
    assert sorted(p.name for p in target.iterdir()) == ["a.jpg", "b.jpg"]
    assert (walk / "Camera" / "PUBLISH" / "same.jpg").read_text() == "1"
    assert (walk / "Phone" / "PUBLISH" / "same.jpg").read_text() == "2"
    assert report.changed == (WALK,)
    assert len(fake_run_log.started) == 1


@pytest.mark.parametrize(
    ("fail", "cancel_after", "outcome"),
    [
        (False, None, Outcome.DONE),
        (True, None, Outcome.FAILED),
        (False, 1, Outcome.STOPPED),
        (True, 1, Outcome.STOPPED),
    ],
)
def test_the_report_says_how_the_run_ended(
    publishing: Publishing,
    publish: Path,
    watch,
    transfer: FakeTransfer,
    fail: bool,
    cancel_after: int | None,
    outcome: Outcome,
) -> None:
    write(publish / "a.jpg")
    write(publish / "b.jpg")
    if fail:
        transfer.fail["a.jpg"] = "NAS gone"
    watch.cancel_after = cancel_after
    assert _run(publishing, watch).outcome is outcome


@pytest.mark.parametrize("closed", ["", "Camera", "Camera/publish"])
def test_a_folder_that_cannot_be_listed_is_never_published_as_empty(
    publishing: Publishing, areas: Areas, unlistable: set[Path], closed: str
) -> None:
    # Spelled in another case, so PUBLISH is only found by listing the device.
    write(areas.darkroom / CAMERA / "publish" / "a.jpg")
    unlistable.add(areas.darkroom / CAMERA.parent / closed)

    # The batch alone need not be listed for one device's folder.
    for path in (CAMERA, CAMERA.parent) if closed else (CAMERA.parent,):
        with pytest.raises(Unreadable, match="cannot be read: no permission"):
            _preview(publishing, path)


def test_one_locked_device_folder_stops_the_batch(
    publishing: Publishing, areas: Areas, locked
) -> None:
    write(areas.darkroom / CAMERA / "publish" / "a.jpg")
    write(areas.darkroom / CAMERA.parent / "Phone" / "PUBLISH" / "b.jpg")
    locked(areas.darkroom / CAMERA, 0o300)  # entered, but not listed

    with pytest.raises(Unreadable, match="Camera cannot be read"):
        _preview(publishing, CAMERA.parent)


@pytest.mark.parametrize(
    ("path", "shared_with"),
    [
        ("2026/2026-10 Walk/Camera", ("Drone", "Phone")),
        ("2026/2026-10 WALK/camera", ("Drone", "Phone")),
        ("2026/2026-10 Walk", ()),
    ],
)
def test_the_preview_of_one_device_names_who_shares_the_album(
    publishing: Publishing,
    publish: Path,
    areas: Areas,
    path: str,
    shared_with: tuple[str, ...],
) -> None:
    for name in ("Phone", "Drone"):
        (areas.darkroom / CAMERA.parent / name).mkdir()

    assert _preview(publishing, darkroom_path(path)).shared_with == shared_with


def test_a_project_folder_does_not_share_the_album(
    areas: Areas, showroom: Showroom, publish: Path
) -> None:
    (areas.darkroom / CAMERA.parent / "Resolve").mkdir()
    darkroom = Darkroom(areas.darkroom, ("Camera",))
    publishing = Publishing(
        darkroom,
        showroom,
        PublishRecipe(darkroom, showroom),
        FakeTransfer(),
        FakeRunLog(areas.app / "runs", None),
    )

    assert _preview(publishing).shared_with == ()


def test_another_device_appearing_does_not_make_another_plan(
    publishing: Publishing, publish: Path, areas: Areas
) -> None:
    write(publish / "a.jpg")
    before = _preview(publishing)
    (areas.darkroom / CAMERA.parent / "Phone").mkdir()

    after = _preview(publishing)

    assert after.shared_with == ("Phone",)
    assert after.fingerprint == before.fingerprint
