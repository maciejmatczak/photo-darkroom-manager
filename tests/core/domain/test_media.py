"""Tests for telling photos, videos and images apart."""

from pathlib import PurePath

import pytest

from photo_darkroom_manager.core.domain.media import (
    IMAGE_EXTENSIONS,
    PHOTO_EXTENSIONS,
    RAW_IMAGE_EXTENSIONS,
    MediaKind,
    is_image,
    is_photo,
    is_video,
    kind_of,
)


def test_images_are_photos_and_raw_files() -> None:
    assert IMAGE_EXTENSIONS == PHOTO_EXTENSIONS | RAW_IMAGE_EXTENSIONS


def test_a_group_is_a_photo_if_any_extension_is() -> None:
    assert is_photo(["xmp", "JPG"])
    assert not is_photo(["xmp"])
    assert is_video(["MOV"])
    assert not is_video([])


@pytest.mark.parametrize(
    ("name", "kind"),
    [
        ("a.JPG", MediaKind.PHOTO),
        ("a.mp4", MediaKind.VIDEO),
        ("a.nef", None),
        ("a.txt", None),
        ("noextension", None),
    ],
)
def test_kind_of_reads_the_last_extension(name: str, kind: MediaKind | None) -> None:
    assert kind_of(PurePath(name)) is kind


def test_a_raw_file_is_an_image() -> None:
    assert is_image(PurePath("a.CR3"))
    assert not is_image(PurePath("a.mov"))
