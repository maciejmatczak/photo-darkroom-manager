# Change scenarios

Changes we expect. They test the design: each should touch the one module that
owns the knowledge, plus what shows it to the user. Check a new design against
them, and add a scenario when a new kind of change becomes likely.

| # | Change | Should touch |
| --- | --- | --- |
| 1 | A batch publishes to an album of another name | `domain/showroom.py`, `application/publishing.py`, and where the choice is kept |
| 2 | A tweak to what is tidy | `domain/tidy_recipe.py` |
| 3 | Renaming a batch follows in the showroom and archive | `application/renaming.py` |
| 4 | A batch's name gains a time | `domain/batch.py` |
| 5 | Another way to see the darkroom, as by device | `gui/page/tree/`, never the folders |
| 6 | Files are moved by rclone | A new adapter, one line in `compose`, `Settings.unavailable` |
| 7 | A question is added to or dropped from a use case | That use case's `needs_confirmation` |
| 8 | A new image or video format | `domain/media.py` |
| 9 | A warning is added to a preview | That use case |
| 10 | A new screen layout | `gui/page/` only, not the server's API |

## Notes

### 1. Albums

The questions are in [the plan](../plans/showroom-albums.md).

### 3. A rename follows

Not decided. What is known:

- In the archive it is one folder rename for all devices, or a merge when the
  new name is there already, with clashes as when archiving. That breaks no
  promise: no file is lost or replaced.
- In the showroom it is harder. An album is shared and has no device folders,
  so nothing says which device a file in it came from.
- The other areas go first and the darkroom last. If the network fails halfway,
  the batch keeps its old name and the rename can simply be run again.
- An area that cannot be reached is a refusal before the start.

### 6. rclone

Open question: does rclone keep the promises in `core/ports/file_transfer.py`?
The port's shared tests answer it. The port takes the whole list of moves at
once, which suits one rclone call, and removing emptied folders is on the port
because rclone does that as part of a move.
