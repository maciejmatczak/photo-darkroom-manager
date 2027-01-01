"""Refuse to build a wheel without the built page.

An editable install (``uv sync``) runs from the source and needs no page, so
that developing the core needs no Node.
"""

from pathlib import Path

# Only installed while building.
from hatchling.builders.hooks.plugin.interface import (  # ty: ignore[unresolved-import]
    BuildHookInterface,
)

PAGE = "src/photo_darkroom_manager/gui/page"
BUILT_INDEX = "src/photo_darkroom_manager/gui/built/index.html"


class RequireBuiltPage(BuildHookInterface):
    def initialize(self, version: str, build_data: dict) -> None:
        if version == "editable":
            return
        if not (Path(self.root) / BUILT_INDEX).is_file():
            raise RuntimeError(
                "The GUI's page is not built, so the package would have no GUI. "
                f"Run first, with Node 22: cd {PAGE} && npm ci && npm run build"
            )
