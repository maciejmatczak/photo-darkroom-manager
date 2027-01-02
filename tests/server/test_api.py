import threading

import pytest

from photo_darkroom_manager.core import AppFailed, open_core
from photo_darkroom_manager.core.application.overview import Overview
from photo_darkroom_manager.core.domain.folder_view import FolderView
from photo_darkroom_manager.server import describe_api, start_server

from .asking import (
    batches,
    get_tree,
    looked,
    numbers,
    read_tree,
    refresh,
    wait_for,
)

WALK = "2026/2026-10 Walk/Camera"
OPENINGS = ["folder", "cull", "edit", "album", "archive_folder"]


def open_it(client, what: str, path: str = WALK, headers=None):
    return client.post("/api/open", {"path": path, "what": what}, headers)


def setup_state(client) -> dict:
    return client.get("/api/settings").json()["setup"]


@pytest.fixture
def walk(set_up, darkroom_root, showroom_root, archive_root):
    """A batch that has an album and an archive folder."""
    (darkroom_root / WALK).mkdir(parents=True)
    (showroom_root / "2026" / "2026-10 Walk").mkdir(parents=True)
    (archive_root / "2026" / "2026-10 Walk" / "Camera").mkdir(parents=True)
    return darkroom_root / WALK


def test_not_set_up(client):
    assert setup_state(client) == {
        "ready": False,
        "problems": {},
        "warnings": {},
    }


def test_each_problem_has_its_reason(client, set_up, darkroom_root):
    darkroom_root.rmdir()

    state = setup_state(client)

    assert state["ready"] is False
    assert "does not exist" in state["problems"]["darkroom"]


def test_set_up_after_the_start_is_picked_up(client, request):
    assert setup_state(client)["ready"] is False

    request.getfixturevalue("set_up")

    assert setup_state(client)["ready"] is True
    assert read_tree(client)["kind"] == "darkroom"


def test_tree_with_counts_and_actions(client, set_up, darkroom_root):
    camera = darkroom_root / "2026" / "2026-10 Walk" / "Camera"
    camera.mkdir(parents=True)
    (camera / "a.jpg").write_bytes(b"a")

    tree = read_tree(client)

    year = tree["children"][0]
    walk = year["children"][0]
    camera = walk["children"][0]
    assert tree["total"] == {
        "photos": 1,
        "videos": 0,
        "sidecars": 0,
        "other": 0,
        "files": 1,
    }
    assert tree["untidy_total"] == 1
    assert [year["kind"], walk["kind"], camera["kind"]] == ["year", "batch", "device"]
    assert camera["path"] == "2026/2026-10 Walk/Camera"
    assert (camera["name"], camera["title"]) == ("Camera", "2026-10 Walk / Camera")
    assert (walk["name"], walk["title"]) == ("2026-10 Walk", "2026-10 Walk")
    assert tree["name"] == ""
    assert sorted(tree["actions"]) == ["new_batch", "open"]
    assert sorted(walk["actions"]) == [
        "add_device",
        "archive",
        "open",
        "publish",
        "rename",
        "tidy",
    ]
    assert sorted(camera["actions"]) == [
        "archive",
        "cull",
        "edit",
        "open",
        "publish",
        "tidy",
    ]


def test_a_refusal_has_its_kind_and_message(client):
    answer = get_tree(client)

    assert answer.status == 409
    assert answer.json() == {
        "kind": "NotReady",
        "message": "settings: not set up yet",
        "part": None,
    }


def test_every_reply_field_is_described_as_sent():
    """An optional field in the page's types would hide a rename."""
    for name, schema in describe_api()["components"]["schemas"].items():
        properties = schema.get("properties", {})
        assert schema.get("required", []) == list(properties), name


def test_open_shows_the_folder(client, walk, programs):
    answer = open_it(client, "folder", WALK.lower())

    assert answer.status == 200
    assert answer.json() == {"path": WALK}  # spelled as on disk
    assert programs.shown == [walk.resolve()]


def test_cull_and_edit_start_their_command(client, walk, programs):
    assert open_it(client, "cull").status == 200
    assert open_it(client, "edit").status == 200

    folder = walk.resolve()
    assert programs.started == [f'cull "{folder}"', f'edit "{folder}"']


def test_open_the_album_and_the_archive_folder(
    client, walk, programs, showroom_root, archive_root
):
    assert open_it(client, "album").status == 200
    assert open_it(client, "archive_folder").status == 200

    assert programs.shown == [
        showroom_root.resolve() / "2026" / "2026-10 Walk",
        archive_root.resolve() / "2026" / "2026-10 Walk" / "Camera",
    ]


