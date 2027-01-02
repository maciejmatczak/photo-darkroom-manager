"""Tidying through the server: preview, start, follow, stop, and the events."""

import json
import threading
import time
from http.client import HTTPConnection
from urllib.parse import urlsplit

import pytest

from photo_darkroom_manager.core import open_setup
from photo_darkroom_manager.core.adapters import builtin_transfer
from photo_darkroom_manager.core.adapters.builtin_transfer import BuiltinTransfer
from photo_darkroom_manager.core.domain.tidy_recipe import TidyRecipe
from photo_darkroom_manager.core.filesystem.run_lock import RunLock
from photo_darkroom_manager.server import start_server

WALK = "2026/2026-10 Walk/Camera"


class Gate:
    """Lets the real transfer move a file only when told to."""

    def __init__(self) -> None:
        self.turns = threading.Semaphore(0)

    def let_through(self, files: int = 1000) -> None:
        self.turns.release(files)


@pytest.fixture
def gate(monkeypatch) -> Gate:
    gate = Gate()
    move = builtin_transfer._make

    def held_back(*args):
        assert gate.turns.acquire(timeout=20)
        return move(*args)

    monkeypatch.setattr(builtin_transfer, "_make", held_back)
    return gate


@pytest.fixture
def walk(set_up, darkroom_root):
    camera = darkroom_root / WALK
    camera.mkdir(parents=True)
    for name in ("a.jpg", "b.jpg", "c.jpg"):
        (camera / name).write_text(name)
    return camera


def start(client, choice="skip", path=WALK):
    preview = client.post("/api/tidy/preview", {"path": path}).json()
    return client.post(
        "/api/tidy/start",
        {"path": path, "fingerprint": preview["fingerprint"], "choice": choice},
    )


def run_of(client):
    return client.get("/api/run").json()["run"]


def ended(client):
    deadline = time.monotonic() + 20
    while (run := run_of(client))["phase"] == "running":
        assert time.monotonic() < deadline
        time.sleep(0.01)
    return run


class Events:
    """An open event stream."""

    def __init__(self, client) -> None:
        address = urlsplit(client.server.address)
        self.connection = HTTPConnection(address.netloc, timeout=10)
        self.connection.request(
            "GET", "/api/run/events", headers={"Cookie": client.cookie}
        )
        self.response = self.connection.getresponse()

    def next(self):
        while line := self.response.readline():
            if line.startswith(b"data: "):
                return json.loads(line[6:])
        return None  # the server ended the stream

    def until(self, wanted):
        while (event := self.next()) is not None:
            if wanted(event):
                return event
        raise AssertionError("the stream ended before that")

    def close(self) -> None:
        self.response.close()
        self.connection.close()


def finished(event):
    return bool(event["run"]) and event["run"]["phase"] == "finished"


def test_preview(client, walk):
    preview = client.post("/api/tidy/preview", {"path": WALK.lower()}).json()

    assert preview["path"] == WALK
    assert (preview["photos"], preview["videos"], preview["files"]) == (3, 0, 3)
    assert preview["needs_confirmation"]


def test_a_run_from_start_to_report(client, walk, gate):
    answer = start(client)

    assert answer.status == 200
    run = answer.json()["run"]
    assert (run["phase"], run["action"], run["path"], run["name"]) == (
        "running",
        "tidy",
        WALK,
        "2026-10 Walk / Camera",
    )
    assert (run["done"], run["total"]) == (0, 3)
    going_on = client.get("/api/run-going-on").json()
    assert going_on["action"] == "tidy"
    gate.let_through()
    run = ended(client)
    assert run["report"]["photos_moved"] == 3
    assert run["report"]["changed"] == [WALK]
    assert client.get("/api/run-going-on").json() is None


def test_the_kept_tree_has_the_new_numbers(client, walk):
    assert client.get("/api/darkroom").json()["untidy_total"] == 3

    start(client)
    ended(client)

    kept = client.get("/api/darkroom/kept").json()
    assert kept["untidy_total"] == 0
    assert kept == client.get("/api/darkroom").json()


def test_a_second_start_is_refused_as_busy(client, walk, gate, darkroom_root):
    other = darkroom_root / "2026" / "2026-10 Walk" / "Phone"
    other.mkdir(parents=True)
    (other / "p.jpg").write_text("p")
    first = start(client).json()["run"]

    answer = start(client, path="2026/2026-10 Walk/Phone")

    assert answer.status == 409
    assert answer.json()["kind"] == "RunInProgress"
    assert run_of(client)["id"] == first["id"]
    gate.let_through()


def test_a_start_while_the_cli_runs_shows_no_run(client, walk, tmp_path):
    with RunLock(tmp_path / "data").held("archive"):
        assert client.get("/api/run-going-on").json()["action"] == "archive"
        answer = start(client)

    assert answer.json()["kind"] == "RunInProgress"
    assert run_of(client) is None


def test_a_changed_plan_is_refused(client, walk):
    preview = client.post("/api/tidy/preview", {"path": WALK}).json()
    (walk / "late.jpg").write_text("late")

    answer = client.post(
        "/api/tidy/start",
        {"path": WALK, "fingerprint": preview["fingerprint"], "choice": "skip"},
    )

    assert answer.status == 409
    assert answer.json()["kind"] == "PlanChanged"
    assert run_of(client) is None
    assert (walk / "a.jpg").exists()


def test_a_refused_start_keeps_the_result_before_it(client, walk):
    start(client)
    first = ended(client)

    answer = client.post(
        "/api/tidy/start",
        {"path": WALK, "fingerprint": "000000000000", "choice": "skip"},
    )

    assert answer.json()["kind"] == "PlanChanged"
    assert run_of(client)["id"] == first["id"]


