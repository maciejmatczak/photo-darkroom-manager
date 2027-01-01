from __future__ import annotations

from pathlib import Path


def _mkdir(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)


def _touch_empty(path: Path) -> None:
    _mkdir(path.parent)
    path.write_bytes(b"")


def _write(path: Path, content: bytes) -> None:
    _mkdir(path.parent)
    path.write_bytes(content)


def main() -> None:
    data = Path(__file__).resolve().parent

    # Roots
    _mkdir(data / "darkroom")
    _mkdir(data / "showroom")
    _mkdir(data / "archive")

    darkroom_2026 = data / "darkroom" / "2026"

    # 2026-03 publish basic success
    _touch_empty(
        darkroom_2026 / "2026-03 publish basic success/Camera/PUBLISH/export_0001.jpg"
    )
    _touch_empty(
        darkroom_2026 / "2026-03 publish basic success/Camera/PUBLISH/export_0001.xmp"
    )
    _touch_empty(
        darkroom_2026 / "2026-03 publish basic success/Camera/PUBLISH/export_0002.jpg"
    )

    # 2026-03 publish will overwrite conflicts
    _touch_empty(
        darkroom_2026
        / "2026-03 publish will overwrite conflicts/Camera/PUBLISH/same_name_0001.jpg"
    )
    _touch_empty(
        data
        / "showroom"
        / "2026"
        / "2026-03 publish will overwrite conflicts"
        / "same_name_0001.jpg"
    )

    # 2026-03 publish will fail missing publish dir (no PUBLISH/)
    _touch_empty(
        darkroom_2026 / "2026-03 publish will fail missing publish dir/Camera/.gitkeep"
    )

    # 2026-03 publish will fail empty publish dir (device folder in git; PUBLISH empty)
    _touch_empty(
        darkroom_2026 / "2026-03 publish will fail empty publish dir/Camera/.gitkeep"
    )
    _mkdir(darkroom_2026 / "2026-03 publish will fail empty publish dir/Camera/PUBLISH")

    # 2026-03 publish will fail publish has subdir (PUBLISH contains nested/)
    _touch_empty(
        darkroom_2026
        / "2026-03 publish will fail publish has subdir/Camera/PUBLISH/nested/.gitkeep"
    )
    _touch_empty(
        darkroom_2026
        / "2026-03 publish will fail publish has subdir/Camera"
        / "PUBLISH/export_ignored.jpg"
    )

    # 2026-03 tidy basic moves jpg and xmp (untidy in the device's folder)
    _touch_empty(
        darkroom_2026 / "2026-03 tidy basic moves jpg and xmp/Camera/IMG_0001.jpg"
    )
    _touch_empty(
        darkroom_2026 / "2026-03 tidy basic moves jpg and xmp/Camera/IMG_0001.xmp"
    )
    _touch_empty(
        darkroom_2026 / "2026-03 tidy basic moves jpg and xmp/Camera/IMG_0002.jpg"
    )

    # 2026-03 archive basic success
    _touch_empty(
        darkroom_2026 / "2026-03 archive basic success/Camera/PHOTOS/keep_0001.jpg"
    )
    _touch_empty(
        darkroom_2026 / "2026-03 archive basic success/Camera/VIDEOS/clip_0001.mp4"
    )
    _touch_empty(
        darkroom_2026 / "2026-03 archive basic success/Camera/nested/IMG_1001.jpg"
    )
    _touch_empty(
        darkroom_2026 / "2026-03 archive basic success/Camera/nested/IMG_1001.xmp"
    )

    # 2026-03 archive will fail on conflict
    _touch_empty(
        darkroom_2026
        / "2026-03 archive will fail on conflict/Camera/PHOTOS/conflict_0001.jpg"
    )
    # Other content than the darkroom's: the same content would be an
    # interrupted archive run ("already there"), not a conflict.
    _write(
        data
        / "archive"
        / "2026"
        / "2026-03 archive will fail on conflict"
        / "Camera"
        / "PHOTOS"
        / "conflict_0001.jpg",
        b"archived earlier",
    )


if __name__ == "__main__":
    main()
