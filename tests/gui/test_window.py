"""A window that cannot start says why. No window and no message box is shown:
the window itself is checked by ``tests/end_to_end``."""

import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from photo_darkroom_manager.gui import window


@pytest.fixture
def said(monkeypatch: pytest.MonkeyPatch) -> list[tuple[Exception, Path | None]]:
    """What the user would have been told."""
    told: list[tuple[Exception, Path | None]] = []
    monkeypatch.setattr(
        window, "_say_why_it_failed", lambda error, log: told.append((error, log))
    )
    monkeypatch.setattr(window, "_show_window", lambda: None)
    return told


def set_engine(monkeypatch: pytest.MonkeyPatch, engine: str) -> None:
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(
        window,
        "load_window_library",
        lambda: SimpleNamespace(renderer=engine),
    )


def test_a_start_that_works_says_nothing(
    monkeypatch: pytest.MonkeyPatch, said: list[tuple[Exception, Path | None]]
) -> None:
    set_engine(monkeypatch, "edgechromium")

    window.main()

    assert said == []


def test_without_webview2_the_user_is_told_where_to_get_it(
    monkeypatch: pytest.MonkeyPatch, said: list[tuple[Exception, Path | None]]
) -> None:
    set_engine(monkeypatch, "mshtml")

    with pytest.raises(RuntimeError):
        window.main()

    ((error, log_file),) = said
    assert "WebView2" in str(error)
    assert log_file is not None


def test_a_log_folder_that_cannot_be_made_is_told_too(
    monkeypatch: pytest.MonkeyPatch, said: list[tuple[Exception, Path | None]]
) -> None:
    def refuse(**_: object) -> None:
        raise PermissionError("access is denied: the logs folder")

    monkeypatch.setattr(window, "configure_logging", refuse)

    with pytest.raises(PermissionError):
        window.main()

    ((error, log_file),) = said
    assert "logs folder" in str(error)
    assert log_file is None
