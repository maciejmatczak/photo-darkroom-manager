import threading

import pytest

from photo_darkroom_manager.core import open_setup
from photo_darkroom_manager.server import start_server


def _server_threads():
    return [t for t in threading.enumerate() if t.name == "darkroom-server"]


def test_listens_on_this_computer_only(server):
    assert server.address.startswith("http://127.0.0.1:")
    assert server.opening_address.startswith(f"{server.address}/?key=")


def test_serves_the_page(client):
    assert client.get("/").text == "the page"


def test_says_what_to_run_when_the_page_is_not_built(client_of, config_dir, tmp_path):
    running = start_server(open_setup(config_dir), tmp_path / "no page")
    try:
        answer = client_of(running).get("/")
    finally:
        running.stop()

    assert answer.status == 503
    assert "npm run build" in answer.text


def test_stop_ends_the_thread_and_the_listening(client_of, config_dir, page):
    running = start_server(open_setup(config_dir), page)
    client = client_of(running)
    assert client.get("/").status == 200

    running.stop()

    assert not _server_threads()
    with pytest.raises(OSError):
        client.get("/")
