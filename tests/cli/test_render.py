"""Tests for the CLI's renderers of previews, reports and folder views."""

import json
from dataclasses import replace
from pathlib import Path, PurePosixPath
from typing import Any, cast

import pytest

from photo_darkroom_manager.cli import _render
from photo_darkroom_manager.core import (
    DARKROOM,
    Action,
    ArchiveBlocker,
    ArchiveClash,
    ArchivePreview,
    ArchiveReport,
    Batch,
    BatchDate,
    Counts,
    DarkroomPath,
    Failure,
    FolderKind,
    FolderView,
    LeftAlone,
    MediaKind,
    NameChange,
    NewBatchPreview,
    NewBatchReport,
    Outcome,
    PublishPreview,
    PublishReport,
    RenamePreview,
    RenameReport,
    TakenTarget,
    TidyClash,
    TidyPreview,
    TidyReport,
)
from photo_darkroom_manager.core.domain.fingerprint import Fingerprint

WALK = DarkroomPath(PurePosixPath("2026/2026-10 Walk"))
CAMERA = DarkroomPath(PurePosixPath("2026/2026-10 Walk/Camera"))
FP = Fingerprint("0123456789ab")
ARCHIVE = Path("/archive/2026/2026-10 Walk/Camera")


def _archive(files: int = 2, clashes: int = 0, blockers: int = 0) -> ArchivePreview:
    return ArchivePreview(
        path=CAMERA,
        devices=("Camera",),
        project_folders=(),
        archive_path=ARCHIVE,
        files=files,
        already_there=0,
        clashes=tuple(
            ArchiveClash(DarkroomPath(CAMERA / f"{i}.jpg"), ARCHIVE / f"{i}.jpg")
            for i in range(clashes)
        ),
        blockers=tuple(
            ArchiveBlocker(ARCHIVE / "2026", holds_back=3) for _ in range(blockers)
        ),
        left_alone=(),
        from_publish=0,
        staying=(),
        fingerprint=FP,
        needs_confirmation=files > 0,
    )


def test_an_archive_preview_in_text() -> None:
    text = _render.preview_text(_archive(clashes=1), "darkroom archive --confirm x")
    lines = text.splitlines()
    assert (
        lines[0] == f"Archive {CAMERA}: 2 files, 0 already there, 1 clashes, 0 blocked"
    )
    assert f"To:   {ARCHIVE}" in lines
    assert "Clashes: 1" in lines
    assert f"plan {FP}" in lines
    assert lines[-1] == "run it: darkroom archive --confirm x"


def test_a_preview_in_json_has_the_fields_and_the_way_to_run_it() -> None:
    data = _render.preview_data(
        "archive", _archive(clashes=1), ["darkroom", "archive", "--confirm", FP]
    )
    assert json.loads(json.dumps(data)) == data
    assert data["kind"] == "plan"
    assert data["id"] == CAMERA.as_posix()
    assert data["fingerprint"] == FP
    assert data["needs_confirmation"] is True
    assert data["archive_path"] == ARCHIVE.as_posix()
    assert data["clashes"] == [
        {
            "file": f"{CAMERA}/0.jpg",
            "taken_by": (ARCHIVE / "0.jpg").as_posix(),
        }
    ]
    assert data["confirm"] == ["darkroom", "archive", "--confirm", FP]


def test_blockers_are_listed() -> None:
    text = _render.preview_text(_archive(files=0, blockers=1), None)
    assert "Blocked: 1" in text
    assert "keeps 3 file(s) out" in text
    assert "run it" not in text


def test_nothing_to_do_says_so_and_prints_no_run_command() -> None:
    empty = TidyPreview(CAMERA, 0, 0, 0, (), (), FP, needs_confirmation=False)
    text = _render.preview_text(empty, None)
    assert text.startswith(f"Nothing to tidy in {CAMERA}")
    assert "run it" not in text
    assert _render.preview_data("tidy", empty, None)["confirm"] is None


