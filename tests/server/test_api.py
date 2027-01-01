from photo_darkroom_manager.server import describe_api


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
    batch = darkroom_root / "Camera" / "2026" / "2026-10 Walk"
    batch.mkdir(parents=True)
    (batch / "a.jpg").write_bytes(b"a")

    tree = client.get("/api/darkroom").json()

    device = tree["children"][0]
    walk = device["children"][0]["children"][0]
    assert tree["total"] == {
        "photos": 1,
        "videos": 0,
        "sidecars": 0,
        "other": 0,
        "files": 1,
    }
    assert tree["untidy_total"] == 1
    assert walk["path"] == "Camera/2026/2026-10 Walk"
    assert walk["kind"] == "batch"
    assert walk["name"] == "2026-10 Walk"
    assert tree["name"] == ""
    assert sorted(device["actions"]) == ["new_batch", "open"]
    # No cull or edit command is set.
    assert sorted(walk["actions"]) == [
        "archive",
        "open",
        "publish",
        "rename",
        "tidy",
    ]


def test_a_refusal_has_its_kind_and_message(client):
    answer = client.get("/api/darkroom")

    assert answer.status == 409
    assert answer.json() == {
        "kind": "NotReady",
        "message": "settings: not set up yet",
    }


def test_every_reply_field_is_described_as_sent():
    """An optional field in the page's types would hide a rename."""
    for name, schema in describe_api()["components"]["schemas"].items():
        properties = schema.get("properties", {})
        assert schema.get("required", []) == list(properties), name
