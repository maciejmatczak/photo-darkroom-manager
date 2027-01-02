"""Starting and renaming a batch through the server."""

import os
import stat
from dataclasses import replace

import pytest

from photo_darkroom_manager.core import open_core
from photo_darkroom_manager.core.application.starting_batch import StartingBatch
from photo_darkroom_manager.core.domain.device_names import DeviceNames
from photo_darkroom_manager.core.filesystem import folders

from .asking import ended, preview, previewed, run, start_job

WALK = "2026/2026-10 Walk"


@pytest.fixture
def walk(set_up, darkroom_root, client):
    """One batch of two devices, in a tree the server has read."""
    for device in ("Camera", "Phone"):
        (darkroom_root / WALK / device).mkdir(parents=True)
    (darkroom_root / WALK / "Camera" / "a.jpg").write_bytes(b"a")
    client.get("/api/darkroom")
    return darkroom_root / WALK


def names(client) -> list[str]:
    """Every folder's path in the tree the server keeps."""

    def below(folder):
        return [folder["path"], *[p for c in folder["children"] for p in below(c)]]

    return below(client.get("/api/darkroom/kept").json())


def new_batch(*devices, date="2026-11", title="Forest"):
    return {
        "kind": "new_batch",
        "devices": list(devices or ["Camera"]),
        "date": date,
        "title": title,
    }


def rename(**typed):
    return {"kind": "rename", "path": WALK} | typed


def add_devices(*devices, path=WALK):
    return {"kind": "add_devices", "path": path, "devices": list(devices)}


def carried_out(client, change, shown) -> dict:
    """The job of what was previewed, once it has ended."""
    answer = start_job(client, change, shown["fingerprint"])
    assert answer.status == 200, answer.text
    return ended(client, answer.json()["id"])


def test_a_batch_is_previewed_created_and_in_the_tree(client, walk, darkroom_root):
    shown = previewed(client, new_batch(" camera ", title=""))

    assert shown["path"] == "2026/2026-11"
    assert shown["new_batch"] is True
    assert shown["devices"] == shown["adds"] == ["Camera"]
    assert shown["new_devices"] == []
    job = carried_out(client, new_batch(title=""), shown)

    assert (job["kind"], job["outcome"]) == ("new_batch", "done")
    assert (job["path"], job["name"]) == ("2026/2026-11", "2026-11")
    assert job["report"] == {
        "path": "2026/2026-11",
        "new_batch": True,
        "added": ["Camera"],
    }
    assert (darkroom_root / "2026/2026-11/Camera/PUBLISH").is_dir()
    assert "2026/2026-11/Camera" in names(client)


def test_a_title_with_polish_letters_is_created(client, walk, darkroom_root):
    job = run(client, new_batch(title="Zażółć"))

    assert job["path"] == "2026/2026-11 Zażółć"
    assert (darkroom_root / "2026/2026-11 Zażółć/Camera/PUBLISH").is_dir()


def test_a_new_device_is_said_and_shows_in_the_tree(client, walk):
    change = new_batch("Drone")
    shown = previewed(client, change)

    assert shown["new_devices"] == ["Drone"]
    carried_out(client, change, shown)

    assert "2026/2026-11 Forest/Drone" in names(client)


@pytest.mark.parametrize(
    ("body", "part"),
    [
        (new_batch(date="2026-13"), "date"),
        (new_batch(date=""), "date"),
        (new_batch(title="Trip & Co"), "title"),
        (new_batch(title="x" * 300), "title"),
        (new_batch(""), "device"),
        (new_batch("a/b"), "device"),
        (new_batch("Camera", "publish"), "device"),
    ],
)
def test_a_name_that_cannot_be_used_says_which_part(client, walk, body, part):
    answer = preview(client, body)

    assert answer.status == 409
    assert answer.json()["kind"] == "InvalidName"
    assert answer.json()["part"] == part


@pytest.mark.parametrize(
    ("body", "part"),
    [(new_batch(title="Trip & Co"), "title"), (new_batch("a/b"), "device")],
)
def test_a_job_of_a_name_that_cannot_be_used_says_which_part(client, walk, body, part):
    # The date is read from what was sent; the core judges the rest in the job.
    assert start_job(client, body, "f").status == 200

    job = ended(client)

    assert (job["outcome"], job["path"], job["name"]) == ("refused", None, None)
    assert (job["error"]["kind"], job["error"]["part"]) == ("InvalidName", part)