_BATCH_NEW = Batch(BatchDate(2027, 1), "Fly")
_BATCH_NOW = Batch(BatchDate(2026, 10), "Walk")
_PREVIEWS = [
    (
        TidyPreview(
            CAMERA,
            3,
            1,
            7,
            (),
            (LeftAlone(DarkroomPath(CAMERA / "x"), "unknown"),),
            FP,
            True,
        ),
        f"Tidy {CAMERA}: 3 photos, 1 video (7 files)",
    ),
    (
        PublishPreview(
            CAMERA,
            ("Camera",),
            Path("/show/x"),
            2,
            1,
            (),
            (),
            (),
            FP,
            needs_confirmation=True,
        ),
        f"Publish {CAMERA}: 2 new, 1 already there, 0 clashes",
    ),
    (
        _archive(),
        f"Archive {CAMERA}: 2 files, 0 already there, 0 clashes, 0 blocked",
    ),
    (
        RenamePreview(
            WALK,
            DarkroomPath(WALK.parent / "2026-10 Hike"),
            _BATCH_NOW,
            ("Camera", "Phone"),
            NameChange(title="Hike"),
            FP,
            True,
        ),
        "Rename 2026-10 Walk to 2026-10 Hike",
    ),
    (
        RenamePreview(WALK, WALK, _BATCH_NOW, (), NameChange(), FP, False),
        "No change: 2026-10 Walk",
    ),
    (
        NewBatchPreview(
            DarkroomPath(PurePosixPath("2027/2027-01 Fly")),
            _BATCH_NEW,
            True,
            ("Camera", "Drone"),
            ("Camera", "Drone"),
            ("Drone",),
            (),
            FP,
            True,
        ),
        "Create batch 2027/2027-01 Fly",
    ),
]


@pytest.mark.parametrize(("preview", "first_line"), _PREVIEWS)
def test_each_preview_speaks_its_own_terms(
    preview: _render.Preview, first_line: str
) -> None:
    text = _render.preview_text(preview, None)
    assert text.splitlines()[0] == first_line
    data = _render.preview_data("x", preview, None)
    assert json.loads(json.dumps(data)) == data


def test_a_new_batch_names_its_devices_and_the_new_ones() -> None:
    text = _render.preview_text(_PREVIEWS[-1][0], None)
    assert "Devices: Camera, Drone" in text
    assert "Not in any batch yet: Drone" in text


def test_a_batch_that_exists_is_added_to_or_left() -> None:
    added = NewBatchPreview(
        WALK, _BATCH_NOW, False, ("Camera", "Phone"), ("Phone",), (), (), FP, True
    )
    text = _render.preview_text(added, None)
    assert text.startswith(f"Add to batch {WALK}")
    assert "Devices: Phone" in text
    nothing = NewBatchPreview(
        WALK, _BATCH_NOW, False, ("Camera",), (), (), (), FP, False
    )
    assert _render.preview_text(nothing, None).startswith("No change")


def test_a_rename_names_the_devices_it_covers() -> None:
    text = _render.preview_text(_PREVIEWS[3][0], None)
    assert "Devices: Camera, Phone" in text


def test_an_archive_report_in_text_and_json() -> None:
    report = ArchiveReport(
        path=CAMERA,
        archive_path=ARCHIVE,
        archived=1,
        failed=(Failure(DarkroomPath(CAMERA / "b.jpg"), "locked"),),
        skipped=2,
        not_reached=3,
        outcome=Outcome.FAILED,
        left_alone=(),
        staying=(),
        kept_folders=(),
        log=Path("/logs/x.log"),
        changed=(DarkroomPath(CAMERA.parent),),
    )
    lines = _render.report_text("failed", report).splitlines()
    assert lines[0] == f"failed: Archived {CAMERA}: 1 files"
    assert "failed: 1 file(s)" in lines
    assert f"  {CAMERA}/b.jpg: locked" in lines
    assert "skipped: 2 clash(es)" in lines
    assert "not reached: 3 file(s)" in lines
    assert "log: " + str(Path("/logs/x.log")) in lines
    data = _render.report_data("archive", "failed", report)
    assert json.loads(json.dumps(data)) == data
    assert data["outcome"] == "failed"
    assert data["archived"] == 1
    assert data["failed"] == [{"file": f"{CAMERA}/b.jpg", "reason": "locked"}]
    assert data["changed"] == [CAMERA.parent.as_posix()]


def test_each_report_speaks_its_own_terms() -> None:
    tidy = TidyReport(CAMERA, 2, 1, 5, (), 0, 0, Outcome.DONE, (), None, ())
    publish = PublishReport(
        CAMERA, Path("/show"), 2, 1, (), 0, 0, Outcome.DONE, (), None, ()
    )
    rename = RenameReport(WALK, DarkroomPath(WALK.parent / "x"), ())
    unchanged = RenameReport(WALK, WALK, ())
    created = NewBatchReport(WALK, True, ("Camera",), (), ())
    added = NewBatchReport(WALK, False, ("Phone",), (), ())
    assert _render.report_text("ok", tidy).startswith(
        f"ok: Tidied {CAMERA}: 2 photos, 1 video moved (5 files)"
    )
    assert "Published" in _render.report_text("ok", publish)
    assert _render.report_text("ok", rename) == "ok: Renamed 2026-10 Walk to x"
    assert _render.report_text("ok", unchanged) == "ok: No change: 2026-10 Walk"
    assert _render.report_text("ok", created) == f"ok: Created batch {WALK}: Camera"
    assert _render.report_text("ok", added) == f"ok: Added to batch {WALK}: Phone"


