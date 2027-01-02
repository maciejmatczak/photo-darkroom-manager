"""Asking the server for previews and jobs, and reading its event stream."""

from __future__ import annotations

import json
import time
from collections.abc import Callable
from http.client import HTTPConnection
from urllib.parse import urlsplit


def save_settings(client, texts):
    return client.get(
        "/api/settings",
        {"Content-Type": "application/json"},
        method="PUT",
        body=json.dumps(texts).encode(),
    )


def get_tree(client, query: str = ""):
    return client.get(f"/api/darkroom/tree{query}")


def refresh(client, path: str = ""):
    return client.post("/api/darkroom/refresh", {"path": path})


def wait_for(client, met: Callable[[dict], bool]) -> dict:
    """What the server knows of the darkroom once *met* says so."""
    events = Events(client)
    try:
        while True:
            answer = get_tree(client)
            assert answer.status == 200, answer.text
            if met(known := answer.json()):
                return known
            events.until(lambda event: event["changed"] == "darkroom")
    finally:
        events.close()


def kept_tree(client) -> dict:
    """The tree the server knows, once no reading is left; none is asked for
    unless nothing is known."""
    known = wait_for(client, lambda known: not known["reading"])
    assert known["tree"] is not None, known["problem"]
    return known["tree"]


def read_tree(client) -> dict:
    """Have everything read again, and return the tree once it is."""
    assert refresh(client).status == 202
    return kept_tree(client)


def numbers(tree: dict) -> dict:
    """*tree* without what is said of albums and archive folders, which is
    found out in its own time."""
    said = ("album", "archive_folder")
    rest = {key: value for key, value in tree.items() if key not in said}
    return rest | {"children": [numbers(child) for child in tree["children"]]}


def batches(tree: dict) -> list[dict]:
    return [
        folder
        for year in tree["children"]
        for folder in year["children"]
        if folder["kind"] == "batch"
    ]


def looked(known: dict) -> bool:
    """Read, and every batch's album and archive folder found out."""
    return not known["reading"] and all(
        batch[area] != {"there": None, "problem": None}
        for batch in batches(known["tree"] or {"children": []})
        for area in ("album", "archive_folder")
    )


def tidy(path: str) -> dict:
    return {"kind": "tidy", "path": path}


def publish(path: str) -> dict:
    return {"kind": "publish", "path": path}


def archive(path: str) -> dict:
    return {"kind": "archive", "path": path}


def preview(client, change: dict):
    return client.post("/api/previews", change)


def previewed(client, change: dict) -> dict:
    """What the change would do."""
    answer = preview(client, change)
    assert answer.status == 200, answer.text
    assert answer.json()["kind"] == change["kind"]
    return answer.json()["preview"]


def start_job(client, change: dict, fingerprint: str, on_clash: str | None = None):
    body = {"change": change, "fingerprint": fingerprint}
    if on_clash:
        body["on_clash"] = on_clash
    return client.post("/api/jobs", body)


def start(client, change: dict, on_clash: str | None = None):
    """Preview the change, and start the job that does it."""
    fingerprint = previewed(client, change)["fingerprint"]
    return start_job(client, change, fingerprint, on_clash)


def current(client):
    return client.get("/api/jobs/current").json()


def ended(client, job_id: str | None = None) -> dict:
    """The job, by default the current one, once it has ended."""
    job_id = job_id or current(client)["id"]
    deadline = time.monotonic() + 20
    while (job := client.get(f"/api/jobs/{job_id}").json())["phase"] != "ended":
        assert time.monotonic() < deadline, job
        time.sleep(0.01)
    return job


def run(client, change: dict, on_clash: str | None = None) -> dict:
    """Carry the change out, and return the job as it ended."""
    answer = start(client, change, on_clash)
    assert answer.status == 200, answer.text
    return ended(client, answer.json()["id"])


class Events:
    """An open event stream."""

    def __init__(self, client) -> None:
        address = urlsplit(client.server.address)
        self.connection = HTTPConnection(address.netloc, timeout=10)
        self.connection.request("GET", "/api/events", headers={"Cookie": client.cookie})
        self.response = self.connection.getresponse()

    def line(self) -> bytes:
        """The next line that says something."""
        while line := self.response.readline():
            if line.strip():
                return line.strip()
        return b""  # the server ended the stream

    def next(self):
        while line := self.line():
            if line.startswith(b"data: "):
                return json.loads(line[6:])
        return None

    def until(self, wanted: Callable[[dict], bool]) -> list[dict]:
        """Every message up to the first that is *wanted*."""
        seen = []
        while (event := self.next()) is not None:
            seen.append(event)
            if wanted(event):
                return seen
        raise AssertionError("the stream ended before that")

    def close(self) -> None:
        self.response.close()
        self.connection.close()


def job_ended(job_id: str) -> Callable[[dict], bool]:
    def wanted(event: dict) -> bool:
        if event["changed"] != "job" or event["job"]["id"] != job_id:
            return False
        return event["job"]["phase"] == "ended"

    return wanted
