"""Previews and jobs through the server, with tidying as the run: preview,
start, read, stop, and what the job ends with."""

import threading

import pytest

from photo_darkroom_manager.core import Phase, open_setup
from photo_darkroom_manager.core.adapters import builtin_transfer
from photo_darkroom_manager.core.adapters.builtin_transfer import BuiltinTransfer
from photo_darkroom_manager.core.domain.tidy_recipe import TidyRecipe
from photo_darkroom_manager.core.filesystem.run_lock import RunLock
from photo_darkroom_manager.server import start_server

from .asking import (
    Events,
    current,
    ended,
    preview,
    previewed,
    start,
    start_job,
    tidy,
)

WALK = "2026/2026-10 Walk/Camera"
FILES = ["a.jpg", "b.jpg", "c.jpg"]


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


class Planning:
    """Holds the planning of a tidy once ``hold`` was called."""

    def __init__(self) -> None:
        self.reached = threading.Event()
        self.may_end = threading.Event()
        self.held = False

    def hold(self) -> None:
        self.held = True


@pytest.fixture
def planning(monkeypatch):
    planning = Planning()
    plan = TidyRecipe.plan

    def slow(recipe, path):
        if planning.held:
            planning.reached.set()
            assert planning.may_end.wait(20)
        return plan(recipe, path)

    monkeypatch.setattr(TidyRecipe, "plan", slow)
    yield planning
    planning.may_end.set()


@pytest.fixture
def walk(set_up, darkroom_root):
    camera = darkroom_root / WALK
    camera.mkdir(parents=True)
    for name in FILES:
        (camera / name).write_text(name)
    return camera


def still_there(walk) -> list[str]:
    return sorted(p.name for p in walk.iterdir())


def test_preview(client, walk):
    shown = previewed(client, tidy(WALK.lower()))

    assert shown["path"] == WALK
    assert (shown["photos"], shown["videos"], shown["files"]) == (3, 0, 3)
    assert shown["needs_confirmation"]


@pytest.mark.parametrize(
    "change",
    [
        {"kind": "tidy", "path": "../.."},
        {"kind": "rename", "path": "/etc"},
        {"kind": "add_devices", "path": "a\\..\\b", "devices": ["Camera"]},
        {"kind": "erase", "path": WALK},
        {"path": WALK},
        {"kind": "tidy"},
    ],
)
def test_a_change_that_cannot_be_read_is_a_422(client, walk, change):
    assert preview(client, change).status == 422
    assert start_job(client, change, "f").status == 422
    assert current(client) is None


def test_a_run_from_start_to_report(client, walk, gate):
    assert current(client) is None

    answer = start(client, tidy(WALK), "skip")

    assert answer.status == 200
    job = answer.json()
    assert (job["kind"], job["path"], job["name"]) == (
        "tidy",
        WALK,
        "2026-10 Walk / Camera",
    )
    assert job["phase"] in ("checking", "working")
    assert (job["outcome"], job["report"], job["error"]) == (None, None, None)
    going_on = client.get("/api/run-going-on").json()
    assert going_on["action"] == "tidy"
    gate.let_through()
    job = ended(client, job["id"])
    assert job["outcome"] == "done"
    assert job["report"]["photos_moved"] == 3
    assert job["report"]["changed"] == [WALK]
    assert current(client) == job
    assert client.get("/api/run-going-on").json() is None


def test_the_kept_tree_has_the_new_numbers(client, walk):
    assert client.get("/api/darkroom").json()["untidy_total"] == 3

    start(client, tidy(WALK))
    ended(client)

    kept = client.get("/api/darkroom/kept").json()
    assert kept["untidy_total"] == 0
    assert kept == client.get("/api/darkroom").json()


def test_a_second_start_is_refused_as_busy(client, walk, gate, darkroom_root):
    other = darkroom_root / "2026" / "2026-10 Walk" / "Phone"
    other.mkdir(parents=True)
    (other / "p.jpg").write_text("p")
    first = start(client, tidy(WALK)).json()

    answer = start(client, tidy("2026/2026-10 Walk/Phone"))

    assert answer.status == 409
    assert answer.json()["kind"] == "RunInProgress"
    assert current(client)["id"] == first["id"]
    gate.let_through()


def test_a_start_while_the_cli_runs_makes_no_job(client, walk, tmp_path):
    with RunLock(tmp_path / "data").held("archive"):
        assert client.get("/api/run-going-on").json()["action"] == "archive"
        answer = start(client, tidy(WALK))

    assert answer.json()["kind"] == "RunInProgress"
    assert current(client) is None


