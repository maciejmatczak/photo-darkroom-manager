"""Tests for what a photo, a video, a sidecar and an other file are."""

from pathlib import Path, PurePath

import pytest

from photo_darkroom_manager.core.domain.media import (
    IMAGE_EXTENSIONS,
    VIDEO_EXTENSIONS,
    FolderMedia,
    MediaKind,
    Medium,
    group_files,
    is_image,
    media_in,
)

DEVELOPED = "jpg jpeg png heic heif hif tif tiff webp avif jxl"
RAW = (
    "arw cr2 cr3 nef orf dng raf rw2 pef crw nrw srw rwl 3fr fff iiq x3f gpr "
    "sr2 srf mrw"
)
VIDEO = "mp4 mov avi mkv webm m4v mts m2ts 3gp mxf insv"


def _group(*names: str) -> FolderMedia:
    return group_files(Path(n) for n in names)


def _things(media: FolderMedia) -> dict[str, list[list[str]]]:
    """The grouping by file name: per thing its media files, then sidecars."""

    def named(things: tuple[Medium, ...]) -> list[list[str]]:
        return [
            [*(f.name for f in t.media_files), "+", *(f.name for f in t.sidecars)]
            for t in things
        ]

    others = [[f.name] for f in media.others]
    return {
        "photos": named(media.photos),
        "videos": named(media.videos),
        "others": others,
    }


def test_the_image_extensions_are_these() -> None:
    assert set(DEVELOPED.split()) | set(RAW.split()) == IMAGE_EXTENSIONS


def test_the_video_extensions_are_these() -> None:
    assert set(VIDEO.split()) == VIDEO_EXTENSIONS


@pytest.mark.parametrize("extension", [*DEVELOPED.split(), *RAW.split()])
def test_every_image_file_alone_is_a_photo(extension: str) -> None:
    for name in (f"a.{extension}", f"a.{extension.upper()}"):
        media = _group(name)
        assert (len(media.photos), media.videos, media.others) == (1, (), ())
        assert media.photos[0].kind is MediaKind.PHOTO
        assert is_image(PurePath(name))


@pytest.mark.parametrize("extension", VIDEO.split())
def test_every_video_file_alone_is_a_video(extension: str) -> None:
    for name in (f"a.{extension}", f"a.{extension.upper()}"):
        media = _group(name)
        assert (media.photos, len(media.videos), media.others) == ((), 1, ())
        assert media.videos[0].kind is MediaKind.VIDEO
        assert not is_image(PurePath(name))


@pytest.mark.parametrize(
    "name", ["a.gif", "a.bmp", "a.psd", "a.xmp", "a.txt", "noextension", ".jpg"]
)
def test_anything_else_is_an_other_file(name: str) -> None:
    assert _group(name) == FolderMedia(others=(Path(name),))


@pytest.mark.parametrize(
    "names",
    [("A.raf", "A.jpg"), ("A.jpg", "A.heic"), ("A.RAF", "a.jpg", "A.tif")],
)
def test_image_files_with_one_name_are_one_photo(names: tuple[str, ...]) -> None:
    (photo,) = _group(*names).photos
    assert {f.name for f in photo.media_files} == set(names)


def test_video_files_with_one_name_are_one_video() -> None:
    (video,) = _group("A.mp4", "a.MOV").videos
    assert len(video.media_files) == 2


@pytest.mark.parametrize("sidecar", ["A.xmp", "A.raf.dop", "a.XMP", "A.raf.xmp"])
def test_a_file_named_after_a_photo_is_its_sidecar(sidecar: str) -> None:
    media = _group("A.RAF", sidecar)
    assert _things(media) == {
        "photos": [["A.RAF", "+", sidecar]],
        "videos": [],
        "others": [],
    }


def test_a_sidecar_without_its_photo_is_an_other_file() -> None:
    assert _things(_group("A.xmp", "B.jpg", "AB.xmp", "A-1.xmp"))["others"] == [
        ["A-1.xmp"],
        ["A.xmp"],
        ["AB.xmp"],
    ]


def test_dots_belong_to_the_name() -> None:
    media = _group("2026.10.12 Walk.jpg", "2026.10.12 Walk.xmp", "2026.xmp")
    assert _things(media) == {
        "photos": [["2026.10.12 Walk.jpg", "+", "2026.10.12 Walk.xmp"]],
        "videos": [],
        "others": [["2026.xmp"]],
    }


def test_the_longest_name_wins() -> None:
    media = _group(
        "IMG_1.jpg",
        "IMG_1.edit.jpg",
        "IMG_1.xmp",
        "IMG_1.edit.xmp",
        "IMG_1.edit.jpg.dop",
        "IMG_1.other.xmp",
    )
    assert _things(media)["photos"] == [
        ["IMG_1.edit.jpg", "+", "IMG_1.edit.jpg.dop", "IMG_1.edit.xmp"],
        ["IMG_1.jpg", "+", "IMG_1.other.xmp", "IMG_1.xmp"],
    ]


def test_a_photo_and_a_video_with_one_name_are_two_things() -> None:
    media = _group(
        "A.heic",
        "A.mov",
        "A.xmp",
        "A.mov.xmp",
        "A.heic.xmp",
        "A.edit.dop",
    )
    assert _things(media) == {
        "photos": [["A.heic", "+", "A.edit.dop", "A.heic.xmp", "A.xmp"]],
        "videos": [["A.mov", "+", "A.mov.xmp"]],
        "others": [],
    }


def test_a_plain_sidecar_follows_the_video_without_a_photo() -> None:
    assert _things(_group("A.mov", "A.xmp"))["videos"] == [["A.mov", "+", "A.xmp"]]


def test_sidecars_come_first_among_the_files_of_a_thing() -> None:
    (photo,) = _group("A.jpg", "A.xmp", "A.raf").photos
    assert [f.name for f in photo.files] == ["A.xmp", "A.jpg", "A.raf"]


def test_names_are_compared_in_either_unicode_form() -> None:
    media = _group("caf\u00e9.jpg", "cafe\u0301.xmp")
    assert (len(media.photos[0].sidecars), media.others) == (1, ())


def test_every_file_is_in_exactly_one_place_whatever_the_order() -> None:
    names = ["b.mp4", "a.jpg", "a.xmp", "a.mov", "notes.txt", "a.raf", "b.xmp"]
    media = _group(*names)
    assert media == _group(*reversed(names))
    files = [f.name for t in media.photos + media.videos for f in t.files]
    assert sorted(files + [f.name for f in media.others]) == sorted(names)


def test_media_in_a_folder_looks_at_its_own_files(tmp_path: Path) -> None:
    (tmp_path / "a.jpg").write_bytes(b"x")
    (tmp_path / "sub.jpg").mkdir()
    (tmp_path / "sub.jpg" / "b.jpg").write_bytes(b"x")
    media = media_in(tmp_path)
    assert [f.name for t in media.photos for f in t.files] == ["a.jpg"]
