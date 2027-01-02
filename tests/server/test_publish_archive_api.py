"""Publishing and archiving through the server: preview, start, the report,
the tree afterwards, and the files of a clash.

No file content is lost, except a showroom file the user chose to replace.
"""

import os
import shutil
from pathlib import Path

import pytest

from photo_darkroom_manager.core.adapters import builtin_transfer

from .test_runs_api import ended, run_of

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


def preview(client, action, path=CAMERA):
    return client.post(f"/api/{action}/preview", {"path": path})


def start(client, action, choice, path=CAMERA):
    shown = preview(client, action, path).json()
    return client.post(
        f"/api/{action}/start",
        {"path": path, "fingerprint": shown["fingerprint"], "choice": choice},
    )


def kept_equals_fresh(client) -> bool:
    kept = client.get("/api/darkroom/kept").json()
    return kept == client.get("/api/darkroom").json()


def test_a_publish_preview_holds_both_sides_of_a_clash(client, clash, roots):
    shown = preview(client, "publish").json()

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
    client.get("/api/darkroom")
    before = contents(roots)

    assert start(client, "publish", choice).status == 200
    run = ended(client)

    assert (run["action"], run["phase"]) == ("publish", "finished")
    report = run["report"]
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


def test_stopping_on_a_clash_is_refused_at_start(client, clash, roots):
    shown = preview(client, "publish").json()
    before = contents(roots)

    answer = client.post(
        "/api/publish/start",
        {"path": CAMERA, "fingerprint": shown["fingerprint"], "choice": "stop"},
    )

    assert (answer.status, answer.json()["kind"]) == (409, "StoppedOnClashes")
    assert run_of(client) is None
    assert contents(roots) == before


def test_a_clash_that_changed_is_refused_at_start(client, clash, roots):
    shown = preview(client, "publish").json()
    written = clash.stat().st_mtime_ns
    clash.write_text("an edited a", encoding="utf-8")
    os.utime(clash, ns=(written, written + 10**9))

    answer = client.post(
        "/api/publish/start",
        {"path": CAMERA, "fingerprint": shown["fingerprint"], "choice": "replace"},
    )

    assert (answer.status, answer.json()["kind"]) == (409, "PlanChanged")
    assert run_of(client) is None
    assert clash.read_text(encoding="utf-8") == "an edited a"


def test_an_archive_run_of_a_whole_device_folder(client, camera, roots):
    client.get("/api/darkroom")
    shown = preview(client, "archive").json()
    assert (shown["files"], shown["from_publish"]) == (3, 2)
    before = contents(roots)

    start(client, "archive", "stop")
    run = ended(client)

    assert (run["action"], run["report"]["archived"]) == ("archive", 3)
    assert not camera.exists()
    assert contents(roots) == before
    assert kept_equals_fresh(client)
    assert client.get("/api/whereabouts").json() == []  # the batch went with it


def test_an_archive_run_with_a_clash_and_a_blocker(client, camera, roots):
    write(roots.archive / KEPT / "PUBLISH" / "a.jpg", "another a")
    write(roots.archive / KEPT / "PHOTOS", "in the way")
    shown = preview(client, "archive").json()
    assert [b["holds_back"] for b in shown["blockers"]] == [1]
    assert len(shown["clashes"]) == 1
    client.get("/api/darkroom")
    before = contents(roots)

    start(client, "archive", "skip")
    report = ended(client)["report"]

    assert (report["archived"], report["skipped"]) == (1, 2)
    assert contents(roots) == before
    assert kept_equals_fresh(client)
    (found,) = client.get("/api/whereabouts").json()
    assert found["archive_folder"]["there"] is True


def test_a_folder_of_a_batch_archived_alone(client, camera, roots):
    client.get("/api/darkroom")
    before = contents(roots)

    start(client, "archive", "stop", f"{CAMERA}/PHOTOS")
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
    shown = preview(client, action).json()
    shutil.rmtree(area)

    for answer in (
        preview(client, action),
        client.post(
            f"/api/{action}/start",
            {"path": CAMERA, "fingerprint": shown["fingerprint"], "choice": "stop"},
        ),
    ):
        assert (answer.status, answer.json()["kind"]) == (409, "AreaUnreachable")
    assert run_of(client) is None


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
    client.get("/api/darkroom")
    darkroom_before = sorted(f.read_text() for f in camera.rglob("*") if f.is_file())

    start(client, action, "stop")
    run = ended(client)

    total = 2 if action == "publish" else 3
    report = run["report"]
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

    answer = client.post(f"/api/open-{side}-file", {"path": CAMERA, "name": "a.jpg"})

    assert (answer.status, answer.json()["path"]) == (200, CAMERA)
    (opened,) = viewed
    assert opened.is_relative_to(getattr(roots, root))


@pytest.mark.parametrize("side", ["publish", "album"])
def test_a_name_that_leaves_the_folder_is_refused(client, clash, side):
    for name in ("../a.jpg", "..", str(clash)):
        answer = client.post(f"/api/open-{side}-file", {"path": CAMERA, "name": name})
        assert (answer.status, answer.json()["kind"]) == (409, "NoSuchFile")
