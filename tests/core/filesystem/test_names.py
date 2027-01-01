"""Tests for safe names and the same-name rule."""

import pytest

from photo_darkroom_manager.core.filesystem.names import (
    find_same_name,
    is_safe_name,
    name_key,
    same_name,
)


@pytest.mark.parametrize(
    "name",
    ["Camera", "My Camera", "Aparat Łukasza", "2026-10 Walk", ".hidden", "a" * 255],
)
def test_safe_names(name: str) -> None:
    assert is_safe_name(name)


@pytest.mark.parametrize(
    "name",
    [
        "",
        ".",
        "..",
        "Camera.",
        "Camera ",
        "a/b",
        "a\\b",
        "C:",
        'say "hi"',
        "what?",
        "star*",
        "tab\there",
        "CON",
        "con",
        "nul.txt",
        "COM1",
        "lpt9.raw",
        "COM¹",
        "CONIN$",
        "AUX .txt",
        "ł" * 128,
    ],
)
def test_unsafe_names(name: str) -> None:
    assert not is_safe_name(name)


def test_device_like_names_that_are_not_devices_are_safe() -> None:
    assert is_safe_name("CONSOLE")
    assert is_safe_name("COM10")
    assert is_safe_name("my.con")


@pytest.mark.parametrize(
    ("a", "b"),
    [
        ("IMG_1.jpg", "img_1.JPG"),
        ("Phone", "phone"),
        ("Straße", "STRASSE"),
        ("Café", "Cafe\u0301"),
        ("ŁÓDŹ", "łódź"),
    ],
)
def test_same_names(a: str, b: str) -> None:
    assert same_name(a, b)
    assert name_key(a) == name_key(b)


@pytest.mark.parametrize(("a", "b"), [("IMG_1.jpg", "IMG_2.jpg"), ("Cafe", "Café")])
def test_different_names(a: str, b: str) -> None:
    assert not same_name(a, b)


def test_find_prefers_the_exact_spelling() -> None:
    assert find_same_name(["camera", "Camera"], "Camera") == "Camera"


def test_find_returns_the_spelling_on_disk() -> None:
    assert find_same_name(["Camera", "Phone"], "camera") == "Camera"


def test_find_gives_none_without_a_match() -> None:
    assert find_same_name(["Camera"], "Phone") is None


def test_find_gives_none_when_several_match() -> None:
    assert find_same_name(["camera", "CAMERA"], "Camera") is None
