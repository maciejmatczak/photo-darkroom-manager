"""A command template: how the user starts an outside program on a folder.

The template is the command line with tokens in braces: ``{folder}`` for
the folder, ``{first_image_in_folder}`` for an image in it; ``{{`` and
``}}`` are literal braces.

Promises: a template either lists its tokens or is refused with
``TemplateBroken``, whose message says why; ``render`` replaces every token
and nothing else. How the line is split into a program and arguments, and
how a program starts, is the OS's, not the template's. Nothing here reads
the disk.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from string import Formatter

from photo_darkroom_manager.core.domain.refusal import Refusal

__all__ = ["FIRST_IMAGE", "FOLDER", "TOKENS", "CommandTemplate", "TemplateBroken"]

FOLDER = "folder"
"""The folder opened, a full path."""
FIRST_IMAGE = "first_image_in_folder"
"""An image directly in the folder, the first by name."""
TOKENS = frozenset({FOLDER, FIRST_IMAGE})


class TemplateBroken(Refusal):
    """A template cannot be rendered: empty, an unknown token, bad braces.

    Args:
        message: What is wrong, in one line.
        detail: The part of the template at fault; ``None`` if none.
    """

    def __init__(self, message: str, detail: str | None = None) -> None:
        super().__init__(message if detail is None else f"{message}: {detail}")
        self.message = message
        self.detail = detail


@dataclass(frozen=True)
class CommandTemplate:
    """A command line with tokens, as the user wrote it."""

    text: str

    @property
    def tokens(self) -> frozenset[str]:
        """The tokens the template uses.

        Raises:
            TemplateBroken: The template is empty, uses an unknown token, or
                has an unmatched brace.
        """
        if not self.text.strip():
            raise TemplateBroken("Command is empty")
        try:
            fields = [f for _, f, _, _ in Formatter().parse(self.text) if f is not None]
        except ValueError as error:
            raise TemplateBroken("Invalid command template", str(error)) from None
        for field in fields:
            if field not in TOKENS:
                raise TemplateBroken("Unknown placeholder in command", repr(field))
        return frozenset(fields)

    def render(self, values: Mapping[str, Path]) -> str:
        """The command line with each token replaced by its value in *values*.

        Raises:
            TemplateBroken: As ``tokens``.
            KeyError: *values* lacks a token the template uses.
        """
        missing = self.tokens - values.keys()
        if missing:
            raise KeyError(sorted(missing)[0])
        return self.text.format_map({k: str(v) for k, v in values.items()})