def test_a_job_still_checking_is_not_shown_and_holds_the_turn(
    client, walk, monkeypatch
):
    preview = client.post("/api/tidy/preview", {"path": WALK}).json()
    checking, may_end = threading.Event(), threading.Event()
    plan = TidyRecipe.plan

    def slow(recipe, path):
        checking.set()
        assert may_end.wait(20)
        return plan(recipe, path)

    monkeypatch.setattr(TidyRecipe, "plan", slow)
    body = {"path": WALK, "fingerprint": preview["fingerprint"], "choice": "skip"}
    answers = []
    asking = threading.Thread(
        target=lambda: answers.append(client.post("/api/tidy/start", body))
    )
    asking.start()
    assert checking.wait(20)

    assert run_of(client) is None
    assert client.get("/api/run-going-on").json()["action"] == "tidy"
    assert not answers
    may_end.set()
    asking.join(20)

    assert answers[0].status == 200
    assert ended(client)["report"]["photos_moved"] == 3


def test_a_run_that_breaks_says_why_and_the_darkroom_is_read_again(
    client, walk, monkeypatch
):
    client.get("/api/darkroom")
    move = BuiltinTransfer.run

    def broken(*args):
        move(*args)
        raise OSError("the drive is gone")

    monkeypatch.setattr(BuiltinTransfer, "run", broken)

    start(client)
    run = ended(client)

    assert (run["phase"], run["error"], run["report"]) == (
        "failed",
        "the drive is gone",
        None,
    )
    kept = client.get("/api/darkroom/kept").json()
    assert kept["untidy_total"] == 0
    assert kept == client.get("/api/darkroom").json()


def test_nothing_is_started_while_the_app_closes(client, server, walk):
    preview = client.post("/api/tidy/preview", {"path": WALK}).json()
    server.jobs.close()

    answer = client.post(
        "/api/tidy/start",
        {"path": WALK, "fingerprint": preview["fingerprint"], "choice": "skip"},
    )

    assert answer.status == 503
    assert (walk / "a.jpg").is_file()


def test_stopping(client, walk, gate):
    run = start(client).json()["run"]
    gate.let_through(1)

    stopping = client.post("/api/run/stop", {"id": run["id"]}).json()["run"]
    assert stopping["stopping"]
    gate.let_through()

    report = ended(client)["report"]
    assert report["files_moved"] + report["not_reached"] == 3
    assert report["not_reached"] >= 1
    assert report["outcome"] == "stopped"


def test_dismissing(client, walk):
    start(client)
    run = ended(client)

    after = client.post("/api/run/dismiss", {"id": run["id"]}).json()

    assert after["run"] is None


def test_a_page_that_connects_late_and_twice_gets_the_present_state(client, walk, gate):
    early = Events(client)
    assert early.next()["run"] is None
    start(client)
    gate.let_through(2)
    early.until(lambda e: e["run"] and e["run"]["done"] >= 2)

    late = Events(client)
    assert late.next()["run"]["done"] == 2
    gate.let_through()
    early.until(finished)
    late.until(finished)
    after = Events(client)
    assert after.next()["run"]["report"]["files_moved"] == 3
    for events in (early, late, after):
        events.close()


def test_events_need_the_key(stranger):
    assert stranger.get("/api/run/events").status == 401


def test_fast_progress_is_thinned_and_the_last_state_sent(client, walk, darkroom_root):
    for number in range(600):
        (walk / f"many{number:04}.jpg").write_text(str(number))
    events = Events(client)
    assert events.next()["run"] is None

    start(client)

    seen = 0
    while True:
        event = events.next()
        seen += 1
        if finished(event):
            break
    assert event["run"]["done"] == event["run"]["total"] == 603
    assert seen < 60
    events.close()


def test_stopping_the_server_ends_an_open_stream_at_once(
    client_of, config_dir, page, set_up
):
    server = start_server(open_setup(config_dir), page)
    client = client_of(server)
    client.open_with_key()
    events = Events(client)
    assert events.next() is not None

    before = time.monotonic()
    server.stop()

    assert time.monotonic() - before < 2
    assert events.next() is None
    events.close()


def test_stopping_the_server_stops_the_run_between_files(
    client_of, config_dir, page, walk, gate
):
    server = start_server(open_setup(config_dir), page)
    client = client_of(server)
    client.open_with_key()
    start(client)
    gate.let_through(1)
    stopping = threading.Thread(target=server.stop)
    stopping.start()
    while not server.jobs.closed:
        stopping.join(0.005)

    gate.let_through()
    stopping.join(timeout=20)

    assert not stopping.is_alive()
    assert not [t for t in threading.enumerate() if t.name.startswith("darkroom-job")]
    files = sorted(p.name for p in walk.rglob("*") if p.is_file())
    assert files == ["a.jpg", "b.jpg", "c.jpg"]
    assert (walk / "c.jpg").is_file(), "the later files were not reached"


def test_closing_during_a_run_is_asked_of_the_page(server, client, walk, gate):
    closed = threading.Event()
    server.closing.close_window = closed.set
    events = Events(client)
    events.next()
    start(client)

    assert server.closing.window_wants_to_close() is False
    assert events.until(lambda e: e["closing"] == "asking")

    kept = client.post("/api/close", {"answer": "keep"}).json()
    assert kept["closing"] == "no"
    server.closing.window_wants_to_close()
    stopping = client.post("/api/close", {"answer": "stop"}).json()
    assert stopping["closing"] == "stopping"
    assert stopping["run"]["stopping"]
    gate.let_through()
    assert closed.wait(10)
    events.close()
