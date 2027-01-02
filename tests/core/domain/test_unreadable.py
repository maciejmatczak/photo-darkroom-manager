"""Tests for the words for what cannot be read, and the refusal for it."""

import errno

import pytest

from photo_darkroom_manager.core.domain.refusal import Refusal
from photo_darkroom_manager.core.domain.unreadable import (
    Unreadable,
    refusing_unreadable,
    why_unreadable,
)


@pytest.mark.parametrize(
    ("error", "words"),
    [
        (PermissionError(errno.EACCES, "Permission denied"), "no permission"),
        (FileNotFoundError(errno.ENOENT, "No such file"), "it is not there"),
        (NotADirectoryError(errno.ENOTDIR, "Not a directory"), "it is not a folder"),
        (OSError(errno.EIO, "Input/output error"), "Input/output error"),
        (OSError("the network is gone"), "the network is gone"),
        (OSError(), "OSError"),
    ],
)
def test_the_reason_is_in_plain_words(error: OSError, words: str) -> None:
    assert why_unreadable(error) == words


def test_what_could_not_be_read_is_refused_by_name() -> None:
    with (
        pytest.raises(Unreadable, match=r"^/a/b cannot be read: no permission$"),
        refusing_unreadable(),
    ):
        raise PermissionError(errno.EACCES, "Permission denied", "/a/b")
    assert issubclass(Unreadable, Refusal)


def test_other_errors_pass_through() -> None:
    with pytest.raises(ValueError), refusing_unreadable():
        raise ValueError
