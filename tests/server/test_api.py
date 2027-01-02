import pytest

from photo_darkroom_manager.core import AppFailed
from photo_darkroom_manager.server import describe_api

WALK = "2026/2026-10 Walk/Camera"
OPENINGS = [
    "/api/open",
    "/api/cull",
    "/api/edit",
    "/api/open-album",
    "/api/open-archive-folder",
]


@pytest.fixture
def walk(set_up, darkroom_root, showroom_root, archive_root):
    """A batch that has an album and an archive folder."""
    (darkroom_root / WALK).mkdir(parents=True)
    (showroom_root / "2026" / "2026-10 Walk").mkdir(parents=True)
    (archive_root / "2026" / "2026-10 Walk" / "Camera").mkdir(parents=True)
    return darkroom_root / WALK


def test_not_set_up(client):
    assert client.get("/api/setup").json() == {
        "ready": False,
        "problems": {},
        "warnings": {},
    }


def test_each_problem_has_its_reason(client, set_up, darkroom_root):
    darkroom_root.rmdir()

    state = client.get("/api/setup").json()

    assert state["ready"] is False
    assert "does not exist" in state["problems"]["darkroom"]


def test_set_up_after_the_start_is_picked_up(client, request):
    assert client.get("/api/setup").json()["ready"] is False

    request.getfixturevalue("set_up")

    assert client.get("/api/setup").json()["ready"] is True
    assert client.get("/api/darkroom").status == 200


def test_tree_with_counts_and_actions(client, set_up, darkroom_root):
    camera = darkroom_root / "2026" / "2026-10 Walk" / "Camera"
    camera.mkdir(parents=True)
    (camera / "a.jpg").write_bytes(b"a")

    tree = client.get("/api/darkroom").json()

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
    answer = client.get("/api/darkroom")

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
    answer = client.post("/api/open", {"path": WALK.lower()})

    assert answer.status == 200
    assert answer.json() == {"path": WALK}  # spelled as on disk
    assert programs.shown == [walk.resolve()]


def test_cull_and_edit_start_their_command(client, walk, programs):
    assert client.post("/api/cull", {"path": WALK}).status == 200
    assert client.post("/api/edit", {"path": WALK}).status == 200

    folder = walk.resolve()
    assert programs.started == [f'cull "{folder}"', f'edit "{folder}"']


def test_open_the_album_and_the_archive_folder(
    client, walk, programs, showroom_root, archive_root
):
    assert client.post("/api/open-album", {"path": WALK}).status == 200
    assert client.post("/api/open-archive-folder", {"path": WALK}).status == 200

    assert programs.shown == [
        showroom_root.resolve() / "2026" / "2026-10 Walk",
        archive_root.resolve() / "2026" / "2026-10 Walk" / "Camera",
    ]


def test_whereabouts(client, walk, archive_root):
    archive_root.rename(archive_root.with_name("away"))
    away = {
        "there": None,
        "problem": f"the archive is not reachable: {archive_root.resolve()}",
    }

    answer = client.get("/api/whereabouts")

    assert answer.status == 200
    assert answer.json() == [
        {
            "path": "2026/2026-10 Walk",
            "album": {"there": True, "problem": None},
            "archive_folder": away,
            "devices": [{"path": WALK, "archive_folder": away}],
        }
    ]


def test_whereabouts_when_not_set_up_is_refused(client):
    assert client.get("/api/whereabouts").status == 409


@pytest.mark.parametrize(
    ("address", "kind"),
    [
        ("/api/open", "NoSuchFolder"),
        ("/api/cull", "NoSuchFolder"),
        ("/api/edit", "NoSuchFolder"),
        ("/api/open-album", "NoAreaFolder"),
        ("/api/open-archive-folder", "NoAreaFolder"),
    ],
)
def test_a_no_is_a_409(client, set_up, programs, address, kind):
    answer = client.post(address, {"path": "2026/2026-11 Lake/Camera"})

    assert answer.status == 409
    assert answer.json()["kind"] == kind
    assert (programs.started, programs.shown) == ([], [])


@pytest.mark.parametrize("address", OPENINGS)
def test_a_program_that_fails_has_its_own_reply(client, walk, programs, address):
    programs.fail = AppFailed(
        "Command exited with code 7", command=("viewer.exe", "x"), exit_code=7
    )

    answer = client.post(address, {"path": WALK})

    assert answer.status == 502
    assert answer.json() == {
        "message": "Command exited with code 7",
        "detail": None,
        "program": "viewer.exe",
        "exit_code": 7,
    }


@pytest.mark.parametrize("address", OPENINGS)
@pytest.mark.parametrize(
    "path",
    ["..", "Camera/../..", "/etc", "C:/Windows", "a\\..\\b", "a//b", "a\0b"],
)
def test_a_path_that_leaves_the_darkroom_is_refused(
    client, set_up, programs, address, path
):
    answer = client.post(address, {"path": path})

    assert answer.status == 422
    assert (programs.started, programs.shown) == ([], [])


@pytest.mark.parametrize("body", ["", "{", "[]", '{"path": 1}', "{}"])
def test_a_broken_request_is_not_a_server_error(client, set_up, body):
    assert client.post("/api/open", body).status == 422


@pytest.mark.parametrize("address", OPENINGS)
def test_nothing_opens_without_the_key(stranger, walk, programs, address):
    assert stranger.post(address, {"path": WALK}).status == 401
    assert (programs.started, programs.shown) == ([], [])


def test_another_origin_cannot_open(client, walk, programs):
    headers = {"Origin": "http://example.test"}

    assert client.post("/api/open", {"path": WALK}, headers).status == 403
    assert programs.shown == []


def test_whereabouts_needs_the_key(stranger, walk):
    assert stranger.get("/api/whereabouts").status == 401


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
