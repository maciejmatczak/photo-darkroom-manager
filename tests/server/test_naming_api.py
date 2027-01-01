"""Starting and renaming a batch through the server."""

import os

import pytest

WALK = "Camera/2026/2026-10 Walk"
NEW = "/api/new-batch/preview"
RENAME = "/api/rename/preview"


@pytest.fixture
def walk(set_up, darkroom_root, client):
    """One batch, in a tree the server has read."""
    (darkroom_root / WALK).mkdir(parents=True)
    (darkroom_root / WALK / "a.jpg").write_bytes(b"a")
    client.get("/api/darkroom")
    return darkroom_root / WALK


def names(client) -> list[str]:
    """Every folder's path in the tree the server keeps."""

    def below(folder):
        return [folder["path"], *[p for c in folder["children"] for p in below(c)]]

    return below(client.get("/api/darkroom/kept").json())


def new_batch(device="Camera", date="2026-11", title="Forest"):
    return {"device": device, "date": date, "title": title}


def test_a_batch_is_previewed_created_and_in_the_tree(client, walk, darkroom_root):
    preview = client.post(NEW, new_batch(" camera ", title="")).json()

    assert preview["path"] == "Camera/2026/2026-11"
    assert preview["device"] == "Camera"
    assert preview["new_device"] is False
    body = new_batch(title="") | {"fingerprint": preview["fingerprint"]}
    answer = client.post("/api/new-batch/create", body)

    assert answer.json() == {"path": "Camera/2026/2026-11"}
    assert (darkroom_root / "Camera/2026/2026-11/PUBLISH").is_dir()
    assert "Camera/2026/2026-11" in names(client)


def test_a_title_with_polish_letters_is_created(client, walk, darkroom_root):
    body = new_batch(title="Zażółć")
    preview = client.post(NEW, body).json()
    answer = client.post(
        "/api/new-batch/create", body | {"fingerprint": preview["fingerprint"]}
    )

    assert answer.json() == {"path": "Camera/2026/2026-11 Zażółć"}
    assert (darkroom_root / "Camera/2026/2026-11 Zażółć/PUBLISH").is_dir()


def test_a_new_device_is_said_and_shows_in_the_tree(client, walk):
    body = new_batch("Drone")
    preview = client.post(NEW, body).json()

    assert preview["new_device"] is True
    client.post("/api/new-batch/create", body | {"fingerprint": preview["fingerprint"]})

    assert "Drone/2026/2026-11 Forest" in names(client)


@pytest.mark.parametrize(
    ("body", "part"),
    [
        (new_batch(date="2026-13"), "date"),
        (new_batch(date=""), "date"),
        (new_batch(title="Trip & Co"), "title"),
        (new_batch(title="x" * 300), "title"),
        (new_batch(device=""), "device"),
        (new_batch(device="a/b"), "device"),
        (new_batch(device="publish"), "device"),
    ],
)
def test_a_name_that_cannot_be_used_says_which_part(client, walk, body, part):
    answer = client.post(NEW, body)

    assert answer.status == 409
    assert answer.json()["kind"] == "InvalidName"
    assert answer.json()["part"] == part


def test_a_taken_name_is_refused(client, walk):
    answer = client.post(NEW, new_batch(date="2026-10", title="walk"))

    assert answer.json()["kind"] == "NameTaken"
    assert "2026-10 Walk" in answer.json()["message"]


def test_a_rename_preview_gives_the_name_as_it_reads(client, walk):
    preview = client.post(RENAME, {"path": WALK}).json()

    assert preview["device"] == "Camera"
    assert preview["date"] == "2026-10"
    assert preview["title"] == "Walk"
    assert preview["unchanged"] is True


def test_a_blank_title_is_removed_and_the_tree_follows(client, walk, darkroom_root):
    body = {"path": WALK, "date": "2027-01-02", "title": "  "}
    preview = client.post(RENAME, body).json()
    assert preview["new_path"] == "Camera/2027/2027-01-02"

    answer = client.post(
        "/api/rename/run", body | {"fingerprint": preview["fingerprint"]}
    )

    assert answer.json() == {"path": WALK, "new_path": "Camera/2027/2027-01-02"}
    assert (darkroom_root / "Camera/2027/2027-01-02/a.jpg").read_bytes() == b"a"
    found = names(client)
    assert "Camera/2027/2027-01-02" in found and WALK not in found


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
