"""The settings screen's requests, on a real core over temporary folders."""

import stat
import threading
import time

import pytest
import yaml

from photo_darkroom_manager.core import SettingTexts, open_setup
from photo_darkroom_manager.core.adapters import builtin_transfer
from photo_darkroom_manager.core.adapters.yaml_settings_store import (
    YamlSettingsStore,
)

WALK = "2026/2026-10 Walk/Camera"


@pytest.fixture
def texts(roots):
    return {
        "darkroom": str(roots.darkroom),
        "showroom": str(roots.showroom),
        "archive": str(roots.archive),
        "cull_command": 'cull "{folder}"',
        "edit_command": "",
        "transfer": "builtin",
        "devices": "Camera, Phone",
    }


@pytest.fixture
def walk(darkroom_root):
    camera = darkroom_root / WALK
    camera.mkdir(parents=True)
    for name in ("a.jpg", "b.jpg"):
        (camera / name).write_text(name)
    return camera


def save(client, texts):
    return client.post("/api/settings/save", texts)


def actions_of_walk(client):
    tree = client.get("/api/darkroom").json()
    return tree["children"][0]["children"][0]["children"][0]["actions"]


def test_the_form_of_a_first_set_up(client, config_dir):
    form = client.get("/api/settings").json()

    assert form["stored"] is False and form["unreadable"] is None
    assert form["texts"]["darkroom"] == ""
    assert form["file"] == str(config_dir / "config.yaml")
    assert form["can_choose_folder"] is False


def test_check_names_each_field_and_writes_nothing(client, texts, config_dir):
    checked = client.post(
        "/api/settings/check",
        texts | {"showroom": "relative", "cull_command": "x {no}"},
    ).json()

    assert list(checked["problems"]) == ["showroom"]
    assert list(checked["warnings"]) == ["cull_command"]
    assert not config_dir.exists()


def test_look_answers_for_one_area(client, texts, tmp_path):
    body = {"area": "archive", "texts": texts | {"archive": str(tmp_path / "gone")}}

    found = client.post("/api/settings/look", body).json()

    assert found["problem"] is None and "not there now" in found["warning"]


def test_a_first_save_sets_the_app_up(client, texts, walk):
    saved = save(client, texts).json()

    assert saved["saved"] is True and saved["darkroom_changed"] is True
    assert client.get("/api/setup").json()["ready"] is True
    assert "cull" in actions_of_walk(client)
    assert "edit" not in actions_of_walk(client)


def test_a_save_with_problems_writes_nothing(client, texts, config_dir):
    saved = save(client, texts | {"darkroom": ""}).json()

    assert saved["saved"] is False and "darkroom" in saved["problems"]
    assert not config_dir.exists()


def test_the_next_requests_use_the_new_settings(client, texts, walk, tmp_path):
    save(client, texts)
    assert "cull" in actions_of_walk(client)

    saved = save(client, texts | {"cull_command": ""}).json()

    assert saved["darkroom_changed"] is False
    assert "cull" not in actions_of_walk(client)

    other = tmp_path / "other"
    (other / "Phone").mkdir(parents=True)
    saved = save(client, texts | {"darkroom": str(other)}).json()

    assert saved["darkroom_changed"] is True
    for address in ("/api/darkroom/kept", "/api/darkroom"):
        tree = client.get(address).json()
        assert [c["name"] for c in tree["children"]] == ["Phone"]


def test_saving_picks_up_what_was_changed_elsewhere(client, texts, walk, config_dir):
    save(client, texts)
    assert "cull" in actions_of_walk(client)
    file = config_dir / "config.yaml"
    data = yaml.safe_load(file.read_text())
    del data["cull_command"]
    file.write_text(yaml.safe_dump(data))

    save(client, texts | {"cull_command": ""})

    assert "cull" not in actions_of_walk(client)


def test_a_file_that_cannot_be_written_is_said(client, texts, config_dir):
    save(client, texts)
    file = config_dir / "config.yaml"
    content = file.read_bytes()
    file.chmod(stat.S_IREAD)
    try:
        answer = save(client, texts | {"cull_command": "other"})
    finally:
        file.chmod(stat.S_IREAD | stat.S_IWRITE)

    assert answer.status == 409
    assert answer.json()["kind"] == "SettingsNotWritten"
    assert file.read_bytes() == content


@pytest.fixture
def held_transfer(monkeypatch):
    """The transfer waits before each file until the event is set."""
    release = threading.Event()
    move = builtin_transfer._make

    def held_back(*args):
        assert release.wait(30)
        return move(*args)

    monkeypatch.setattr(builtin_transfer, "_make", held_back)
    yield release
    release.set()


def test_saving_during_a_run_is_refused(client, texts, walk, held_transfer):
    save(client, texts)
    preview = client.post("/api/tidy/preview", {"path": WALK}).json()
    client.post(
        "/api/tidy/start",
        {"path": WALK, "fingerprint": preview["fingerprint"], "choice": "stop"},
    )

    answer = save(client, texts | {"cull_command": ""})

    assert answer.status == 409
    assert answer.json()["kind"] == "RunInProgress"
    assert "tidy" in answer.json()["message"]
    held_transfer.set()


