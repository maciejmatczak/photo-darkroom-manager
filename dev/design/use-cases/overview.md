# Overview

Seeing what the darkroom holds and what waits. It changes nothing. Modules:
`application/overview.py` reads, `application/known_darkroom.py` keeps what was
read, and `application/whereabouts.py` looks in the other areas.

## Steps

1. Read the folders of the darkroom, or of one part of it.
2. Decide [what each folder is](../knowledge.md#darkroom-layout).
3. Count its photos, videos, sidecars and other files, and how many of them are
   untidy.
4. Add the numbers up the tree.
5. Show it, with [what each folder allows](../knowledge.md#the-folder-tree).

On the side: does each batch have an album, and does the archive have anything
of it, and of each of its devices?

## Choices, and why

- **The core keeps the last tree**, as reading 600 batches with 16,000 files
  takes about a second, one batch a few milliseconds. After a job only the
  folders its report calls `changed` are read again, before the job shows as
  ended. Refresh reads everything. All is forgotten when other settings hold,
  when devices joined, or when what changed is unknown.
- **The kept tree is only for showing.** Before a change the core plans again
  from the disk, so an old tree can show a wrong number but never cause a wrong
  move.
- **Nothing older replaces something newer.** A folder that changes while
  everything is read is read again before that reading is taken, and a reading
  begun before the tree was forgotten is dropped.
- **The tree works out its own sums.** After a change, a report names the
  folders to read again, and the tree swaps them in (`FolderView.replaced`).
  A client never adds up, so the rule for sums stays in the core.
- **A folder that breaks the layout is shown, but not looked into.** The user
  sees that something is off and can open it.
- **A project folder is one entry**, with the counts of all it holds. The
  folders in it are another program's business.
- **Albums and archive folders are a separate question.** A slow or missing
  drive must not hold up the darkroom. An area that cannot be read is answered
  as "unknown", never as "not there".
- **Cull and edit are left out when no command is set.** Whether an area can be
  reached is not checked when buttons are drawn, as that can take long.
