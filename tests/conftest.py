"""Shared pytest fixtures."""

import os
import shutil
import subprocess
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import pytest
import yaml

from photo_darkroom_manager.core import Core, Settings, build_core
from photo_darkroom_manager.core.compose.logging import reset_logging_state_for_tests


@dataclass(frozen=True, slots=True)
class Roots:
    """Temp library roots a test is set up with."""

    darkroom: Path
    showroom: Path
    archive: Path


def write_config(path: Path, roots: Roots | None = None, **values: object) -> Path:
    """Write a YAML config with *roots* and extra *values*; return *path*."""
    data: dict[str, object] = {}
    if roots is not None:
        data |= {
            "darkroom": str(roots.darkroom),
            "showroom": str(roots.showroom),
            "archive": str(roots.archive),
        }
    data |= values
    path.write_text(yaml.safe_dump(data), encoding="utf-8")
    return path


def link_dir(link: Path, target: Path) -> None:
    """Make *link* a directory symlink to *target* (a junction on Windows)."""
    try:
        link.symlink_to(target, target_is_directory=True)
    except OSError as error:
        if os.name != "nt":
            raise pytest.skip.Exception(
                f"Directory symlinks unavailable: {error}"
            ) from error
        # Windows without symlink rights: a junction is an equivalent link.
        subprocess.run(
            ["cmd.exe", "/c", "mklink", "/J", str(link), str(target)],
            check=True,
            capture_output=True,
        )


@pytest.fixture
def darkroom_root(tmp_path: Path) -> Path:
    d = tmp_path / "darkroom"
    d.mkdir()
    return d


@pytest.fixture
def showroom_root(tmp_path: Path) -> Path:
    s = tmp_path / "showroom"
    s.mkdir()
    return s


@pytest.fixture
def archive_root(tmp_path: Path) -> Path:
    a = tmp_path / "archive"
    a.mkdir()
    return a


@pytest.fixture
def roots(darkroom_root: Path, showroom_root: Path, archive_root: Path) -> Roots:
    return Roots(
        darkroom=darkroom_root.resolve(),
        showroom=showroom_root.resolve(),
        archive=archive_root.resolve(),
    )


@pytest.fixture(autouse=True)
def _isolate_environment(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[None]:
    """Keep tests away from the user's config, logs and data folders."""
    for module, name, folder in (
        ("compose.logging", "user_log_dir", "logs"),
        ("compose", "user_log_dir", "logs"),
        ("compose", "user_data_dir", "data"),
        ("compose", "user_config_dir", "config"),
    ):
        monkeypatch.setattr(
            f"photo_darkroom_manager.core.{module}.{name}",
            lambda *_a, _folder=folder, **_k: str(tmp_path / _folder),
        )
    yield
    reset_logging_state_for_tests()


def _remove_gitkeep_files(root: Path) -> None:
    """Strip placeholder files used only so empty dirs stay in git."""
    for path in root.glob("**/.gitkeep"):
        path.unlink()


@dataclass(frozen=True, slots=True)
class PhotoSetup:
    """Writable three-root layout (darkroom / showroom / archive) plus a core."""

    roots: Roots
    core: Core

    def darkroom_has_dir(self, relative: Path) -> Path:
        """Resolve ``relative`` under darkroom; assert it exists as a directory."""
        path = self.roots.darkroom / relative
        assert path.is_dir(), (
            "Missing tests/data darkroom fixtures; run "
            "`uv run python tests/data/create_test_data_fixtures.py` "
            "from the repo root."
        )
        return path


@pytest.fixture
def data_dir() -> Path:
    """Path to the committed tests/data tree (read-only source)."""
    return Path(__file__).resolve().parent / "data"


@pytest.fixture
def photo_setup(tmp_path: Path, data_dir: Path) -> PhotoSetup:
    """Copy ``tests/data`` into ``tmp_path``; return a :class:`PhotoSetup` wrapper.

    Mirrors a real install: writable darkroom, showroom, and archive trees built
    from the shared fixture scaffold, and a core over them.
    """
    root = tmp_path / "workspace"
    shutil.copytree(data_dir, root)
    _remove_gitkeep_files(root)
    (
        root
        / "darkroom/Camera/2026/2026-03 publish will fail empty publish dir/PUBLISH"
    ).mkdir(exist_ok=True)
    roots = Roots(
        darkroom=(root / "darkroom").resolve(),
        showroom=(root / "showroom").resolve(),
        archive=(root / "archive").resolve(),
    )
    settings = Settings(roots.darkroom, roots.showroom, roots.archive)
    core = build_core(settings, tmp_path / "logs", tmp_path / "data")
    return PhotoSetup(roots=roots, core=core)


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    """Mark every test ``contract`` unless it is explicitly ``internal``.

    ``contract`` tests pin user-visible behaviour the core redesign must keep;
    ``internal`` tests cover private helpers or behaviour planned to change
    (see docs/core-split/ROADMAP.md, Phase 0). Select with ``-m contract``.
    """
    for item in items:
        if item.get_closest_marker("internal") is None:
            item.add_marker(pytest.mark.contract)
