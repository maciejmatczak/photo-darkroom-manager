"""Tests for OsExternalApps, with the OS's process start patched out."""

from __future__ import annotations

import subprocess
from pathlib import Path
from unittest.mock import Mock

import pytest

from photo_darkroom_manager.core.adapters import os_external_apps
from photo_darkroom_manager.core.adapters.os_external_apps import (
    OsExternalApps,
    split_command,
)
from photo_darkroom_manager.core.ports.external_apps import AppFailed


@pytest.fixture
def started(monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, ...]]:
    """Argument lists started (patched; they keep running)."""
    seen: list[tuple[str, ...]] = []

    def popen(argv: tuple[str, ...], **kw: object) -> Mock:
        assert kw["stdout"] is subprocess.DEVNULL
        assert kw["stderr"] is subprocess.DEVNULL
        seen.append(argv)
        return Mock(wait=Mock(side_effect=subprocess.TimeoutExpired("x", 0.5)))

    monkeypatch.setattr(os_external_apps.subprocess, "Popen", popen)
    return seen


def _exits_with(monkeypatch: pytest.MonkeyPatch, code: int) -> None:
    process = Mock(wait=Mock(return_value=code))
    monkeypatch.setattr(os_external_apps.subprocess, "Popen", lambda *_a, **_k: process)


@pytest.mark.parametrize(
    ("command", "argv"),
    [
        ("editor /photos/a", ("editor", "/photos/a")),
        ('editor "D:/My Photos/a"', ("editor", "D:/My Photos/a")),
        (
            r'"C:\Program Files\FastRawViewer.exe" "D:\Photos\2026-10 Walk"',
            (r"C:\Program Files\FastRawViewer.exe", r"D:\Photos\2026-10 Walk"),
        ),
        ("view 'a b'", ("view", "a b")),
    ],
)
def test_a_command_is_split_and_unquoted(command: str, argv: tuple[str, ...]) -> None:
    assert split_command(command) == argv


@pytest.mark.parametrize(
    ("command", "message"),
    [("   ", "Command resolves to empty"), ('echo "unclosed', "quoting")],
)
def test_a_command_that_cannot_be_split_fails(command: str, message: str) -> None:
    with pytest.raises(AppFailed, match=message):
        split_command(command)


def test_a_started_program_runs_on(started: list[tuple[str, ...]]) -> None:
    OsExternalApps().start('editor "D:/My Photos"')
    assert started == [("editor", "D:/My Photos")]


def test_a_quick_clean_exit_is_fine(monkeypatch: pytest.MonkeyPatch) -> None:
    _exits_with(monkeypatch, 0)
    OsExternalApps().start("true")


def test_an_exit_with_an_error_at_once_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    _exits_with(monkeypatch, 7)
    with pytest.raises(AppFailed, match="code 7") as failed:
        OsExternalApps().start("editor a")
    assert failed.value.exit_code == 7
    assert failed.value.command == ("editor", "a")


def test_a_program_that_cannot_start_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    def missing(*_a: object, **_k: object) -> None:
        raise FileNotFoundError("no such program")

    monkeypatch.setattr(os_external_apps.subprocess, "Popen", missing)
    with pytest.raises(AppFailed, match="nothere") as failed:
        OsExternalApps().start("nothere a")
    assert "no such program" in str(failed.value)
    assert failed.value.exit_code is None


def test_a_file_manager_that_cannot_start_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(*_a: object, **_k: object) -> None:
        raise OSError("no file manager")

    monkeypatch.setattr(os_external_apps.os, "startfile", broken, raising=False)
    monkeypatch.setattr(os_external_apps.subprocess, "Popen", broken)
    with pytest.raises(AppFailed, match="no file manager"):
        OsExternalApps().show_folder(tmp_path)


@pytest.fixture
def handed_over(monkeypatch: pytest.MonkeyPatch) -> list[object]:
    """What the system was asked to open, on whichever system (patched)."""
    seen: list[object] = []
    monkeypatch.setattr(os_external_apps.os, "startfile", seen.append, raising=False)
    monkeypatch.setattr(
        os_external_apps.subprocess, "Popen", lambda argv, **_k: seen.append(argv)
    )
    return seen


def test_a_viewed_file_is_handed_to_the_system(
    tmp_path: Path, handed_over: list[object]
) -> None:
    OsExternalApps().view_file(tmp_path / "a.jpg")
    assert str(tmp_path / "a.jpg") in str(handed_over[0]).replace("\\\\", "\\")


def test_a_shown_file_is_marked_in_its_folder_and_not_opened(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, handed_over: list[object]
) -> None:
    monkeypatch.setattr(os_external_apps.sys, "platform", "win32")
    file = tmp_path / "a, b" / "run.bat"
    OsExternalApps().show_file(file)
    assert handed_over == [f'explorer /select,"{file}"']


def test_a_file_nothing_can_open_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(*_a: object, **_k: object) -> None:
        raise OSError("no application")

    monkeypatch.setattr(os_external_apps.os, "startfile", broken, raising=False)
    monkeypatch.setattr(os_external_apps.subprocess, "Popen", broken)
    with pytest.raises(AppFailed, match="no application"):
        OsExternalApps().view_file(tmp_path / "a.jpg")
