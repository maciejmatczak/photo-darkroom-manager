"""The folder dialog: where it starts, and one at a time. No dialog is shown."""

import threading
from pathlib import Path

import pytest

from photo_darkroom_manager.gui.folder_chooser import FolderChooser


def test_the_dialog_starts_at_the_folder_the_field_names(tmp_path: Path) -> None:
    asked: list[Path | None] = []

    def ask(start: Path | None) -> str:
        asked.append(start)
        return str(tmp_path / "picked")

    chooser = FolderChooser(ask)

    assert chooser.choose(f'"{tmp_path}"') == str(tmp_path / "picked")
    chooser.choose(str(tmp_path / "gone"))
    assert asked == [tmp_path, None]


@pytest.mark.parametrize("text", ["", "relative", "a\0b"])
def test_an_unusable_text_starts_the_dialog_nowhere(text: str) -> None:
    asked: list[Path | None] = []

    FolderChooser(asked.append).choose(text)

    assert asked == [None]


def test_while_a_dialog_is_open_no_second_one_is() -> None:
    opened, close = threading.Event(), threading.Event()
    asked: list[Path | None] = []

    def ask(start: Path | None) -> None:
        asked.append(start)
        opened.set()
        assert close.wait(30)

    chooser = FolderChooser(ask)
    first = threading.Thread(target=chooser.choose, args=("",))
    first.start()
    assert opened.wait(30)

    assert chooser.choose("") is None
    close.set()
    first.join(30)

    assert len(asked) == 1


def test_a_dialog_that_fails_does_not_stop_the_next_one() -> None:
    asked: list[Path | None] = []

    def ask(start: Path | None) -> None:
        asked.append(start)
        raise OSError("no dialog")

    chooser = FolderChooser(ask)

    for _ in range(2):
        with pytest.raises(OSError):
            chooser.choose("")

    assert len(asked) == 2
