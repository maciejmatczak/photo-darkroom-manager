"""What the event stream says, and when: jobs, the darkroom, the settings and
the closing question."""

import threading
import time

import pytest

from photo_darkroom_manager.core import open_core
from photo_darkroom_manager.server import events as events_module
from photo_darkroom_manager.server import start_server

from .asking import (
    Events,
    ended,
    job_ended,
    kept_tree,
    looked,
    previewed,
    read_tree,
    save_settings,
    start,
    start_job,
    tidy,
    wait_for,
)
from .test_runs_api import FILES, WALK, gate, planning, walk  # noqa: F401

PHONE = "2026/2026-10 Walk/Phone"


@pytest.fixture
def phone(walk, darkroom_root):  # noqa: F811
    phone = darkroom_root / PHONE
    phone.mkdir()
    (phone / "p.jpg").write_text("p")
    return phone


@pytest.fixture
def open_events(client):
    streams = []

    def open_one(of=client) -> Events:
        wait_for(of, looked)  # or what the server does from its start is news
        streams.append(Events(of))
        return streams[-1]

    yield open_one
    for stream in streams:
        stream.close()


@pytest.fixture
def soon_quiet(monkeypatch):
    """A comment after a few quiet looks, so that silence can be waited for."""
    monkeypatch.setattr(events_module, "_QUIET_LOOKS_UNTIL_COMMENT", 3)


def jobs_of(messages):
    return [m["job"] for m in messages if m["changed"] == "job"]


def test_events_need_the_key(stranger):
    assert stranger.get("/api/events").status == 401


def test_nothing_is_replayed_to_who_connects(client, walk, open_events, soon_quiet):  # noqa: F811
    start(client, tidy(WALK))
    ended(client)

    events = open_events()

    assert events.line() == b": still here"


def test_a_job_is_told_from_checking_to_its_end(
    client,
    walk,  # noqa: F811
    open_events,
    planning,  # noqa: F811
    gate,  # noqa: F811
):
    fingerprint = previewed(client, tidy(WALK))["fingerprint"]
    planning.hold()
    events = open_events()

    job = start_job(client, tidy(WALK), fingerprint).json()

    checking = events.next()
    assert checking == {"changed": "job", "job": job}
    planning.may_end.set()
    working = events.until(lambda m: m["job"]["phase"] == "working")[-1]["job"]
    assert (working["done"], working["total"]) == (0, 3)
    gate.let_through()
    seen = events.until(job_ended(job["id"]))
    assert seen[-1]["job"]["report"]["photos_moved"] == 3


def test_a_client_that_connects_during_a_run_hears_what_comes(
    client,
    walk,  # noqa: F811
    open_events,
    gate,  # noqa: F811
):
    early = open_events()
    job = start(client, tidy(WALK)).json()
    gate.let_through(2)
    early.until(lambda m: m["changed"] == "job" and m["job"]["done"] >= 2)

    late = open_events()
    assert client.get("/api/jobs/current").json()["done"] == 2
    gate.let_through()

    for events in (early, late):
        assert events.until(job_ended(job["id"]))[-1]["job"]["done"] == 3


def test_two_quick_jobs_are_both_seen_to_end(client, walk, phone, open_events):  # noqa: F811
    first_events, second_events = open_events(), open_events()

    first = start(client, tidy(WALK)).json()
    client.server.jobs.wait(first["id"], timeout=20)
    second = start(client, tidy(PHONE)).json()

    for events in (first_events, second_events):
        seen = events.until(job_ended(second["id"]))
        assert any(job_ended(first["id"])(m) for m in seen)


@pytest.mark.parametrize("round_", range(3))
def test_the_darkroom_is_said_to_have_changed_by_when_the_job_ends(
    client,
    walk,  # noqa: F811
    open_events,
    round_,
):
    assert read_tree(client)["untidy_total"] == 3
    events = open_events()

    job = start(client, tidy(WALK)).json()
    seen = events.until(job_ended(job["id"]))

    assert {"changed": "darkroom"} in seen
    assert kept_tree(client)["untidy_total"] == 0


@pytest.mark.parametrize("came_to", ["refused", "stopped while checking"])
def test_a_job_that_changed_nothing_says_nothing_of_the_darkroom(
    client,
    walk,  # noqa: F811
    open_events,
    planning,  # noqa: F811
    soon_quiet,
    came_to,
):
    fingerprint = previewed(client, tidy(WALK))["fingerprint"]
    events = open_events()
    if came_to == "refused":
        job = start_job(client, tidy(WALK), "older").json()
    else:
        planning.hold()
        job = start_job(client, tidy(WALK), fingerprint).json()
        assert planning.reached.wait(20)
        client.post(f"/api/jobs/{job['id']}/stop", {})
        planning.may_end.set()

    seen = events.until(job_ended(job["id"]))

    assert [m["changed"] for m in seen] == ["job"] * len(seen)
    assert events.line() == b": still here"
    assert sorted(p.name for p in walk.iterdir()) == FILES


