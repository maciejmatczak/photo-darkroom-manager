import pytest

from photo_darkroom_manager.core import open_core
from photo_darkroom_manager.server import start_server

REQUESTS = ["/api/settings", "/api/darkroom/tree", "/api/unknown", "/api"]


@pytest.mark.parametrize("path", REQUESTS)
def test_no_key_is_refused(stranger, path):
    assert stranger.get(path).status == 401


@pytest.mark.parametrize("path", REQUESTS)
def test_wrong_key_is_refused(stranger, client, path):
    name = client.cookie.split("=")[0]
    stranger.cookie = f"{name}=wrong"

    assert stranger.get(path).status == 401


def test_wrong_key_in_the_address_gets_no_cookie(stranger):
    answer = stranger.get("/?key=wrong")

    assert answer.status == 403
    assert "set-cookie" not in answer.headers


@pytest.mark.parametrize("host", ["localhost", "example.com", "127.0.0.1.evil.com"])
def test_wrong_host_is_refused_even_with_the_key(client, host):
    assert client.get("/api/settings", {"Host": host}).status == 403
    assert client.get("/", {"Host": host}).status == 403


def test_another_origin_is_refused(client):
    other = {"Origin": "http://127.0.0.1:1"}

    assert client.get("/api/settings", other).status == 403


def test_key_becomes_a_cookie_and_the_address_loses_it(stranger):
    answer = stranger.open_with_key()

    assert answer.status == 303
    assert answer.headers["location"] == "/"
    cookie = answer.headers["set-cookie"].lower()
    assert "httponly" in cookie
    assert "samesite=strict" in cookie
    assert stranger.get("/api/settings").status == 200


def test_each_start_has_a_new_key(server, config_dir, page):
    other = start_server(open_core(config_dir), page)
    try:
        assert (
            other.opening_address.split("=")[1]
            != (server.opening_address.split("=")[1])
        )
    finally:
        other.stop()
