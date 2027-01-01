"""Tests for darkroom paths, the ids clients use."""

from pathlib import PurePosixPath

import pytest

from photo_darkroom_manager.core.domain.darkroom_path import DARKROOM, darkroom_path


def test_the_empty_text_is_the_darkroom() -> None:
    assert darkroom_path("") == DARKROOM == PurePosixPath()


def test_a_path_keeps_its_parts() -> None:
    assert darkroom_path("2026/2026-10").parts == ("2026", "2026-10")


@pytest.mark.parametrize(
    "text", ["..", "Camera/..", ".", "/Camera", "Camera/", "a//b", "a\\b", "C:/a"]
)
def test_text_that_could_leave_the_darkroom_is_refused(text: str) -> None:
    with pytest.raises(ValueError, match="inside the darkroom"):
        darkroom_path(text)


def test_a_null_character_is_refused() -> None:
    with pytest.raises(ValueError):
        darkroom_path("Camera/a\0b")
