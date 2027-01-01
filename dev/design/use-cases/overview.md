# Overview

Seeing what the darkroom holds and what waits. It changes nothing. Modules:
`application/overview.py`, `application/whereabouts.py` and
`application/run_status.py`.

## Steps

1. Read the folders of the darkroom, or of one part of it.
2. Decide [what each folder is](../knowledge.md#darkroom-layout).
3. Count its photos, videos, sidecars and other files, and how many of them are
   untidy.
4. Add the numbers up the tree.
5. Show it, with [what each folder allows](../knowledge.md#the-folder-tree).

On the side, for each batch: does it have an album, does it have a folder in
the archive, and which other devices share its album?

## Choices, and why

- **The core keeps no tree.** It reads the disk each time, and the client keeps
  what it shows. Nothing in the core can go stale, and the window and the
  command line need no different care.
- **The tree works out its own sums.** After a change, a report names the
  folders to read again, and the tree swaps them in (`FolderView.replaced`).
  A client never adds up, so the rule for sums stays in the core.
- **A folder that breaks the layout is shown, but not looked into.** The user
  sees that something is off and can open it.
- **Albums and archive folders are a separate question.** A slow or missing
  drive must not hold up the darkroom. An area that cannot be read is answered
  as "unknown", never as "not there".
- **Cull and edit are left out when no command is set.** Whether an area can be
  reached is not checked when buttons are drawn, as that can take long.
- **An album counts as shared** with devices whose batch is still in the
  darkroom. Archived ones are not seen.
