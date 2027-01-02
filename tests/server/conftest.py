"""A real server on a real core over temporary folders, and a way to ask it."""

from __future__ import annotations

import json
from collections.abc import Iterator
from dataclasses import dataclass, field
from http.client import HTTPConnection
from pathlib import Path
from urllib.parse import urlsplit

import pytest

from photo_darkroom_manager.core import (
    AppFailed,
    CommandTemplate,
    Core,
    Settings,
    open_core,
)
from photo_darkroom_manager.core.adapters.os_external_apps import OsExternalApps
from photo_darkroom_manager.server import RunningServer, start_server


@dataclass(frozen=True)
class Answer:
    status: int
    headers: dict[str, str]
    text: str

    def json(self):
        return json.loads(self.text)


@dataclass
class Client:
    """Asks *server* for a path; redirects are not followed."""

    server: RunningServer
    cookie: str | None = None

    def get(
        self,
        path: str,
        headers: dict[str, str] | None = None,
        *,
        method: str = "GET",
        body: bytes | None = None,
    ) -> Answer:
        headers = dict(headers or {})
        if self.cookie:
            headers.setdefault("Cookie", self.cookie)
        address = urlsplit(self.server.address)
        connection = HTTPConnection(address.netloc, timeout=10)
        try:
            connection.request(method, path, body=body, headers=headers)
            response = connection.getresponse()
            return Answer(
                response.status,
                {name.lower(): value for name, value in response.getheaders()},
                response.read().decode(),
            )
        finally:
            connection.close()

    def post(
        self, path: str, body: object, headers: dict[str, str] | None = None
    ) -> Answer:
        headers = {"Content-Type": "application/json"} | (headers or {})
        content = body if isinstance(body, str) else json.dumps(body)
        return self.get(path, headers, method="POST", body=content.encode())

    def open_with_key(self) -> Answer:
        """Open the opening address, as the window does, and keep the cookie."""
        opening = urlsplit(self.server.opening_address)
        answer = self.get(f"{opening.path}?{opening.query}")
        self.cookie = answer.headers["set-cookie"].split(";")[0]
        return answer


@dataclass
class FakePrograms:
    """Stands in for starting programs: tests never open a real window."""

    started: list[str] = field(default_factory=list)
    shown: list[Path] = field(default_factory=list)
    fail: AppFailed | None = None


@pytest.fixture(autouse=True)
def programs(monkeypatch: pytest.MonkeyPatch) -> FakePrograms:
    fake = FakePrograms()

    def start(_self: OsExternalApps, command: str) -> None:
        if fake.fail:
            raise fake.fail
        fake.started.append(command)

    def show_folder(_self: OsExternalApps, path: Path) -> None:
        if fake.fail:
            raise fake.fail
        fake.shown.append(path)

    monkeypatch.setattr(OsExternalApps, "start", start)
    monkeypatch.setattr(OsExternalApps, "show_folder", show_folder)
    return fake


@pytest.fixture
def config_dir(tmp_path: Path) -> Path:
    return tmp_path / "config"


@pytest.fixture
def set_up(config_dir: Path, roots) -> None:
    """Store settings for the temporary folders."""
    open_core(config_dir).settings.store(
        Settings(
            roots.darkroom,
            roots.showroom,
            roots.archive,
            CommandTemplate('cull "{folder}"'),
            CommandTemplate('edit "{folder}"'),
        )
    )


@pytest.fixture
def page(tmp_path: Path) -> Path:
    """A stand-in for the built page."""
    folder = tmp_path / "page"
    folder.mkdir()
    (folder / "index.html").write_text("the page", encoding="utf-8")
    return folder


@pytest.fixture
def core(config_dir: Path) -> Core:
    """The core that ``server`` serves."""
    return open_core(config_dir)


@pytest.fixture
def server(core: Core, page: Path) -> Iterator[RunningServer]:
    running = start_server(core, page)
    yield running
    running.stop()


@pytest.fixture
def client_of() -> type[Client]:
    """For a server a test started itself."""
    return Client


@pytest.fixture
def stranger(server: RunningServer) -> Client:
    """A client that does not hold the key."""
    return Client(server)


@pytest.fixture
def client(server: RunningServer) -> Client:
    """A client let in the way the window is."""
    client = Client(server)
    client.open_with_key()
    return client
