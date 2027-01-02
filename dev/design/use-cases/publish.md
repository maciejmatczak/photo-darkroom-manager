# Publish

Sending finished files to the showroom. Module:
`application/publishing.py`; the recipe is `domain/publish_recipe.py`.

It works on one device's folder, or on a batch for all its devices. What is
published is [knowledge](../knowledge.md#what-is-published).

## Steps

1. List the files directly in each device's `PUBLISH`.
2. Compare each with the album: new, already there, or a clash.
3. Show the album's path, the numbers, each clash with the size and date of both
   files, what is left alone, and, for one device's folder, which others share
   the album. Those are not part of what is agreed to.
4. Move them, [as every run does](../changing-files.md), with clashes skipped or
   replaced as chosen.
5. Report what was published, replaced, failed, skipped and not reached.

## Choices, and why

- **Clashes are normal here.** Publishing a photo again after another edit makes
  one. So the user may replace, and only here.
- **Replace is never the default.** An album is shared, so the other file may be
  another device's photo and not an older export. Only the user can tell, which
  is why both files are shown with size and date, and can be opened.
- **Both sizes and dates are part of what is agreed to.** If either file
  changes, the run is refused with a new preview.
- **The album's path is shown**, as it is outside what the tree shows.
- **Two devices' files with one name are both left alone** when the whole batch
  is published. Publishing the devices one by one turns this into a clash, which
  the user can settle.
- **A folder in `PUBLISH` is left alone and named.** Ignoring it silently could
  lose photos from sight; refusing everything for it is too harsh.
- **A showroom that cannot be reached is a refusal**, and so is one that is
  really the darkroom through a link.