def test_the_tree_says_which_batches_have_an_album_and_an_archive_folder(
    client, walk, archive_root
):
    archive_root.rename(archive_root.with_name("away"))
    away = {
        "there": None,
        "problem": f"the archive is not reachable: {archive_root.resolve()}",
    }
    refresh(client)

    tree = wait_for(client, looked)["tree"]

    (batch,) = batches(tree)
    assert batch["album"] == {"there": True, "problem": None}
    assert batch["archive_folder"] == away
    (camera,) = batch["children"]
    assert (camera["album"], camera["archive_folder"]) == (None, away)
    assert (tree["album"], tree["archive_folder"]) == (None, None)


def test_a_folder_of_the_tree_to_a_depth(client, walk):
    read_tree(client)

    alone = get_tree(client, "?path=2026&depth=0").json()["tree"]
    batch = get_tree(client, "?path=2026/2026-10%20walk&depth=1").json()["tree"]

    assert (alone["path"], alone["children"], alone["child_count"]) == ("2026", [], 1)
    (camera,) = batch["children"]
    assert (camera["path"], camera["children"]) == (WALK, [])
    assert "rename" in batch["actions"] and "cull" in camera["actions"]


@pytest.mark.parametrize(
    ("query", "status"),
    [("?path=2027", 409), ("?path=..", 422), ("?depth=-1", 422), ("?depth=x", 422)],
)
def test_a_folder_of_the_tree_that_cannot_be_given(client, walk, query, status):
    read_tree(client)

    assert get_tree(client, query).status == status


def test_the_tree_is_answered_while_it_is_still_being_read(
    client_of, config_dir, page, walk, monkeypatch
):
    inside, release = threading.Event(), threading.Event()
    read = Overview.folder

    def slow(overview, path):
        inside.set()
        assert release.wait(30)
        return read(overview, path)

    monkeypatch.setattr(Overview, "folder", slow)
    server = start_server(open_core(config_dir), page)
    try:
        client = client_of(server)
        client.open_with_key()
        assert inside.wait(30)  # read from the start, unasked

        first = get_tree(client).json()

        assert (first["tree"], first["reading"]) == (None, True)
        assert first["problem"] is None
        assert refresh(client).status == 202
        release.set()
        assert numbers(read_tree(client))["total"]["files"] == 0
    finally:
        release.set()
        server.stop()


def test_a_darkroom_that_cannot_be_read_keeps_what_was_known(client, walk, monkeypatch):
    before = read_tree(client)

    def broken(overview, path):
        raise OSError("the drive is asleep")

    monkeypatch.setattr(Overview, "folder", broken)
    refresh(client)

    known = wait_for(client, lambda known: not known["reading"])

    assert known["problem"] == "the drive is asleep"
    assert numbers(known["tree"]) == numbers(before)


def test_what_is_refreshed_must_be_in_the_darkroom(client, walk):
    assert refresh(client, "../x").status == 422
    assert client.post("/api/darkroom/refresh", {}).status == 202


def test_the_devices_that_are_known(client, walk):
    assert client.get("/api/devices").json() == {"names": ["Camera"], "main": None}


@pytest.mark.parametrize(
    "address",
    [
        "/api/setup",
        "/api/darkroom",
        "/api/darkroom/kept",
        "/api/whereabouts",
        "/api/new-batch/devices",
        "/api/settings/save",
        "/api/open-album",
        "/api/open-archive-folder",
        "/api/open-publish-file",
        "/api/open-album-file",
        "/api/cull",
        "/api/edit",
    ],
)
def test_a_route_that_was_replaced_is_gone(client, walk, address):
    assert client.get(address).status in (404, 405)
    assert client.post(address, {"path": WALK}).status in (404, 405)


@pytest.mark.parametrize(
    ("what", "kind"),
    [
        ("folder", "NoSuchFolder"),
        ("cull", "NoSuchFolder"),
        ("edit", "NoSuchFolder"),
        ("album", "NoAreaFolder"),
        ("archive_folder", "NoAreaFolder"),
    ],
)
def test_a_no_is_a_409(client, set_up, programs, what, kind):
    answer = open_it(client, what, "2026/2026-11 Lake/Camera")

    assert answer.status == 409
    assert answer.json()["kind"] == kind
    assert (programs.started, programs.shown) == ([], [])


@pytest.mark.parametrize("what", ["file_to_publish", "file_in_album"])
def test_a_side_of_a_clash_without_its_name_is_not_a_request(client, walk, what):
    assert open_it(client, what).status == 422


