"""Where the app keeps its settings, logs and data when nobody says.

The only module that decides these folders, and the only one that imports
``platformdirs``. A folder a client passes in (``config_dir``, ``log_dir``,
``logs_dir``, ``data_dir``) wins; otherwise the first of:

1. ``PHOTO_DARKROOM_MANAGER_HOME``, when set and not empty: ``config/``,
   ``logs/`` and ``data/`` under it;
2. the code running from a source checkout (an editable install included):
   the same three under ``<checkout>/.dev/``;
3. the user's folders for the app.

Promise: code running from a source checkout never gets a user's folder
while its ``pyproject.toml`` can be read. A check that cannot be made counts
as "not a checkout"; it never raises.

Asking for a folder creates nothing.
"""

from __future__ import annotations

import os
import tomllib
from pathlib import Path

import platformdirs

APP_NAME = "photo-darkroom-manager"
"""The project's name, also its name in the user's folders."""
HOME_VARIABLE = "PHOTO_DARKROOM_MANAGER_HOME"
CHECKOUT_HOME = ".dev"
"""Where a source checkout keeps its folders, under the checkout."""

PACKAGE_FOLDER = Path(__file__).parents[2]
"""The folder of the imported ``photo_darkroom_manager`` package."""


def settings_folder() -> Path:
    """The folder holding the settings file."""
    return _under_app_home("config") or Path(platformdirs.user_config_dir(APP_NAME))


def logs_folder() -> Path:
    """The folder of the app log; run logs go into its ``runs`` folder."""
    return _under_app_home("logs") or Path(platformdirs.user_log_dir(APP_NAME))


def data_folder() -> Path:
    """The folder of the run lock."""
    return _under_app_home("data") or Path(platformdirs.user_data_dir(APP_NAME))


def _under_app_home(name: str) -> Path | None:
    """*name* under the folder that replaces the user's ones, if one does."""
    if home := os.environ.get(HOME_VARIABLE):
        return Path(home) / name
    if checkout := _source_checkout():
        return checkout / CHECKOUT_HOME / name
    return None


def _source_checkout() -> Path | None:
    """The root of the source checkout the package is imported from, if any."""
    source = PACKAGE_FOLDER.parent
    if PACKAGE_FOLDER.name != "photo_darkroom_manager" or source.name != "src":
        return None
    try:
        with (source.parent / "pyproject.toml").open("rb") as file:
            project = tomllib.load(file)["project"]["name"]
    except (OSError, ValueError, KeyError, TypeError):
        return None
    return source.parent if project == APP_NAME else None
