"""Filesystem helpers: empty-folder pruning and the archive's merge preview.

Moving files is the file transfer's (``adapters/builtin_transfer``); the
pruning here delegates to it.
"""

from pathlib import Path

import structlog

from photo_darkroom_manager.core.adapters.builtin_transfer import BuiltinTransfer
from photo_darkroom_manager.core.ports.run_log import RunLogger

__all__ = [
    "collect_leaf_paths",
    "preview_merge_into_archive",
    "prune_empty_dirs",
]

log = structlog.get_logger(__name__)


def _paths_blocking_merge(dest: Path) -> bool:
    """True if *dest* already exists in a way that blocks a file move there."""
    return dest.exists() or dest.is_symlink()


def collect_leaf_paths(source_dir: Path) -> list[Path]:
    """List files and non-directory symlinks under *source_dir* (sorted)."""
    out: list[Path] = []
    for p in sorted(source_dir.rglob("*")):
        if p.is_dir() and not p.is_symlink():
            continue
        out.append(p)
    return out


def prune_empty_dirs(top: Path) -> None:
    """Remove empty directories under *top*, bottom-up, then *top* if empty.

    Raises:
        OSError: An empty folder could not be removed (held open); the
            others were.
    """
    kept = BuiltinTransfer().remove_empty_folders(top.resolve(), RunLogger(log))
    if kept:
        names = ", ".join(str(folder) for folder in kept)
        raise OSError(f"could not remove {len(kept)} empty folder(s): {names}")


def preview_merge_into_archive(
    source_dir: Path,
    dest_root: Path,
) -> tuple[tuple[Path, ...], tuple[tuple[Path, Path], ...]]:
    """Resolve paths and compute leaf files plus blocking destination conflicts.

    Does not move files; the archive action plans its moves from the result.
    """
    source_dir = source_dir.resolve()
    dest_root = dest_root.resolve()
    if not source_dir.exists():
        raise ValueError(f"Source directory does not exist: {source_dir}")
    if not source_dir.is_dir():
        raise ValueError(f"Source is not a directory: {source_dir}")

    leaves = collect_leaf_paths(source_dir)
    duplicates: list[tuple[Path, Path]] = []
    for src in leaves:
        rel = src.relative_to(source_dir)
        dst = dest_root / rel
        if _paths_blocking_merge(dst):
            duplicates.append((src, dst))

    return tuple(leaves), tuple(duplicates)