def test_the_darkroom_is_an_empty_id_and_reads_as_a_name() -> None:
    assert _render.ident(DARKROOM) == ""
    assert _render.ident(CAMERA) == CAMERA.as_posix()
    assert _render.shown(DARKROOM) == "(darkroom)"
    assert _render.plain(DARKROOM) == ""


def _json_counts(photos: int) -> dict[str, int]:
    return {"photos": photos, "videos": 0, "sidecars": 0, "other": 0, "files": photos}


def test_counts_in_text_name_sidecars_and_all_files() -> None:
    view = FolderView.of(WALK, FolderKind.BATCH, Counts(84, 1, 12, 2, 131))
    assert (
        "  files here: 84 photos, 1 video, 12 sidecars, 2 other (131 files)"
        in _render.view_text(view, _actions, 0).splitlines()
    )


def test_a_tidy_clash_shows_the_photo_s_files_and_what_is_taken() -> None:
    clash = TidyClash(
        MediaKind.PHOTO,
        (DarkroomPath(CAMERA / "a.xmp"), DarkroomPath(CAMERA / "a.raf")),
        (
            TakenTarget(
                DarkroomPath(CAMERA / "a.raf"),
                DarkroomPath(CAMERA / "PHOTOS/a.raf"),
                DarkroomPath(CAMERA / "PHOTOS/A.RAF"),
                "taken",
            ),
        ),
    )
    preview = TidyPreview(CAMERA, 12, 0, 31, (clash,), (), FP, True)
    lines = _render.preview_text(preview, None).splitlines()
    assert lines[:4] == [
        f"Tidy {CAMERA}: 12 photos, 0 videos (31 files), 1 clash",
        "Clashes: 1",
        f"  photo in {CAMERA}: a.xmp with a.raf",
        f"    a.raf → {CAMERA}/PHOTOS/a.raf (taken: {CAMERA}/PHOTOS/A.RAF)",
    ]
    data = _render.preview_data("tidy", preview, None)
    assert json.loads(json.dumps(data)) == data
    assert data["clashes"] == [_render.plain(clash)]
    assert _render.plain(clash)["kind"] == "photo"


@pytest.mark.parametrize(
    ("skipped", "line"),
    [
        (1, "skipped: 1 photo or video with a clash"),
        (3, "skipped: 3 photos and videos with a clash"),
    ],
)
def test_a_tidy_report_says_what_was_skipped(skipped: int, line: str) -> None:
    report = TidyReport(CAMERA, 2, 1, 5, (), skipped, 0, Outcome.DONE, (), None, ())
    assert line in _render.report_text("ok", report).splitlines()


def _view() -> FolderView:
    photos = FolderView.of(
        DarkroomPath(CAMERA / "PHOTOS"), FolderKind.BUCKET, Counts(2, files=2)
    )
    return FolderView.of(
        CAMERA, FolderKind.BATCH, Counts(1, files=1), untidy_here=1, children=(photos,)
    )


def _actions(view: FolderView) -> frozenset[Action]:
    return frozenset({Action.OPEN, Action.TIDY})


def test_a_folder_view_in_json_counts_children_beyond_the_depth() -> None:
    data = _render.view_data(_view(), _actions, 0)
    assert data["id"] == CAMERA.as_posix()
    assert data["kind"] == "batch"
    assert data["files"] == _json_counts(1)
    assert data["total"] == _json_counts(3)
    assert (data["untidy_here"], data["untidy_total"]) == (1, 1)
    assert data["actions"] == ["open", "tidy"]
    assert data["child_count"] == 1
    assert "children" not in data


def test_a_folder_view_in_text() -> None:
    text = _render.view_text(_view(), _actions, 1)
    lines = text.splitlines()
    assert lines[0] == f"{CAMERA}  [batch]"
    assert "  files total: 3 photos, 0 videos, 0 other (3 files)" in lines
    assert "  untidy: 1 photo or video to tidy directly here" in lines
    assert "  actions: open, tidy" in lines
    assert "    PHOTOS  [bucket]  2 photos, 0 videos, 0 other (2 files)" in lines


