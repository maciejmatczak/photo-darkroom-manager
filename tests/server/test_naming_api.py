"""Starting and renaming a batch through the server."""

import os
import stat
from dataclasses import replace

import pytest

from photo_darkroom_manager.core import open_setup
from photo_darkroom_manager.core.domain.device_names import DeviceNames
from photo_darkroom_manager.core.filesystem import folders

WALK = "2026/2026-10 Walk"
NEW = "/api/new-batch/preview"
RENAME = "/api/rename/preview"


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
    return {"devices": list(devices or ["Camera"]), "date": date, "title": title}


def test_a_batch_is_previewed_created_and_in_the_tree(client, walk, darkroom_root):
    preview = client.post(NEW, new_batch(" camera ", title="")).json()

    assert preview["path"] == "2026/2026-11"
    assert preview["new_batch"] is True
    assert preview["devices"] == preview["adds"] == ["Camera"]
    assert preview["new_devices"] == []
    body = new_batch(title="") | {"fingerprint": preview["fingerprint"]}
    answer = client.post("/api/new-batch/create", body)

    assert answer.json() == {
        "path": "2026/2026-11",
        "new_batch": True,
        "added": ["Camera"],
    }
    assert (darkroom_root / "2026/2026-11/Camera/PUBLISH").is_dir()
    assert "2026/2026-11/Camera" in names(client)


def test_a_title_with_polish_letters_is_created(client, walk, darkroom_root):
    body = new_batch(title="Zażółć")
    preview = client.post(NEW, body).json()
    answer = client.post(
        "/api/new-batch/create", body | {"fingerprint": preview["fingerprint"]}
    )

    assert answer.json()["path"] == "2026/2026-11 Zażółć"
    assert (darkroom_root / "2026/2026-11 Zażółć/Camera/PUBLISH").is_dir()


def test_a_new_device_is_said_and_shows_in_the_tree(client, walk):
    body = new_batch("Drone")
    preview = client.post(NEW, body).json()

    assert preview["new_devices"] == ["Drone"]
    client.post("/api/new-batch/create", body | {"fingerprint": preview["fingerprint"]})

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
    answer = client.post(NEW, body)

    assert answer.status == 409
    assert answer.json()["kind"] == "InvalidName"
    assert answer.json()["part"] == part


def test_a_batch_that_exists_gets_another_device(client, walk, darkroom_root):
    body = new_batch("Camera", "Drone", date="2026-10", title="walk")
    preview = client.post(NEW, body).json()

    assert preview["path"] == WALK
    assert preview["new_batch"] is False
    assert preview["adds"] == ["Drone"]

    answer = client.post(
        "/api/new-batch/create", body | {"fingerprint": preview["fingerprint"]}
    )

    assert answer.json() == {"path": WALK, "new_batch": False, "added": ["Drone"]}
    assert (darkroom_root / WALK / "Drone" / "PUBLISH").is_dir()
    assert f"{WALK}/Drone" in names(client)


def test_a_taken_name_is_refused(client, walk, darkroom_root):
    (darkroom_root / "2026" / "2026-10 Hike").write_text("a file")
    body = {"path": WALK, "date": "2026-10", "title": "Hike"}
    answer = client.post(RENAME, body)

    assert answer.json()["kind"] == "NameTaken"
    assert "2026-10 Hike" in answer.json()["message"]


def test_a_rename_preview_gives_the_name_as_it_reads(client, walk):
    preview = client.post(RENAME, {"path": WALK}).json()

    assert preview["devices"] == ["Camera", "Phone"]
    assert preview["date"] == "2026-10"
    assert preview["title"] == "Walk"
    assert preview["unchanged"] is True


def test_a_blank_title_is_removed_and_the_tree_follows(client, walk, darkroom_root):
    body = {"path": WALK, "date": "2027-01-02", "title": "  "}
    preview = client.post(RENAME, body).json()
    assert preview["new_path"] == "2027/2027-01-02"

    answer = client.post(
        "/api/rename/run", body | {"fingerprint": preview["fingerprint"]}
    )

    assert answer.json() == {"path": WALK, "new_path": "2027/2027-01-02"}
    assert (darkroom_root / "2027/2027-01-02/Camera/a.jpg").read_bytes() == b"a"
    found = names(client)
    assert "2027/2027-01-02" in found and WALK not in found


