"""Publishing and archiving through the server: preview, start, the report,
the tree afterwards, and the files of a clash.

No file content is lost, except a showroom file the user chose to replace.
"""

import os
import shutil
from pathlib import Path

import pytest

from photo_darkroom_manager.core.adapters import builtin_transfer

from .asking import (
    archive,
    batches,
    current,
    ended,
    kept_tree,
    looked,
    numbers,
    preview,
    previewed,
    publish,
    read_tree,
    start,
    start_job,
    wait_for,
)

CAMERA = "2026/2026-10 Walk/Camera"
ALBUM = Path("2026/2026-10 Walk")
KEPT = Path("2026/2026-10 Walk/Camera")


def write(path: Path, content: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return path


def contents(roots) -> list[str]:
    """What every file of the three areas holds, wherever it is."""
    return sorted(
        file.read_text(encoding="utf-8")
        for root in (roots.darkroom, roots.showroom, roots.archive)
        for file in root.rglob("*")
        if file.is_file()
    )


@pytest.fixture
def camera(set_up, roots) -> Path:
    camera = roots.darkroom / CAMERA
    write(camera / "PHOTOS" / "a.jpg", "raw a")
    write(camera / "PUBLISH" / "a.jpg", "export a")
    write(camera / "PUBLISH" / "b.jpg", "export b")
    return camera


@pytest.fixture
def clash(camera, roots) -> Path:
    return write(roots.showroom / ALBUM / "a.jpg", "the older a")


CHANGES = {"publish": publish, "archive": archive}


def open_side(client, side: str, name: str):
    what = {"publish": "file_to_publish", "album": "file_in_album"}[side]
    return client.post("/api/open", {"path": CAMERA, "what": what, "name": name})


def kept_equals_fresh(client) -> bool:
    kept = kept_tree(client)
    return numbers(kept) == numbers(read_tree(client))


def test_a_publish_preview_holds_both_sides_of_a_clash(client, clash, roots):
    shown = previewed(client, publish(CAMERA))

    assert shown["new"] == 1
    assert shown["showroom_path"] == str(roots.showroom / ALBUM)
    (found,) = shown["clashes"]
    assert (found["name"], found["taken_by"]) == ("a.jpg", str(clash))
    assert (found["ours"]["size"], found["theirs"]["size"]) == (8, 11)
    assert found["theirs"]["modified"].startswith("20")


@pytest.mark.parametrize(
    ("choice", "published", "replaced", "skipped"),
    [("skip", 1, 0, 1), ("replace", 1, 1, 0)],
)
def test_a_publish_run(client, clash, roots, choice, published, replaced, skipped):
    read_tree(client)
    before = contents(roots)

    assert start(client, publish(CAMERA), choice).status == 200
    job = ended(client)

    assert (job["kind"], job["outcome"]) == ("publish", "done")
    report = job["report"]
    assert (report["published"], report["replaced"], report["skipped"]) == (
        published,
        replaced,
        skipped,
    )
    if replaced:
        before.remove("the older a")
        assert clash.read_text(encoding="utf-8") == "export a"
    assert contents(roots) == before
    assert kept_equals_fresh(client)


def test_stopping_on_a_clash_refuses_the_job(client, clash, roots):
    before = contents(roots)

    assert start(client, publish(CAMERA), "stop").status == 200
    job = ended(client)

    assert (job["outcome"], job["report"]) == ("refused", None)
    assert job["error"]["kind"] == "StoppedOnClashes"
    assert contents(roots) == before


def test_a_clash_that_changed_refuses_the_job(client, clash, roots):
    shown = previewed(client, publish(CAMERA))
    written = clash.stat().st_mtime_ns
    clash.write_text("an edited a", encoding="utf-8")
    os.utime(clash, ns=(written, written + 10**9))

    start_job(client, publish(CAMERA), shown["fingerprint"], "replace")
    job = ended(client)

    assert (job["outcome"], job["error"]["kind"]) == ("refused", "PlanChanged")
    assert clash.read_text(encoding="utf-8") == "an edited a"


def test_an_archive_run_of_a_whole_device_folder(client, camera, roots):
    read_tree(client)
    shown = previewed(client, archive(CAMERA))
    assert (shown["files"], shown["from_publish"]) == (3, 2)
    before = contents(roots)

    start(client, archive(CAMERA))
    job = ended(client)

    assert (job["kind"], job["report"]["archived"]) == ("archive", 3)
    assert not camera.exists()
    assert contents(roots) == before
    assert kept_equals_fresh(client)
    assert batches(kept_tree(client)) == []  # the batch went with it


def test_an_archive_run_with_a_clash_and_a_blocker(client, camera, roots):
    write(roots.archive / KEPT / "PUBLISH" / "a.jpg", "another a")
    write(roots.archive / KEPT / "PHOTOS", "in the way")
    shown = previewed(client, archive(CAMERA))
    assert [b["holds_back"] for b in shown["blockers"]] == [1]
    assert len(shown["clashes"]) == 1
    read_tree(client)
    before = contents(roots)

    start(client, archive(CAMERA), "skip")
    report = ended(client)["report"]

    assert (report["archived"], report["skipped"]) == (1, 2)
    assert contents(roots) == before
    assert kept_equals_fresh(client)
    (found,) = batches(wait_for(client, looked)["tree"])
    assert found["archive_folder"]["there"] is True


def test_a_folder_of_a_batch_archived_alone(client, camera, roots):
    read_tree(client)
    before = contents(roots)

    start(client, archive(f"{CAMERA}/PHOTOS"))
    report = ended(client)["report"]

    assert report["archived"] == 1
    assert report["changed"] == [CAMERA]
    assert not (camera / "PHOTOS").exists()
    assert (camera / "PUBLISH" / "a.jpg").is_file()
    assert contents(roots) == before
    assert kept_equals_fresh(client)


@pytest.mark.parametrize("action", ["publish", "archive"])
def test_an_area_that_is_not_there(client, camera, roots, action):
    area = roots.showroom if action == "publish" else roots.archive
    change = CHANGES[action](CAMERA)
    shown = previewed(client, change)
    shutil.rmtree(area)

    answer = preview(client, change)
    assert (answer.status, answer.json()["kind"]) == (409, "AreaUnreachable")
    assert current(client) is None

    start_job(client, change, shown["fingerprint"])
    job = ended(client)
    assert (job["outcome"], job["error"]["kind"]) == ("refused", "AreaUnreachable")


@pytest.mark.parametrize("action", ["publish", "archive"])
def test_an_area_that_goes_away_during_a_run(
    client, camera, roots, monkeypatch, action
):
    area = roots.showroom if action == "publish" else roots.archive
    move = builtin_transfer._make
    moved = []

    def the_area_goes_after_one_file(*args):
        if moved:
            shutil.rmtree(area, ignore_errors=True)
            if not area.exists():
                area.write_text("a file where the area was", encoding="utf-8")
        moved.append(args)
        return move(*args)

    monkeypatch.setattr(builtin_transfer, "_make", the_area_goes_after_one_file)
    read_tree(client)
    darkroom_before = sorted(f.read_text() for f in camera.rglob("*") if f.is_file())

    start(client, CHANGES[action](CAMERA))
    job = ended(client)

    total = 2 if action == "publish" else 3
    report = job["report"]
    assert len(report["failed"]) == total - 1
    left = [f.read_text() for f in camera.rglob("*") if f.is_file()]
    assert len(left) == len(darkroom_before) - 1
    assert kept_equals_fresh(client)


@pytest.mark.parametrize(
    ("side", "root"), [("publish", "darkroom"), ("album", "showroom")]
)
def test_opening_a_side_of_a_clash(client, clash, roots, monkeypatch, side, root):
    from photo_darkroom_manager.core.adapters.os_external_apps import OsExternalApps

    viewed: list[Path] = []
    monkeypatch.setattr(OsExternalApps, "view_file", lambda _s, p: viewed.append(p))

    answer = open_side(client, side, "a.jpg")

    assert (answer.status, answer.json()["path"]) == (200, CAMERA)
    (opened,) = viewed
    assert opened.is_relative_to(getattr(roots, root))


@pytest.mark.parametrize("side", ["publish", "album"])
def test_a_name_that_leaves_the_folder_is_refused(client, clash, side):
    for name in ("../a.jpg", "..", str(clash)):
        answer = open_side(client, side, name)
        assert (answer.status, answer.json()["kind"]) == (409, "NoSuchFile")
