"""Tests for fingerprints."""

from dataclasses import dataclass
from enum import Enum
from pathlib import Path, PurePosixPath, PureWindowsPath

from photo_darkroom_manager.core.domain.fingerprint import fingerprint


class Choice(Enum):
    STOP = "stop"
    SKIP = "skip"


@dataclass(frozen=True)
class Plan:
    path: Path
    items: tuple[str, ...]


def test_equal_values_give_equal_fingerprints() -> None:
    assert fingerprint(Plan(Path("a"), ("x",))) == fingerprint(Plan(Path("a"), ("x",)))
    assert len(fingerprint("x")) == 12


def test_any_change_gives_another_fingerprint() -> None:
    assert fingerprint(Plan(Path("a"), ("x",))) != fingerprint(Plan(Path("a"), ()))
    assert fingerprint(Choice.STOP) != fingerprint(Choice.SKIP)


def test_paths_hash_the_same_on_every_system() -> None:
    assert fingerprint(PureWindowsPath("a\\b")) == fingerprint(PurePosixPath("a/b"))


def test_sets_and_mappings_hash_in_a_fixed_order() -> None:
    assert fingerprint({"b", "a"}) == fingerprint({"a", "b"})
    assert fingerprint({"a": 1, "b": 2}) == fingerprint({"b": 2, "a": 1})
