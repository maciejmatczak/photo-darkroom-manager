"""What lies in a batch but in no device's folder, and so has no device.

An action on a whole batch works on its device folders. Files directly in the
batch, and the darkroom's own folders (``PHOTOS``, ``VIDEOS``, ``PUBLISH``)
when they are there instead of in a device's folder, are left to the user. A project
folder is where it belongs, so it is not among them.

Promises: it changes nothing, and names all of it: a batch whose device and
project folders are done and for which this is empty has nothing else in it.
"""

from __future__ import annotations

from photo_darkroom_manager.core.domain.darkroom import Darkroom
from photo_darkroom_manager.core.domain.darkroom_path import DarkroomPath
from photo_darkroom_manager.core.domain.folder_view import FolderKind
from photo_darkroom_manager.core.domain.runs import LeftAlone

__all__ = ["without_device"]


def without_device(darkroom: Darkroom, batch: DarkroomPath) -> list[LeftAlone]:
    """What is in the batch at *batch* and in no device's folder, with what to
    do about it: one entry for all the files, and one for each folder.

    Raises:
        OSError: The batch cannot be listed.
    """
    files = 0
    folders: list[LeftAlone] = []
    for entry in sorted(darkroom.on_disk(batch).iterdir()):
        if not entry.is_dir():
            files += 1
        elif (
            darkroom.kind_of_child(FolderKind.BATCH, entry.name)
            is FolderKind.UNRECOGNISED
        ):
            folders.append(
                LeftAlone(
                    DarkroomPath(batch / entry.name),
                    "directly in the batch: it belongs in a device's folder",
                )
            )
    if not files:
        return folders
    which, them = ("1 file", "it") if files == 1 else (f"{files} files", "them")
    loose = f"{which} directly in the batch: move {them} into a device's folder"
    return [LeftAlone(batch, loose), *folders]