def test_a_date_that_cannot_be_read_makes_no_job(client, walk):
    answer = start_job(client, new_batch(date="2026-13"), "f")

    assert (answer.status, answer.json()["part"]) == (409, "date")
    assert client.get("/api/jobs/current").json() is None


def test_a_batch_that_exists_gets_another_device(client, walk, darkroom_root):
    change = new_batch("Camera", "Drone", date="2026-10", title="walk")
    shown = previewed(client, change)

    assert shown["path"] == WALK
    assert shown["new_batch"] is False
    assert shown["adds"] == ["Drone"]

    report = carried_out(client, change, shown)["report"]

    assert report == {"path": WALK, "new_batch": False, "added": ["Drone"]}
    assert (darkroom_root / WALK / "Drone" / "PUBLISH").is_dir()
    assert f"{WALK}/Drone" in names(client)


def test_a_taken_name_is_refused(client, walk, darkroom_root):
    (darkroom_root / "2026" / "2026-10 Hike").write_text("a file")
    answer = preview(client, rename(date="2026-10", title="Hike"))

    assert answer.json()["kind"] == "NameTaken"
    assert "2026-10 Hike" in answer.json()["message"]


def test_a_rename_preview_gives_the_name_as_it_reads(client, walk):
    shown = previewed(client, rename())

    assert shown["devices"] == ["Camera", "Phone"]
    assert shown["date"] == "2026-10"
    assert shown["title"] == "Walk"
    assert shown["unchanged"] is True


def test_a_blank_title_is_removed_and_the_tree_follows(client, walk, darkroom_root):
    change = rename(date="2027-01-02", title="  ")
    shown = previewed(client, change)
    assert shown["new_path"] == "2027/2027-01-02"

    job = carried_out(client, change, shown)

    assert (job["kind"], job["path"], job["name"]) == ("rename", WALK, "2026-10 Walk")
    assert job["report"] == {"path": WALK, "new_path": "2027/2027-01-02"}
    assert (darkroom_root / "2027/2027-01-02/Camera/a.jpg").read_bytes() == b"a"
    found = names(client)
    assert "2027/2027-01-02" in found and WALK not in found


def test_a_batch_renamed_elsewhere_meanwhile_is_refused(client, walk):
    change = rename(date="2026-10", title="Hike")
    shown = previewed(client, change)
    walk.rename(walk.with_name("2026-10 Other"))

    job = carried_out(client, change, shown)

    assert (job["outcome"], job["error"]["kind"]) == ("refused", "NoSuchFolder")


def test_a_folder_the_system_keeps_is_said(client, walk, monkeypatch):
    change = rename(date="2027-01", title="Hike")
    shown = previewed(client, change)

    def refuse(old, new):
        raise PermissionError(13, "Access is denied")

    monkeypatch.setattr(os, "rename", refuse)

    job = carried_out(client, change, shown)

    assert job["outcome"] == "failed"
    assert job["error"] == {
        "kind": "FolderNotChanged",
        "message": "Access is denied",
        "part": None,
    }
    assert walk.is_dir()
    assert not walk.parents[1].joinpath("2027").exists()


def test_a_new_device_joins_the_settings_and_is_known_at_once(
    client, set_up, darkroom_root, config_dir
):
    for device in ("Camera", "Phone"):
        (darkroom_root / WALK / device).mkdir(parents=True)
    setup = open_core(config_dir).settings
    settings = setup.current()
    assert settings is not None
    setup.store(replace(settings, devices=DeviceNames("Camera")))
    change = new_batch("Drone")
    shown = previewed(client, change)
    assert shown["joins_settings"] == ["Drone"]

    carried_out(client, change, shown)

    stored = setup.current()
    assert stored is not None and stored.devices == DeviceNames("Camera, Drone")
    (year,) = client.get("/api/darkroom/kept").json()["children"]
    kinds = {
        child["path"]: child["kind"]
        for batch in year["children"]
        for child in batch["children"]
    }
    assert kinds == {
        f"{WALK}/Camera": "device",
        f"{WALK}/Phone": "project",
        "2026/2026-11 Forest/Drone": "device",
    }