def test_a_batch_renamed_elsewhere_meanwhile_is_refused(client, walk):
    body = {"path": WALK, "date": "2026-10", "title": "Hike"}
    preview = client.post(RENAME, body).json()
    walk.rename(walk.with_name("2026-10 Other"))

    answer = client.post(
        "/api/rename/run", body | {"fingerprint": preview["fingerprint"]}
    )

    assert answer.status == 409
    assert answer.json()["kind"] == "NoSuchFolder"


def test_a_folder_the_system_keeps_is_said(client, walk, monkeypatch):
    body = {"path": WALK, "date": "2027-01", "title": "Hike"}
    preview = client.post(RENAME, body).json()

    def refuse(old, new):
        raise PermissionError(13, "Access is denied")

    monkeypatch.setattr(os, "rename", refuse)

    answer = client.post(
        "/api/rename/run", body | {"fingerprint": preview["fingerprint"]}
    )

    assert answer.status == 409
    assert answer.json()["kind"] == "FolderNotChanged"
    assert walk.is_dir()
    assert not walk.parents[1].joinpath("2027").exists()


def test_a_new_device_joins_the_settings_and_is_known_at_once(
    client, set_up, darkroom_root, config_dir
):
    for device in ("Camera", "Phone"):
        (darkroom_root / WALK / device).mkdir(parents=True)
    setup = open_setup(config_dir)
    settings = setup.current()
    assert settings is not None
    setup.store(replace(settings, devices=DeviceNames("Camera")))
    body = new_batch("Drone")
    preview = client.post(NEW, body).json()
    assert preview["joins_settings"] == ["Drone"]

    client.post("/api/new-batch/create", body | {"fingerprint": preview["fingerprint"]})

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
    body = {"path": WALK, "devices": ["Camera", "Drone"]}
    preview = client.post("/api/add-devices/preview", body).json()
    assert (preview["new_batch"], preview["adds"]) == (False, ["Drone"])

    answer = client.post(
        "/api/add-devices/run", body | {"fingerprint": preview["fingerprint"]}
    )

    assert answer.json() == {"path": WALK, "new_batch": False, "added": ["Drone"]}
    assert f"{WALK}/Drone" in names(client)
    gone = client.post("/api/add-devices/preview", body | {"path": "2026/2026-12"})
    assert gone.status == 409


@pytest.fixture
def camera_named(set_up, darkroom_root, config_dir):
    """The user names ``Camera``; ``Drone`` is a project folder in a batch."""
    (darkroom_root / WALK / "Camera").mkdir(parents=True)
    (darkroom_root / WALK / "Drone").mkdir()
    setup = open_setup(config_dir)
    settings = setup.current()
    assert settings is not None
    setup.store(replace(settings, devices=DeviceNames("Camera")))


def previewed(client) -> dict:
    body = new_batch("Drone")
    preview = client.post(NEW, body).json()
    return body | {"fingerprint": preview["fingerprint"]}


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

    client.post("/api/new-batch/create", previewed(client))

    assert kinds(client)[f"{WALK}/Drone"] == "device"


@pytest.mark.parametrize(
    ("fault", "kind"),
    [("read only", "SettingsNotWritten"), ("garbled", "SettingsUnreadable")],
)
def test_settings_that_cannot_keep_a_device_stop_a_new_batch(
    client, camera_named, darkroom_root, config_dir, fault, kind
):
    body = previewed(client)
    file = config_dir / "config.yaml"
    if fault == "garbled":
        file.write_text("devices: [")
    else:
        file.chmod(stat.S_IREAD)
    content = file.read_bytes()
    try:
        answer = client.post("/api/new-batch/create", body)
    finally:
        file.chmod(stat.S_IREAD | stat.S_IWRITE)

    assert answer.status == 409
    assert answer.json()["kind"] == kind
    assert file.read_bytes() == content
    assert [p.name for p in (darkroom_root / "2026").iterdir()] == ["2026-10 Walk"]


def test_a_device_stored_before_a_folder_failed_is_known_next(
    client, camera_named, monkeypatch
):
    body = previewed(client)

    def refuse(folder):
        raise PermissionError(13, "Access is denied")

    monkeypatch.setattr(folders, "create", refuse)

    answer = client.post("/api/new-batch/create", body)

    assert answer.json()["kind"] == "FolderNotChanged"
    assert client.get("/api/new-batch/devices").json()["names"] == ["Camera", "Drone"]
    assert kinds(client)[f"{WALK}/Drone"] == "device"
