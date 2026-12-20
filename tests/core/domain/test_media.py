"""Tests for telling photos, videos and images apart."""

from pathlib import PurePath

import pytest

from photo_darkroom_manager.core.domain.media import (
    IMAGE_EXTENSIONS,
    PHOTO_EXTENSIONS,
    RAW_IMAGE_EXTENSIONS,
    VIDEO_EXTENSIONS,
    MediaKind,
    is_image,
    is_photo,
    is_video,
    kind_of,
)


def test_images_are_photos_and_raw_files() -> None:
    assert IMAGE_EXTENSIONS == PHOTO_EXTENSIONS | RAW_IMAGE_EXTENSIONS


def test_the_known_types_are_listed() -> None:
    assert {"jpg", "jpeg", "png", "heic", "heif", "tif", "tiff"} <= PHOTO_EXTENSIONS
    assert {"mp4", "mov", "avi", "mkv", "webm"} <= VIDEO_EXTENSIONS


@pytest.mark.parametrize(
    ("extensions", "photo", "video"),
    [
        (["jpg"], True, False),
        (["JPG"], True, False),
        (["jpeg", "xmp"], True, False),
        (["heic"], True, False),
        (["heif"], True, False),
        (["png"], True, False),
        (["tif"], True, False),
        (["tiff"], True, False),
        (["mp4"], False, True),
        (["MOV"], False, True),
        (["avi"], False, True),
        (["mkv"], False, True),
        (["webm"], False, True),
        ([], False, False),
        (["txt"], False, False),
    ],
)
def test_each_known_extension_is_told_apart(
    extensions: list[str], photo: bool, video: bool
) -> None:
    assert is_photo(extensions) is photo
    assert is_video(extensions) is video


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
