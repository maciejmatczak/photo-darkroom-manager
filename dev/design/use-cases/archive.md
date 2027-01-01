# Archive

Putting a batch, or a folder in one, away for good. Module:
`application/archiving.py`.

## Steps

1. List every file in the folder and below it, whatever it is.
2. Work out its place: `YEAR/BATCH/DEVICE`, then the same folders as in the
   darkroom. Folders already there are merged into.
3. Find clashes, and blockers: a file in the archive where a folder must go.
4. Show the archive's path, the number of files, clashes, blockers, and how many
   files come from `PUBLISH`.
5. Move them, [as every run does](../changing-files.md).
6. Remove the folders that are now empty.
7. Report what was archived, failed, skipped and not reached, and which empty
   folders could not be removed.

## Choices, and why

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
