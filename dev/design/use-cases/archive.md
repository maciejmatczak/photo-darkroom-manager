# Archive

Putting files away for good. Module: `application/archiving.py`.

It works on a batch, on a device's or project folder in it, or on any folder in
those. A batch means all its device and project folders.

## Steps

1. List every file in the folder and below it, whatever it is.
2. Work out its place: `YEAR/BATCH`, then the same folders as in the darkroom.
   Folders already there are merged into.
3. Find clashes, and blockers: a file in the archive where a folder must go.
4. Show the archive's path, the devices and project folders, the number of
   files, clashes, blockers, what is left alone, how many files come from
   `PUBLISH`, and, for one device's or project folder, which others stay.
5. Move them, [as every run does](../changing-files.md).
6. Remove the folders that are now empty: those archived, then the batch and its
   year when nothing at all is left in them.
7. Report what was archived, failed, skipped and not reached, and which empty
   folders could not be removed.

## Choices, and why

- **One device can go alone**, as each is finished in its own time. Another
  folder of the batch is never touched, not even an empty one.
- **What is in no device's or project folder stays**, with the reason: it
  [has no device](../knowledge.md#batch), and so no place in the archive.
- **What stays comes with the plan and the report**, as the darkroom shown has
  already changed when the result is read. It is not part of what is agreed to:
  another folder appearing does not make the plan wrong.
- **Every file goes.** The archive asks nothing about what files or folders are.
- **Never replace.** The archive holds originals. The same name with other
  content is two originals, and neither may be lost.
- **Clashes alone need no yes**, as such a run changes nothing.
- **A blocker is shown once**, with how many files it holds back: the user has
  one file to fix.
- **Files still in `PUBLISH` are a warning, not a refusal.** They go to the
  archive and not to the showroom, which is easy to do by mistake.
- **A merge is not mentioned.** Whatever can go wrong in one is a clash or a
  blocker.
- **Removing empty folders may fail** without anything being wrong: another
  program can hold one open. It is reported and that is all.
- **An archive that cannot be reached is a refusal**, and so is one that is
  really the darkroom through a link.