def test_fast_progress_is_thinned_and_the_last_state_sent(
    client,
    walk,  # noqa: F811
    open_events,
):
    for number in range(600):
        (walk / f"many{number:04}.jpg").write_text(str(number))
    events = open_events()

    job = start(client, tidy(WALK)).json()
    seen = jobs_of(events.until(job_ended(job["id"])))

    assert seen[-1]["done"] == seen[-1]["total"] == 603
    assert len(seen) < 60


def test_a_job_is_told_no_more_often_than_ten_times_a_second(
    client,
    walk,  # noqa: F811
    open_events,
    gate,  # noqa: F811
):
    for number in range(60):
        (walk / f"many{number:02}.jpg").write_text(str(number))
    events = open_events()
    job = start(client, tidy(WALK)).json()

    def one_by_one():
        for _ in range(63):
            gate.let_through(1)
            time.sleep(0.01)

    began = time.monotonic()
    feeding = threading.Thread(target=one_by_one)
    feeding.start()
    seen = jobs_of(events.until(job_ended(job["id"])))
    feeding.join(20)

    # Once when begun and once at the end, and one for each tenth of a second.
    assert len(seen) <= (time.monotonic() - began) / 0.1 + 3


def test_a_save_says_that_settings_and_darkroom_changed(
    client, set_up, roots, open_events
):
    first, second = open_events(), open_events()
    texts = client.get("/api/settings").json()["texts"]

    save_settings(client, texts | {"cull_command": ""})

    for events in (first, second):
        assert events.next() == {"changed": "darkroom"}
        assert events.next() == {"changed": "settings"}


def test_a_save_with_problems_says_nothing(client, set_up, open_events, soon_quiet):
    events = open_events()
    texts = client.get("/api/settings").json()["texts"]

    save_settings(client, texts | {"darkroom": ""})

    assert events.line() == b": still here"


@pytest.mark.parametrize("named", [True, False])
def test_devices_that_join_the_settings_are_said(
    client,
    walk,  # noqa: F811
    config_dir,
    open_events,
    named,
):
    if named:
        from dataclasses import replace

        from photo_darkroom_manager.core.domain.device_names import DeviceNames

        setup = open_core(config_dir).settings
        settings = setup.current()
        assert settings is not None
        setup.store(replace(settings, devices=DeviceNames("Camera")))
    events = open_events()
    change = {
        "kind": "new_batch",
        "devices": ["Drone"],
        "date": "2026-11",
        "title": "",
    }

    job = start(client, change).json()
    seen = events.until(job_ended(job["id"]))

    assert {"changed": "darkroom"} in seen
    assert ({"changed": "settings"} in seen) is named


def test_the_closing_question_is_told_also_to_who_connects_later(
    server,
    client,
    walk,  # noqa: F811
    open_events,
    gate,  # noqa: F811
):
    closed = threading.Event()
    server.closing.close_window = closed.set
    events = open_events()
    job = start(client, tidy(WALK)).json()
    asking = {"changed": "closing", "closing": "asking"}

    assert server.closing.window_wants_to_close() is False
    events.until(lambda m: m == asking)
    late = open_events()
    assert late.next() == asking

    kept = client.post("/api/close", {"answer": "keep"}).json()
    assert kept == {"closing": "no"}
    events.until(lambda m: m == {"changed": "closing", "closing": "no"})
    server.closing.window_wants_to_close()
    stopping = client.post("/api/close", {"answer": "stop"}).json()
    assert stopping == {"closing": "stopping"}
    assert client.get(f"/api/jobs/{job['id']}").json()["stopping"]
    gate.let_through()
    assert closed.wait(10)


def test_a_rename_under_way_closes_the_window_without_asking(
    server,
    client,
    walk,  # noqa: F811
    monkeypatch,
):
    import os

    may_end = threading.Event()
    rename = os.rename

    def slow(old, new):
        assert may_end.wait(20)
        rename(old, new)

    monkeypatch.setattr(os, "rename", slow)
    batch = "2026/2026-10 Walk"
    change = {"kind": "rename", "path": batch, "title": "Hike"}
    job = start(client, change).json()

    assert server.closing.window_wants_to_close() is True

    may_end.set()
    assert ended(client, job["id"])["outcome"] == "done"


def test_stopping_the_server_ends_open_streams_at_once(
    client_of, config_dir, page, set_up
):
    server = start_server(open_core(config_dir), page)
    client = client_of(server)
    client.open_with_key()
    first, second = Events(client), Events(client)

    before = time.monotonic()
    server.stop()

    assert time.monotonic() - before < 2
    for events in (first, second):
        assert events.next() is None
        events.close()
