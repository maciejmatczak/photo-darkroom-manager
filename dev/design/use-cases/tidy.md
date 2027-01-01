# Tidy

Putting photos and videos where they belong. Module:
`application/tidying.py`; the recipe is `domain/tidy_recipe.py`.

It works on a device's folder or any folder in it, `PUBLISH` excepted, or on a
batch or a whole year for every device in it. Folders below are always included.
The rules are in
[knowledge](../knowledge.md#tidiness).

## Steps

1. Find every photo and video that is not where it belongs, with its sidecars.
2. Find clashes: a file already has the target's name, or two files want it.
3. Show how many photos and videos will move, how many files those are, each
   clash, and each folder that could not be read.
4. Move them, [as every run does](../changing-files.md).
5. Report what moved, failed, was skipped and was not reached.

## Choices, and why

- **Photos and videos are counted as things, not files.** That is how the user
  sees them. Failures are named by file, as that is what has to be fixed.
- **A clash is a whole photo or video.** If one of its files cannot move, all
  of them stay. Half a photo in each place would be worse than an untidy one.
- **Never replace.** Inside the darkroom, two files with one name are two
  originals.
- **Sidecars move first**, and the image files wait for them. If a run stops in
  between, the next tidy finds the image and brings it along. A sidecar left
  behind alone would belong to nothing and stay for ever.
- **Files leave the wrong bucket first.** Otherwise a photo waiting there could
  take the sidecar that arrives for another one of the same name.
- **Photos directly in a batch are left alone, and named.** They have no device,
  so no bucket is theirs. A project folder is not looked into.
- **Other files are not mentioned.** They belong to no photo, so there is
  nothing to say about them.

What is still open is in [todo.md](../../todo.md).