def test_devices_are_added_to_a_batch_by_its_path(client, walk, darkroom_root):
    known = client.get("/api/new-batch/devices").json()
    assert known == {"names": ["Camera", "Phone"], "main": None}
    change = add_devices("Camera", "Drone")
    shown = previewed(client, change)
    assert (shown["new_batch"], shown["adds"]) == (False, ["Drone"])

    job = carried_out(client, change, shown)

    assert (job["kind"], job["path"]) == ("add_devices", WALK)
    assert job["report"] == {"path": WALK, "new_batch": False, "added": ["Drone"]}
    assert f"{WALK}/Drone" in names(client)
    gone = preview(client, add_devices("Drone", path="2026/2026-12"))
    assert gone.status == 409


@pytest.fixture
def camera_named(set_up, darkroom_root, config_dir):
    """The user names ``Camera``; ``Drone`` is a project folder in a batch."""
    (darkroom_root / WALK / "Camera").mkdir(parents=True)
    (darkroom_root / WALK / "Drone").mkdir()
    setup = open_core(config_dir).settings
    settings = setup.current()
    assert settings is not None
    setup.store(replace(settings, devices=DeviceNames("Camera")))


def kinds(client) -> dict:
    (year,) = client.get("/api/darkroom/kept").json()["children"]
    return {
        child["path"]: child["kind"]
        for batch in year["children"]
        for child in batch["children"]
    }


def test_a_folder_in_another_batch_becomes_the_new_device_s(client, camera_named):
    client.get("/api/darkroom")
    assert kinds(client)[f"{WALK}/Drone"] == "project"

    run(client, new_batch("Drone"))

    assert kinds(client)[f"{WALK}/Drone"] == "device"


@pytest.mark.parametrize(
    ("fault", "kind"),
    [("read only", "SettingsNotWritten"), ("garbled", "SettingsUnreadable")],
)
def test_settings_that_cannot_keep_a_device_stop_a_new_batch(
    client, camera_named, darkroom_root, config_dir, fault, kind, monkeypatch
):
    change = new_batch("Drone")
    shown = previewed(client, change)
    file = config_dir / "config.yaml"
    broken: list[bytes] = []
    store = StartingBatch._store_devices

    def broken_after_planning(starting, devices):
        if fault == "garbled":
            file.write_text("devices: [")
        else:
            file.chmod(stat.S_IREAD)
        broken.append(file.read_bytes())
        return store(starting, devices)

    monkeypatch.setattr(StartingBatch, "_store_devices", broken_after_planning)
    try:
        job = carried_out(client, change, shown)
    finally:
        file.chmod(stat.S_IREAD | stat.S_IWRITE)

    assert (job["outcome"], job["error"]["kind"]) == ("refused", kind)
    assert [file.read_bytes()] == broken
    assert [p.name for p in (darkroom_root / "2026").iterdir()] == ["2026-10 Walk"]


def test_settings_broken_after_the_preview_refuse_the_start(
    client, camera_named, darkroom_root, config_dir
):
    change = new_batch("Drone")
    shown = previewed(client, change)
    (config_dir / "config.yaml").write_text("devices: [")

    answer = start_job(client, change, shown["fingerprint"])

    assert (answer.status, answer.json()["kind"]) == (409, "NotReady")
    assert [p.name for p in (darkroom_root / "2026").iterdir()] == ["2026-10 Walk"]


def test_a_device_stored_before_a_folder_failed_is_known_next(
    client, camera_named, monkeypatch
):
    change = new_batch("Drone")
    shown = previewed(client, change)

    def refuse(folder):
        raise PermissionError(13, "Access is denied")

    monkeypatch.setattr(folders, "create", refuse)

    job = carried_out(client, change, shown)

    assert (job["outcome"], job["error"]["kind"]) == ("failed", "FolderNotChanged")
    assert client.get("/api/new-batch/devices").json()["names"] == ["Camera", "Drone"]
    assert kinds(client)[f"{WALK}/Drone"] == "device"
