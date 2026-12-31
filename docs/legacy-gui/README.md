# The old GUI (reference only)

The NiceGUI app as it was before the core was redesigned, kept until the new
GUI is built. It is not source code: it is left out of the package, Ruff, ty
and pytest, and it imports modules that no longer exist. To run it, install
the tag `last-old-gui`; see "The old graphical app" in the
[README](../../README.md).

The new GUI is a frontend over `core`; [architecture.md](../architecture.md)
describes what the core offers it.

## What it offered

One page with the darkroom as a tree, a toolbar with refresh and New Batch,
and a settings page.

| Row | Buttons |
| --- | --- |
| Device | Open, New Batch |
| Year | Open |
| Batch | Open, Rename, Tidy, Cull, Edit, Publish, Archive |
| Folder in a batch | Open, Tidy, Cull, Edit, Archive |
| `PUBLISH` | Open |

- Every row showed counts of photos, videos and other files. The Tidy button
  turned red when there was something to tidy.
- Cull and Edit were shown only when their command was set.
- A batch, and each folder in it, also had buttons that opened its folder in
  the showroom and in the archive, enabled when that folder existed.
- New Batch offered the existing devices or a new name; from a device row,
  that device was already chosen. Rename started from the current date and
  title.
- An action showed its plan, waited for a confirmation, ran, then read only
  the changed part of the tree again.

## What it did badly

- One bad path in the settings hid the whole configuration, without a reason;
  every value had to be typed again.
- No progress, and no way to stop a run.
- The preview was one ready-made text, so counts and files could not be shown
  in their own way.
- Folders inside a part that was read again lost their open or closed state.
- Rules about which folder allows what lived in the GUI.

The core now covers the first three and the last. It has no call for one thing
in the list above: opening a batch's folder in the showroom or the archive.
