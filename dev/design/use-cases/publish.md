# Publish

Sending finished files to the showroom. Module:
`application/publishing.py`; the recipe is `domain/publish_recipe.py`.

It works on a batch. Where its album is and what is published are
[knowledge](../knowledge.md#what-is-published).

## Steps

1. List the files directly in `PUBLISH`.
2. Compare each with the album: new, already there, or a clash.
3. Show the album's path, the numbers, each clash with the size and date of both
   files, and what is left alone.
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
- **A folder in `PUBLISH` is left alone and named.** Ignoring it silently could
  lose photos from sight; refusing everything for it is too harsh.
- **A showroom that cannot be reached is a refusal**, and so is one that is
  really the darkroom through a link.