def test_saving_during_another_programs_run_is_refused(client, texts, server):
    save(client, texts)
    setup = open_setup()  # another process's view of the same run lock

    with setup.run_lock.held("archive"):
        answer = save(client, texts | {"cull_command": ""})
        going_on = client.get("/api/run-going-on").json()

    assert answer.json()["kind"] == "RunInProgress"
    assert going_on["action"] == "archive"


def test_a_save_and_a_run_started_together_do_not_both_win(
    client, texts, walk, monkeypatch, client_of, server, tmp_path
):
    """The save is held inside the store while a run is asked to start: the
    start waits for it, and then plans with the new settings."""
    save(client, texts)
    preview = client.post("/api/tidy/preview", {"path": WALK}).json()
    inside, release = threading.Event(), threading.Event()
    write = YamlSettingsStore.save

    def slow(store, settings):
        inside.set()
        assert release.wait(30)
        return write(store, settings)

    monkeypatch.setattr(YamlSettingsStore, "save", slow)
    other = tmp_path / "other"
    other.mkdir()
    answers = {}

    def saving():
        answers["save"] = save(client, texts | {"darkroom": str(other)})

    def starting():
        second = client_of(server, client.cookie)
        answers["start"] = second.post(
            "/api/tidy/start",
            {"path": WALK, "fingerprint": preview["fingerprint"], "choice": "stop"},
        )

    first = threading.Thread(target=saving)
    first.start()
    assert inside.wait(30)
    second = threading.Thread(target=starting)
    second.start()
    time.sleep(0.5)
    assert "start" not in answers
    release.set()
    first.join(30)
    second.join(30)

    assert answers["save"].json()["saved"] is True
    # Nothing was tidied in the darkroom that was left.
    assert answers["start"].status == 409
    assert sorted(p.name for p in walk.iterdir()) == ["a.jpg", "b.jpg"]


def test_a_tree_read_begun_before_a_save_is_not_kept(
    client, texts, walk, monkeypatch, client_of, server, tmp_path
):
    from photo_darkroom_manager.core.application.overview import Overview

    save(client, texts)
    inside, release = threading.Event(), threading.Event()
    read = Overview.darkroom

    def slow(overview):
        tree = read(overview)
        if not inside.is_set():
            inside.set()
            assert release.wait(30)
        return tree

    monkeypatch.setattr(Overview, "darkroom", slow)
    other = tmp_path / "other"
    (other / "Phone").mkdir(parents=True)
    old = threading.Thread(
        target=lambda: client_of(server, client.cookie).get("/api/darkroom")
    )
    old.start()
    assert inside.wait(30)
    assert save(client, texts | {"darkroom": str(other)}).json()["saved"]
    release.set()
    old.join(30)

    tree = client.get("/api/darkroom/kept").json()

    assert [c["name"] for c in tree["children"]] == ["Phone"]


def test_a_core_being_built_during_a_save_is_not_kept(texts, tmp_path, monkeypatch):
    from photo_darkroom_manager.server import current_core as module

    setup = module.open_setup(tmp_path / "config")
    current = module.CurrentCore(setup)
    setup.save_texts(SettingTexts(**texts))
    build = module.build_core
    built = []

    def saved_meanwhile(settings, setup, **kwargs):
        core = build(settings, setup, **kwargs)
        if not built:
            current.renew(settings.darkroom)
        built.append(core)
        return core

    monkeypatch.setattr(module, "build_core", saved_meanwhile)
    core = current.core()

    assert len(built) == 2 and core is built[1]


def test_without_a_window_there_is_no_folder_to_choose(client):
    answer = client.post("/api/settings/choose-folder", {"text": ""})

    assert answer.json() == {"path": None}


def test_the_windows_folder_dialog_is_asked(client, server, tmp_path):
    asked = []

    def ask(start):
        asked.append(start)
        return str(tmp_path / "picked")

    server.folders.ask_with = ask

    assert client.get("/api/settings").json()["can_choose_folder"] is True
    body = {"text": f'"{tmp_path}"'}
    answer = client.post("/api/settings/choose-folder", body).json()
    assert answer == {"path": str(tmp_path / "picked")}
    client.post("/api/settings/choose-folder", {"text": str(tmp_path / "gone")})

    assert asked == [tmp_path, None]


def test_two_presses_open_one_dialog_and_others_are_answered(client, server, client_of):
    opened, close = threading.Event(), threading.Event()
    asked = []

    def ask(start):
        asked.append(start)
        opened.set()
        assert close.wait(30)
        return None

    server.folders.ask_with = ask
    first = threading.Thread(
        target=lambda: client.post("/api/settings/choose-folder", {"text": ""})
    )
    first.start()
    assert opened.wait(30)

    second = client_of(server, client.cookie)
    assert second.post("/api/settings/choose-folder", {"text": ""}).json() == {
        "path": None
    }
    assert second.get("/api/setup").status == 200
    close.set()
    first.join(30)

    assert len(asked) == 1


def test_the_settings_need_the_key(stranger, texts):
    assert stranger.get("/api/settings").status == 401
    assert stranger.post("/api/settings/save", texts).status == 401