@pytest.mark.parametrize("what", OPENINGS)
def test_a_program_that_fails_has_its_own_reply(client, walk, programs, what):
    programs.fail = AppFailed(
        "Command exited with code 7", command=("viewer.exe", "x"), exit_code=7
    )

    answer = open_it(client, what)

    assert answer.status == 502
    assert answer.json() == {
        "message": "Command exited with code 7",
        "detail": None,
        "program": "viewer.exe",
        "exit_code": 7,
    }


@pytest.mark.parametrize("what", OPENINGS)
@pytest.mark.parametrize(
    "path",
    ["..", "Camera/../..", "/etc", "C:/Windows", "a\\..\\b", "a//b", "a\0b"],
)
def test_a_path_that_leaves_the_darkroom_is_refused(
    client, set_up, programs, what, path
):
    answer = open_it(client, what, path)

    assert answer.status == 422
    assert (programs.started, programs.shown) == ([], [])


@pytest.mark.parametrize(
    "body",
    [
        "",
        "{",
        "[]",
        '{"path": 1, "what": "folder"}',
        "{}",
        '{"path": "2026"}',
        '{"path": "2026", "what": "everything"}',
    ],
)
def test_a_broken_request_is_not_a_server_error(client, set_up, body):
    assert client.post("/api/open", body).status == 422


@pytest.mark.parametrize("what", OPENINGS)
def test_nothing_opens_without_the_key(stranger, walk, programs, what):
    assert open_it(stranger, what).status == 401
    assert (programs.started, programs.shown) == ([], [])


def test_another_origin_cannot_open(client, walk, programs):
    headers = {"Origin": "http://example.test"}

    assert open_it(client, "folder", headers=headers).status == 403
    assert programs.shown == []


def test_the_darkroom_needs_the_key(stranger, walk):
    assert get_tree(stranger).status == 401
    assert refresh(stranger).status == 401


@pytest.mark.parametrize(
    "address",
    [
        *(f"/api/{name}/preview" for name in ("tidy", "publish", "archive")),
        *(f"/api/{name}/start" for name in ("tidy", "publish", "archive")),
        "/api/new-batch/preview",
        "/api/new-batch/create",
        "/api/rename/preview",
        "/api/rename/run",
        "/api/add-devices/preview",
        "/api/add-devices/run",
        "/api/run/stop",
        "/api/run/dismiss",
    ],
)
def test_a_change_has_no_request_of_its_own(client, walk, address):
    assert client.post(address, {"path": WALK}).status in (404, 405)


def test_the_tree_for_one_device(client, walk, darkroom_root):
    (darkroom_root / "2026" / "2026-10 Walk" / "Phone").mkdir()
    (darkroom_root / "2026" / "2026-09 Lake" / "Phone").mkdir(parents=True)
    read_tree(client)

    reply = get_tree(client, "?device=camera").json()

    (year,) = reply["tree"]["children"]
    (entry,) = year["children"]
    assert (entry["path"], entry["kind"]) == (WALK, "device")
    batch = entry["batch"]
    assert (batch["path"], batch["title"]) == ("2026/2026-10 Walk", "2026-10 Walk")
    assert "rename" in batch["actions"]
    assert [c["name"] for c in batch["children"]] == ["Camera", "Phone"]
    assert (reply["found"], reply["hidden"]) == (1, 1)
    assert reply["devices"] == ["Camera", "Phone"]

    whole = get_tree(client, "?device=").json()
    assert (whole["found"], whole["hidden"]) == (0, 0)
    assert whole["devices"] == reply["devices"]
    assert whole["tree"]["children"][0]["children"][0]["batch"] is None
    assert whole["version"] == reply["version"]


def test_a_device_nobody_has_sees_an_empty_tree(client, walk):
    read_tree(client)

    reply = get_tree(client, "?device=Drone&depth=2")

    assert reply.status == 200
    assert reply.json()["tree"]["children"] == []
    assert (reply.json()["found"], reply.json()["hidden"]) == (0, 1)


def test_a_folder_that_is_not_the_devices_cannot_be_given(client, walk):
    read_tree(client)

    assert (
        get_tree(client, f"?path={WALK.replace(' ', '%20')}&device=Phone").status == 409
    )


def test_a_folder_that_cannot_be_read_says_so(client, walk, monkeypatch):
    read = Overview.folder
    read_tree(client)

    def unread(overview, path):
        tree = read(overview, path)
        (year,) = tree.children
        (batch,) = year.children
        broken = FolderView.of(batch.path, batch.kind, None, problem="no permission")
        return tree.replaced(broken)

    monkeypatch.setattr(Overview, "folder", unread)

    tree = read_tree(client)

    (batch,) = tree["children"][0]["children"]
    assert batch["problem"] == "no permission"
    assert batch["total"] is not None  # it was known before
    assert tree["unread"] == [{"path": "2026/2026-10 Walk", "reason": "no permission"}]
