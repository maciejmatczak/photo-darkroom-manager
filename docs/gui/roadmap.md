# GUI roadmap

The order of work for [version one](README.md#version-one). Design comes
first, then small steps that each leave a window you can use. Tick a step when
it is done.

## Part 1: design

One decision at a time. Each answer becomes a document in this folder.

- [x] **D1. Screens.** What you see first, how you reach a batch, and where
      its actions, preview, progress and result appear:
      [screens.md](screens.md).
- [x] **D2. Stack.** A web page in a desktop window, over a small local API:
      [stack.md](stack.md).
- [ ] **D3. Structure of `server/` and `gui/`.** Their modules, how
      the folders in a report's `changed` are read again without closing open
      folders, what closing the window does to a run, and what is tested
      without a window. Begun in [structure.md](structure.md).

## Part 2: build

The order is by risk: the first steps prove the library and the hardest flow,
the later ones repeat it. Part 1 may change the details.

- [ ] **B1. A window that shows the darkroom.** Read only: the tree, counts,
      filters, refresh. First add to the core: how many files are untidy.
      Settings that are not ready show their reasons. Extend the import
      contract that keeps UI libraries out of `core` to the chosen ones
      ([stack.md](stack.md)), and add one for `gui` > `server` > `core`.
- [ ] **B2. Open, cull, edit.** The first actions, without a preview. Shows
      how a refusal and a failed program look. First add to the core: whether
      a batch has a folder in the showroom and in the archive, and opening it.
      Also the page of one batch.
- [ ] **B3. Tidy, from start to end.** Preview, confirmation, clashes (stop or
      skip), progress, stop, result, and reading the changed folders again.
      This is the action flow that the next steps reuse. First add to the
      core: asking whether a run is going on.
- [ ] **B4. Publish and archive.** The same flow, plus "replace" for publish
      clashes and what blocks an archive. A publish clash can be an older
      export or another device's photo, so show both files side by side with
      date and size, let the user open them, and never preselect "replace".
      First add to the core: those dates and sizes, and opening either photo.
- [ ] **B5. New batch and rename.** Forms with the reason next to a bad date
      or title. After this step the goal is reached for an app that is
      already set up.
- [ ] **B6. Settings.** First-time setup and later changes. One bad value
      never hides the others.
- [ ] **B7. Replace the old GUI.** Start command, install steps in the README,
      a check of the installed package on Windows, then delete
      `docs/legacy-gui/`.
