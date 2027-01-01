"""Tests for the CLI's renderers of previews, reports and folder views."""

import json
from pathlib import Path, PurePosixPath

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

BATCH = DarkroomPath(PurePosixPath("Camera/2026/2026-10 Walk"))
FP = Fingerprint("0123456789ab")
ARCHIVE = Path("/archive/2026/2026-10 Walk/Camera")


def _archive(files: int = 2, clashes: int = 0, blockers: int = 0) -> ArchivePreview:
    return ArchivePreview(
        path=BATCH,
        archive_path=ARCHIVE,
        files=files,
        already_there=0,
        clashes=tuple(
            ArchiveClash(DarkroomPath(BATCH / f"{i}.jpg"), ARCHIVE / f"{i}.jpg")
            for i in range(clashes)
        ),
        blockers=tuple(
            ArchiveBlocker(ARCHIVE / "2026", holds_back=3) for _ in range(blockers)
        ),
        from_publish=0,
        fingerprint=FP,
        needs_confirmation=files > 0,
    )


def test_an_archive_preview_in_text() -> None:
    text = _render.preview_text(_archive(clashes=1), "darkroom archive --confirm x")
    lines = text.splitlines()
    assert (
        lines[0] == f"Archive {BATCH}: 2 files, 0 already there, 1 clashes, 0 blocked"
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
    assert data["id"] == BATCH.as_posix()
    assert data["fingerprint"] == FP
    assert data["needs_confirmation"] is True
    assert data["archive_path"] == ARCHIVE.as_posix()
    assert data["clashes"] == [
        {
            "file": f"{BATCH}/0.jpg",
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
    empty = TidyPreview(BATCH, 0, 0, 0, (), (), FP, needs_confirmation=False)
    text = _render.preview_text(empty, None)
    assert text.startswith(f"Nothing to tidy in {BATCH}")
    assert "run it" not in text
    assert _render.preview_data("tidy", empty, None)["confirm"] is None


_BATCH_NEW = Batch("Drone", BatchDate(2027, 1), "Fly")
_BATCH_NOW = Batch("Camera", BatchDate(2026, 10), "Walk")
_PREVIEWS = [
    (
        TidyPreview(
            BATCH,
            3,
            1,
            7,
            (),
            (LeftAlone(DarkroomPath(BATCH / "x"), "unknown"),),
            FP,
            True,
        ),
        f"Tidy {BATCH}: 3 photos, 1 video (7 files)",
    ),
    (
        PublishPreview(
            BATCH, Path("/show/x"), 2, 1, (), (), FP, needs_confirmation=True
        ),
        f"Publish {BATCH}: 2 new, 1 already there, 0 clashes",
    ),
    (
        _archive(),
        f"Archive {BATCH}: 2 files, 0 already there, 0 clashes, 0 blocked",
    ),
    (
        RenamePreview(
            BATCH,
            DarkroomPath(BATCH.parent / "2026-10 Hike"),
            _BATCH_NOW,
            NameChange(title="Hike"),
            FP,
            True,
        ),
        "Rename 2026-10 Walk to 2026-10 Hike",
    ),
    (
        RenamePreview(BATCH, BATCH, _BATCH_NOW, NameChange(), FP, False),
        "No change: 2026-10 Walk",
    ),
    (
        NewBatchPreview(
            DarkroomPath(PurePosixPath("Drone/2027/2027-01 Fly")),
            True,
            _BATCH_NEW,
            FP,
            True,
        ),
        "Create batch Drone/2027/2027-01 Fly",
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


def test_the_new_device_is_named() -> None:
    text = _render.preview_text(_PREVIEWS[-1][0], None)
    assert "New device: Drone" in text


def test_an_archive_report_in_text_and_json() -> None:
    report = ArchiveReport(
        path=BATCH,
        archive_path=ARCHIVE,
        archived=1,
        failed=(Failure(DarkroomPath(BATCH / "b.jpg"), "locked"),),
        skipped=2,
        not_reached=3,
        stopped=None,
        kept_folders=(),
        log=Path("/logs/x.log"),
        changed=(DarkroomPath(BATCH.parent),),
    )
    lines = _render.report_text("failed", report).splitlines()
    assert lines[0] == f"failed: Archived {BATCH}: 1 files"
    assert "failed: 1 file(s)" in lines
    assert f"  {BATCH}/b.jpg: locked" in lines
    assert "skipped: 2 clash(es)" in lines
    assert "not reached: 3 file(s)" in lines
    assert "log: " + str(Path("/logs/x.log")) in lines
    data = _render.report_data("archive", "failed", report)
    assert json.loads(json.dumps(data)) == data
    assert data["outcome"] == "failed"
    assert data["archived"] == 1
    assert data["failed"] == [{"file": f"{BATCH}/b.jpg", "reason": "locked"}]
    assert data["changed"] == [BATCH.parent.as_posix()]


def test_each_report_speaks_its_own_terms() -> None:
    tidy = TidyReport(BATCH, 2, 1, 5, (), 0, 0, None, (), None, ())
    publish = PublishReport(BATCH, Path("/show"), 2, 1, (), 0, 0, None, (), None, ())
    rename = RenameReport(BATCH, DarkroomPath(BATCH.parent / "x"), ())
    unchanged = RenameReport(BATCH, BATCH, ())
    created = NewBatchReport(BATCH, ())
    assert _render.report_text("ok", tidy).startswith(
        f"ok: Tidied {BATCH}: 2 photos, 1 video moved (5 files)"
    )
    assert "Published" in _render.report_text("ok", publish)
    assert _render.report_text("ok", rename) == "ok: Renamed 2026-10 Walk to x"
    assert _render.report_text("ok", unchanged) == "ok: No change: 2026-10 Walk"
    assert _render.report_text("ok", created) == f"ok: Created batch {BATCH}"


def test_the_darkroom_is_an_empty_id_and_reads_as_a_name() -> None:
    assert _render.ident(DARKROOM) == ""
    assert _render.ident(BATCH) == BATCH.as_posix()
    assert _render.shown(DARKROOM) == "(darkroom)"
    assert _render.plain(DARKROOM) == ""


def _json_counts(photos: int) -> dict[str, int]:
    return {"photos": photos, "videos": 0, "sidecars": 0, "other": 0, "files": photos}


def test_counts_in_text_name_sidecars_and_all_files() -> None:
    view = FolderView.of(BATCH, FolderKind.BATCH, Counts(84, 1, 12, 2, 131))
    assert (
        "  files here: 84 photos, 1 video, 12 sidecars, 2 other (131 files)"
        in _render.view_text(view, _actions, 0).splitlines()
    )


def test_a_tidy_clash_shows_the_photo_s_files_and_what_is_taken() -> None:
    clash = TidyClash(
        MediaKind.PHOTO,
        (DarkroomPath(BATCH / "a.xmp"), DarkroomPath(BATCH / "a.raf")),
        (
            TakenTarget(
                DarkroomPath(BATCH / "a.raf"),
                DarkroomPath(BATCH / "PHOTOS/a.raf"),
                DarkroomPath(BATCH / "PHOTOS/A.RAF"),
                "taken",
            ),
        ),
    )
    preview = TidyPreview(BATCH, 12, 0, 31, (clash,), (), FP, True)
    lines = _render.preview_text(preview, None).splitlines()
    assert lines[:4] == [
        f"Tidy {BATCH}: 12 photos, 0 videos (31 files), 1 clash",
        "Clashes: 1",
        f"  photo in {BATCH}: a.xmp with a.raf",
        f"    a.raf → {BATCH}/PHOTOS/a.raf (taken: {BATCH}/PHOTOS/A.RAF)",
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
    report = TidyReport(BATCH, 2, 1, 5, (), skipped, 0, None, (), None, ())
    assert line in _render.report_text("ok", report).splitlines()


def _view() -> FolderView:
    photos = FolderView.of(
        DarkroomPath(BATCH / "PHOTOS"), FolderKind.BUCKET, Counts(2, files=2)
    )
    return FolderView.of(
        BATCH, FolderKind.BATCH, Counts(1, files=1), untidy_here=1, children=(photos,)
    )


def _actions(view: FolderView) -> frozenset[Action]:
    return frozenset({Action.OPEN, Action.TIDY})


def test_a_folder_view_in_json_counts_children_beyond_the_depth() -> None:
    data = _render.view_data(_view(), _actions, 0)
    assert data["id"] == BATCH.as_posix()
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
    assert lines[0] == f"{BATCH}  [batch]"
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
        DarkroomPath(BATCH / "sub"),
        FolderKind.SUBFOLDER,
        Counts(),
        untidy_here=below,
    )
    batch = FolderView.of(
        BATCH, FolderKind.BATCH, Counts(), untidy_here=here, children=(child,)
    )
    year = FolderView.of(
        DarkroomPath(BATCH.parent), FolderKind.YEAR, Counts(), children=(batch,)
    )
    lines = _render.view_text(batch, _actions, 0).splitlines()
    marked = [x for x in lines if x.startswith(("  untidy", "  needs attention"))]
    assert marked == ([] if view_line is None else [view_line])
    counts = "0 photos, 0 videos, 0 other (0 files)"
    expected = f"    {BATCH.name}  [batch]  {counts}{tree_mark}"
    assert expected in _render.view_text(year, _actions, 1).splitlines()


def test_an_unrecognised_folder_has_no_counts() -> None:
    view = FolderView.of(
        DarkroomPath(PurePosixPath("Odd")), FolderKind.UNRECOGNISED, None
    )
    data = _render.view_data(view, _actions, 0)
    assert data["files"] is None and data["total"] is None
    assert "not counted" in _render.view_text(view, _actions, 0)