@pytest.mark.parametrize(
    ("here", "below", "view_line", "tree_mark"),
    [
        (0, 0, None, ""),
        (
            3,
            0,
            "  untidy: 3 photos and videos to tidy directly here",
            "  untidy: 3 photos and videos",
        ),
        (
            3,
            2,
            "  untidy: 3 photos and videos to tidy directly here, 5 with those below",
            "  untidy: 3 photos and videos, 5 with those below",
        ),
        (
            0,
            1,
            "  needs attention: 1 photo or video to tidy below",
            "  needs attention: 1 photo or video below",
        ),
    ],
)
def test_untidy_files_in_text(
    here: int, below: int, view_line: str | None, tree_mark: str
) -> None:
    child = FolderView.of(
        DarkroomPath(CAMERA / "sub"),
        FolderKind.SUBFOLDER,
        Counts(),
        untidy_here=below,
    )
    batch = FolderView.of(
        CAMERA, FolderKind.BATCH, Counts(), untidy_here=here, children=(child,)
    )
    year = FolderView.of(
        DarkroomPath(CAMERA.parent), FolderKind.YEAR, Counts(), children=(batch,)
    )
    lines = _render.view_text(batch, _actions, 0).splitlines()
    marked = [x for x in lines if x.startswith(("  untidy", "  needs attention"))]
    assert marked == ([] if view_line is None else [view_line])
    counts = "0 photos, 0 videos, 0 other (0 files)"
    expected = f"    {CAMERA.name}  [batch]  {counts}{tree_mark}"
    assert expected in _render.view_text(year, _actions, 1).splitlines()


def test_an_unrecognised_folder_has_no_counts() -> None:
    view = FolderView.of(
        DarkroomPath(PurePosixPath("Odd")), FolderKind.UNRECOGNISED, None
    )
    data = _render.view_data(view, _actions, 0)
    assert data["files"] is None and data["total"] is None
    assert "not counted" in _render.view_text(view, _actions, 0)


# Folders that cannot be read.


def _unread_tree() -> FolderView:
    known = FolderView.of(CAMERA, FolderKind.DEVICE, Counts(photos=2, files=2))
    broken = FolderView.of(
        WALK / "Phone", FolderKind.DEVICE, None, problem="no permission"
    )
    return FolderView.of(WALK, FolderKind.BATCH, Counts(), children=(known, broken))


def test_what_is_not_known_is_a_question_mark_with_the_reason() -> None:
    walk = _unread_tree()
    broken = walk.children[1]

    alone = _render.view_text(broken, lambda view: frozenset(), depth=1)
    assert "files here: ?  (cannot be read: no permission)" in alone
    assert "files total: ?" in alone

    text = _render.view_text(walk, lambda view: frozenset(), depth=1)
    assert f"  not all known: 1\n  {WALK}/Phone cannot be read: no permission" in text
    assert "Phone  [device]  ?  (cannot be read: no permission)" in text
    assert "Camera  [device]  2 photos" in text


def test_what_is_not_known_is_null_with_the_reason() -> None:
    data = _render.view_data(_unread_tree(), lambda view: frozenset(), depth=1)

    camera, phone = cast("Any", data["children"])
    assert data["unread"] == [{"id": f"{WALK}/Phone", "reason": "no permission"}]
    assert cast("Any", data["total"])["photos"] == 2
    assert "problem" not in data
    assert "unread" not in camera
    assert phone["problem"] == "no permission"
    unknown = ("files", "total", "untidy_here", "untidy_total", "child_count")
    assert [phone[key] for key in unknown] == [None] * len(unknown)


def test_what_stays_and_who_shares_the_album_are_said_in_one_line() -> None:
    preview = replace(_archive(), staying=("Phone", "Drone", "Resolve"))
    said = "Phone, Drone and Resolve stay in the darkroom"
    assert said in _render.preview_text(preview, None).splitlines()
    one = replace(preview, staying=("Phone",))
    assert "Phone stays in the darkroom" in _render.preview_text(one, None)
    nothing = replace(preview, files=0, needs_confirmation=False)
    assert "darkroom" not in _render.preview_text(nothing, None)

    published = PublishPreview(
        CAMERA, ("Camera",), ARCHIVE, 1, 0, (), (), ("Phone", "Drone"), FP, True
    )
    assert "The album is shared with Phone, Drone" in _render.preview_text(
        published, None
    )
    report = ArchiveReport(
        CAMERA, ARCHIVE, 1, (), 0, 0, Outcome.DONE, (), ("Phone",), (), None, ()
    )
    assert "Phone stayed in the darkroom" in _render.report_text("ok", report)