def test_an_answer_the_change_does_not_take_makes_no_job(client, walk):
    answer = start(client, tidy(WALK), "replace")

    assert (answer.status, answer.json()["kind"]) == (409, "AnswerNotAllowed")
    assert current(client) is None


def test_a_changed_plan_ends_the_job_as_refused(client, walk):
    fingerprint = previewed(client, tidy(WALK))["fingerprint"]
    (walk / "late.jpg").write_text("late")

    answer = start_job(client, tidy(WALK), fingerprint, "skip")

    assert answer.status == 200
    job = ended(client)
    assert (job["outcome"], job["report"]) == ("refused", None)
    assert job["error"]["kind"] == "PlanChanged"
    assert still_there(walk) == [*FILES, "late.jpg"]


def test_a_refused_job_leaves_the_one_before_it_to_be_read(client, walk):
    start(client, tidy(WALK))
    first = ended(client)

    start_job(client, tidy(WALK), "000000000000")

    assert ended(client)["error"]["kind"] == "PlanChanged"
    assert client.get(f"/api/jobs/{first['id']}").json() == first


def test_a_job_is_answered_while_it_is_checking(client, walk, planning):
    fingerprint = previewed(client, tidy(WALK))["fingerprint"]
    planning.hold()

    job = start_job(client, tidy(WALK), fingerprint).json()

    assert planning.reached.wait(20)
    assert job["phase"] == "checking"
    assert current(client) == job
    assert client.get("/api/run-going-on").json()["action"] == "tidy"
    planning.may_end.set()
    assert ended(client, job["id"])["report"]["photos_moved"] == 3


def test_a_job_stopped_while_checking_changes_nothing(client, walk, planning):
    fingerprint = previewed(client, tidy(WALK))["fingerprint"]
    planning.hold()
    job = start_job(client, tidy(WALK), fingerprint).json()
    assert planning.reached.wait(20)

    stopping = client.post(f"/api/jobs/{job['id']}/stop", {}).json()

    assert (stopping["phase"], stopping["stopping"]) == ("checking", True)
    planning.may_end.set()
    job = ended(client, job["id"])
    assert (job["outcome"], job["report"], job["error"]) == ("stopped", None, None)
    assert job["stopping"] is False
    assert still_there(walk) == FILES


def test_an_unknown_job_is_a_404(client, walk):
    assert client.get("/api/jobs/nothing").status == 404
    assert client.post("/api/jobs/nothing/stop", {}).status == 404


def test_a_run_that_breaks_says_why_and_the_darkroom_is_read_again(
    client, walk, monkeypatch
):
    client.get("/api/darkroom")
    move = BuiltinTransfer.run

    def broken(*args):
        move(*args)
        raise OSError("the drive is gone")

    monkeypatch.setattr(BuiltinTransfer, "run", broken)

    start(client, tidy(WALK))
    job = ended(client)

    assert (job["outcome"], job["report"]) == ("failed", None)
    assert job["error"] == {
        "kind": "OSError",
        "message": "the drive is gone",
        "part": None,
    }
    kept = client.get("/api/darkroom/kept").json()
    assert kept["untidy_total"] == 0
    assert kept == client.get("/api/darkroom").json()


def test_nothing_is_started_while_the_app_closes(client, server, walk):
    fingerprint = previewed(client, tidy(WALK))["fingerprint"]
    server.jobs.close()

    answer = start_job(client, tidy(WALK), fingerprint)

    assert answer.status == 503
    assert (walk / "a.jpg").is_file()


def test_stopping(client, walk, gate):
    job = start(client, tidy(WALK)).json()
    # Stopped before its first file, a run leaves no report.
    events = Events(client)
    gate.let_through(1)
    events.until(lambda m: m["changed"] == "job" and m["job"]["done"] >= 1)
    events.close()

    stopping = client.post(f"/api/jobs/{job['id']}/stop", {}).json()
    assert stopping["stopping"]
    gate.let_through()

    job = ended(client)
    report = job["report"]
    assert report["files_moved"] + report["not_reached"] == 3
    assert report["not_reached"] >= 1
    assert (job["outcome"], report["outcome"]) == ("stopped", "stopped")


def test_stopping_the_server_stops_the_run_between_files(
    client_of, config_dir, page, walk, gate
):
    server = start_server(open_setup(config_dir), page)
    client = client_of(server)
    client.open_with_key()
    job = start(client, tidy(WALK)).json()
    server.jobs.wait(job["id"], Phase.WORKING, timeout=20)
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
    assert files == FILES
    assert (walk / "c.jpg").is_file(), "the later files were not reached"
