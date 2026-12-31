"""Where the settings, logs and data folders are, and that runs stay there.

No test here touches a user's folder: ``platformdirs`` is replaced by fake
folders wherever the last level of precedence is reached.
"""

import ast
import os
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

import platformdirs
import pytest

from photo_darkroom_manager.core import (
    Settings,
    StopOrSkip,
    build_core,
    configure_logging,
    darkroom_path,
    open_setup,
)
from photo_darkroom_manager.core.compose import app_folders

HOME_VARIABLE = app_folders.HOME_VARIABLE
REPOSITORY = Path(__file__).resolve().parents[3]
SOURCE = REPOSITORY / "src"

FOLDERS: dict[str, Callable[[], Path]] = {
    "config": app_folders.settings_folder,
    "logs": app_folders.logs_folder,
    "data": app_folders.data_folder,
}


def _fake_checkout(root: Path, project: str = "photo-darkroom-manager") -> Path:
    """A source tree under *root*; return its package folder."""
    package = root / "src" / "photo_darkroom_manager"
    package.mkdir(parents=True)
    (root / "pyproject.toml").write_text(
        f'[project]\nname = "{project}"\n', encoding="utf-8"
    )
    return package


@pytest.fixture
def user_folders(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict[str, Path]:
    """Stand-ins for the user's folders, so the real ones are never named."""
    folders = {name: tmp_path / "user" / name for name in FOLDERS}
    for function, name in (
        ("user_config_dir", "config"),
        ("user_log_dir", "logs"),
        ("user_data_dir", "data"),
    ):
        monkeypatch.setattr(
            platformdirs, function, lambda *_a, _n=name, **_k: str(folders[_n])
        )
    return folders


def _install_package_at(monkeypatch: pytest.MonkeyPatch, package: Path) -> None:
    monkeypatch.setattr(app_folders, "PACKAGE_FOLDER", package)


@pytest.mark.parametrize("name", FOLDERS)
def test_home_variable_wins_over_a_checkout(
    name: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _install_package_at(monkeypatch, _fake_checkout(tmp_path / "checkout"))
    monkeypatch.setenv(HOME_VARIABLE, str(tmp_path / "home"))
    assert FOLDERS[name]() == tmp_path / "home" / name


@pytest.mark.parametrize("name", FOLDERS)
@pytest.mark.parametrize("value", [None, ""])
def test_a_checkout_keeps_its_folders_inside_itself(
    name: str,
    value: str | None,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    user_folders: dict[str, Path],
) -> None:
    _install_package_at(monkeypatch, _fake_checkout(tmp_path / "checkout"))
    if value is None:
        monkeypatch.delenv(HOME_VARIABLE)
    else:
        monkeypatch.setenv(HOME_VARIABLE, value)
    assert FOLDERS[name]() == tmp_path / "checkout" / ".dev" / name


def _installed_wheel(root: Path) -> Path:
    package = root / ".venv" / "Lib" / "site-packages" / "photo_darkroom_manager"
    package.mkdir(parents=True)
    # Even inside a checkout, an installed wheel is not the checkout's code.
    (root / "pyproject.toml").write_text(
        '[project]\nname = "photo-darkroom-manager"\n', encoding="utf-8"
    )
    return package


def _other_project(root: Path) -> Path:
    return _fake_checkout(root, project="something-else")


def _no_pyproject(root: Path) -> Path:
    package = _fake_checkout(root)
    (root / "pyproject.toml").unlink()
    return package


def _broken_pyproject(root: Path) -> Path:
    package = _fake_checkout(root)
    (root / "pyproject.toml").write_bytes(b"\xff[project")
    return package


def _pyproject_without_a_project_table(root: Path) -> Path:
    package = _fake_checkout(root)
    (root / "pyproject.toml").write_text('project = "text"\n', encoding="utf-8")
    return package


@pytest.mark.parametrize("name", FOLDERS)
@pytest.mark.parametrize(
    "make_package",
    [
        _installed_wheel,
        _other_project,
        _no_pyproject,
        _broken_pyproject,
        _pyproject_without_a_project_table,
    ],
)
def test_outside_a_checkout_the_user_folders_are_used(
    name: str,
    make_package: Callable[[Path], Path],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    user_folders: dict[str, Path],
) -> None:
    _install_package_at(monkeypatch, make_package(tmp_path / "root"))
    monkeypatch.delenv(HOME_VARIABLE)
    assert FOLDERS[name]() == user_folders[name]


def test_this_repository_counts_as_a_checkout(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv(HOME_VARIABLE)
    monkeypatch.chdir(Path(sys.prefix))
    assert app_folders.settings_folder() == REPOSITORY / ".dev" / "config"


def test_an_explicit_folder_wins_over_everything(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(HOME_VARIABLE, str(tmp_path / "home"))
    config, logs, data = (tmp_path / n for n in ("given-c", "given-l", "given-d"))
    darkroom, showroom, archive = (tmp_path / n for n in ("dark", "show", "arch"))
    batch = darkroom / "Camera/2026/2026-10 Walk"
    for folder in (batch, showroom, archive):
        folder.mkdir(parents=True)
    (batch / "a.jpg").write_bytes(b"a")

    log_file = configure_logging(logs_dir=logs)
    settings = Settings(darkroom, showroom, archive)
    open_setup(config).store(settings)
    core = build_core(settings, logs / "runs", data)
    path = darkroom_path("Camera/2026/2026-10 Walk")
    preview = core.tidying.prepare(path)
    core.tidying.run(path, preview.fingerprint, StopOrSkip.STOP, _NoWatch())

    assert log_file is not None and log_file.parent == logs
    assert (config / "config.yaml").is_file()
    assert any((logs / "runs").iterdir())
    assert any(data.iterdir())
    assert not (tmp_path / "home").exists()


class _NoWatch:
    def progress(self, done: int, total: int, current: Path | None) -> None:
        pass

    def cancelled(self) -> bool:
        return False


def _imports_platformdirs(module: Path) -> bool:
    tree = ast.parse(module.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            names = [node.module or ""]
        else:
            continue
        if any(name.split(".")[0] == "platformdirs" for name in names):
            return True
    return False


def test_only_app_folders_imports_platformdirs() -> None:
    importers = [
        module.relative_to(SOURCE).as_posix()
        for module in SOURCE.rglob("*.py")
        if _imports_platformdirs(module)
    ]
    assert importers == ["photo_darkroom_manager/core/compose/app_folders.py"]


# Runs the CLI as `darkroom` would, with every user folder lookup made fatal.
_RUN_MAIN_WITHOUT_USER_FOLDERS = """
import platformdirs

def forbidden(*args, **kwargs):
    raise SystemExit("looked up a user folder")

platformdirs.user_config_dir = forbidden
platformdirs.user_data_dir = forbidden
platformdirs.user_log_dir = forbidden

from photo_darkroom_manager.cli import main

raise SystemExit(main())
"""


def _files_under(folder: Path) -> dict[str, int]:
    return {
        path.as_posix(): path.stat().st_mtime_ns
        for path in folder.rglob("*")
        if path.is_file()
    }


def test_main_from_the_checkout_writes_only_under_the_home_variable(
    tmp_path: Path,
) -> None:
    home = tmp_path / "home"
    darkroom, showroom, archive = (tmp_path / n for n in ("dark", "show", "arch"))
    batch = darkroom / "Camera/2026/2026-10 Walk"
    for folder in (batch, showroom, archive):
        folder.mkdir(parents=True)
    (batch / "a.jpg").write_bytes(b"a")
    checkout_folders_before = _files_under(REPOSITORY / ".dev")

    def darkroom_command(*argv: str) -> None:
        finished = subprocess.run(
            [sys.executable, "-c", _RUN_MAIN_WITHOUT_USER_FOLDERS, *argv],
            cwd=REPOSITORY,
            env=os.environ | {HOME_VARIABLE: str(home)},
            capture_output=True,
            encoding="utf-8",
        )
        assert finished.returncode == 0, finished.stderr

    darkroom_command(
        "config", "set", "darkroom", str(darkroom),
        "showroom", str(showroom), "archive", str(archive),
    )  # fmt: skip
    darkroom_command("tidy", "id:Camera/2026/2026-10 Walk", "--yes")

    assert (home / "config" / "config.yaml").is_file()
    assert any((home / "logs").glob("*.log"))
    assert any((home / "logs" / "runs").iterdir())
    assert any((home / "data").iterdir())
    assert _files_under(REPOSITORY / ".dev") == checkout_folders_before
