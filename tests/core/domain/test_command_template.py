"""Tests for command templates."""

from pathlib import Path

import pytest

from photo_darkroom_manager.core.domain.command_template import (
    FIRST_IMAGE,
    FOLDER,
    CommandTemplate,
    TemplateBroken,
)


def test_tokens_are_listed() -> None:
    template = CommandTemplate('app "{folder}" {first_image_in_folder} {{x}}')
    assert template.tokens == {FOLDER, FIRST_IMAGE}


def test_render_replaces_every_token() -> None:
    template = CommandTemplate('app "{folder}" {{x}}')
    assert template.render({FOLDER: Path("d")}) == f'app "{Path("d")}" {{x}}'


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("  ", "empty"),
        ("app {nope}", "Unknown placeholder"),
        ("app {}", "Unknown placeholder"),
        ("app {folder", "Invalid command template"),
    ],
)
def test_a_broken_template_says_why(text: str, message: str) -> None:
    with pytest.raises(TemplateBroken, match=message):
        _ = CommandTemplate(text).tokens


def test_render_needs_every_token_used() -> None:
    with pytest.raises(KeyError):
        CommandTemplate("app {first_image_in_folder}").render({FOLDER: Path("d")})
