"""A real server on a real core over temporary folders, and a way to ask it."""

from __future__ import annotations

import json
from collections.abc import Iterator
from dataclasses import dataclass
from http.client import HTTPConnection
from pathlib import Path
from urllib.parse import urlsplit

import pytest

from photo_darkroom_manager.core import Settings, open_setup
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

    def get(self, path: str, headers: dict[str, str] | None = None) -> Answer:
        headers = dict(headers or {})
        if self.cookie:
            headers.setdefault("Cookie", self.cookie)
        address = urlsplit(self.server.address)
        connection = HTTPConnection(address.netloc, timeout=10)
        try:
            connection.request("GET", path, headers=headers)
            response = connection.getresponse()
            return Answer(
                response.status,
                {name.lower(): value for name, value in response.getheaders()},
                response.read().decode(),
            )
        finally:
            connection.close()

    def open_with_key(self) -> Answer:
        """Open the opening address, as the window does, and keep the cookie."""
        opening = urlsplit(self.server.opening_address)
        answer = self.get(f"{opening.path}?{opening.query}")
        self.cookie = answer.headers["set-cookie"].split(";")[0]
        return answer


@pytest.fixture
def config_dir(tmp_path: Path) -> Path:
    return tmp_path / "config"


@pytest.fixture
def set_up(config_dir: Path, roots) -> None:
    """Store settings for the temporary folders."""
    open_setup(config_dir).store(
        Settings(roots.darkroom, roots.showroom, roots.archive)
    )


@pytest.fixture
def page(tmp_path: Path) -> Path:
    """A stand-in for the built page."""
    folder = tmp_path / "page"
    folder.mkdir()
    (folder / "index.html").write_text("the page", encoding="utf-8")
    return folder


@pytest.fixture
def server(config_dir: Path, page: Path) -> Iterator[RunningServer]:
    running = start_server(open_setup(config_dir), page)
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
