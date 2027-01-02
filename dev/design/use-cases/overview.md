# Overview

Seeing what the darkroom holds and what waits. It changes nothing. Modules:
`application/overview.py` reads, `application/known_darkroom.py` keeps what was
read, `domain/device_view.py` says what one device sees of it, and
`application/showroom_and_archive.py` looks in the other areas.

## Steps

1. Read the folders of the darkroom, or of one part of it.
2. Decide [what each folder is](../knowledge.md#darkroom-layout).
3. Count its photos, videos, sidecars and other files, and how many of them are
   untidy.
4. Add the numbers up the tree.
5. Show it, with [what each folder allows](../knowledge.md#the-folder-tree),
   all of it or [one device's view](../knowledge.md#one-devices-view).

Later, and on the side: does each batch have an album, and does the archive
have anything of it, and of each of its devices? The answers are part of the
tree.

## Choices, and why

- **The core keeps the last tree**, as reading 600 batches with 16,000 files
  takes about a second, one batch a few milliseconds.
- **Whoever asks gets what is known, at once.** Reading again is a request of
  its own, done on a thread, for everything or for one folder and all below it.
  Its end shows in the version, also when nothing differs.
- **A job brings the tree up to date before it shows as ended.** The folders
  its report calls `changed` are read again; everything, when devices joined or
  what changed is unknown. Other settings forget all that was known.
- **Jobs and readings never wait for each other**, so a slow reading of
  everything holds up no change.
- **The kept tree is only for showing.** Before a change the core plans again
  from the disk, so an old tree can show a wrong number but never cause a wrong
  move.
- **Nothing older replaces something newer.** A folder that changes while it is
  read is read again before that reading is taken, and a reading begun before
  the tree was forgotten is dropped.
- **The tree works out its own sums.** After a change, a report names the
  folders to read again, and the tree swaps them in (`FolderView.replaced`).
  A view cut to a few levels (`FolderView.cut`) keeps the sums of all below.
  A client never adds up, so the rule for sums stays in the core.
- **A device's view is made from the kept tree**, so changing the device reads
  no disk, and it is made in the core, so every frontend hides the same.
- **Unknown is not empty.** A folder that
  [cannot be read](../knowledge.md#what-cannot-be-read) says why. An empty one
  would invite the user to think its photos are gone or done with. One bad
  folder leaves the other numbers readable, and a drive that sleeps changed
  nothing, so what was known stays.
- **A folder that breaks the layout is shown, but not looked into.** The user
  sees that something is off and can open it.
- **A project folder is one entry**, with the counts of all it holds. The
  folders in it are another program's business.
- **Albums and archive folders come after the tree.** Each area is asked on a
  thread of its own, so a slow or missing drive holds up neither the tree, the
  other area nor a job. Only the paths expected for what is in the darkroom are
  looked at. Until a new answer is there the old one stays. An area that cannot
  be read is answered as "unknown", never as "not there".
- **Cull and edit are left out when no command is set.** Whether an area can be
  reached is not checked when buttons are drawn, as that can take long.
