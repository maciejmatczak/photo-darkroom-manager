# TODO

The one list of open work. A bigger item gets its own document when it is
taken up; link it here. Remove an item when it is done: Git keeps the history.

## Next

- [ ] **The event on top**: the darkroom becomes `YEAR/BATCH/DEVICE`, with a
      device filter and new batch for several devices. Comes first: every
      other change would build on the old layout. The decision and the steps
      are in [event-first.md](docs/event-first.md).
- [ ] **Run on Windows and Linux alike.** The app is used on Windows and will
      be developed on Linux, so GitHub has to test what the development
      computer cannot. Today its checks run on Ubuntu only, and tests that
      need Windows are skipped there. Comes after GUI step B7, together with
      the [move to the Linux computer](docs/handoff/README.md). In this order:
  - [ ] Run the tests and the click-throughs on Windows too (with Edge).
  - [ ] Install the built package on both, start `darkroom status` and the
        window. A missing dependency once crashed the installed app, and no
        check saw it.
  - [ ] Test the real window on GitHub's Windows: open, close, close during a
        run. First find out whether WebView2 runs there.
  - [ ] Make the window work on Linux: choose GTK or Qt for pywebview, and
        write down what has to be installed.
  - [ ] Look for what differs: names that differ only in letter case, files
        open in another program, opening folders, starting a program from
        a command. Particular drives and photo programs are out of scope.
- [ ] **rclone transfer**: first check whether rclone keeps the promises in
      `core/ports/file_transfer.py`, then write the adapter. It must pass
      `tests/core/ports/test_file_transfer.py`. Until then
      `transfer: rclone` is refused (`Settings.unavailable`).
- [ ] **Albums in the showroom**: a batch keeps its album in a `batch.yaml`,
      chosen at the first publish. The questions are in
      [showroom-albums.md](docs/research/showroom-albums.md).
- [ ] **Archived events in New batch**: when photos arrive after their event
      was archived, offer its name instead of having it typed from memory.
      Comes after the event on top. The archive can be slow or away, so this
      is a good first use for a cache or small database of known batches,
      filled by scanning the areas. To decide then: whether it is worth having,
      and when it is scanned again. It must be safe to delete and rebuild: the
      folders stay the truth.

## Small improvements

- [ ] A showroom or archive folder that is renamed away during a run is made
      again at its old path, and the rest of the files go there: the transfer
      creates whatever folders are missing. Nothing is lost, but it is not
      where the user now looks.
- [ ] When a file stands where a folder must be made during a run, the reason
      given is the system's "cannot create a file that already exists".
- [ ] A folder with only empty folders left in it cannot be archived away:
      there is nothing to move, so nothing removes them. This can follow an
      archive run that could not remove a folder.
- [ ] Batch titles: allow letters such as `ą`, `é` and `ü`. Today only ASCII
      is accepted (`core/domain/batch.py`): a folder named like that is shown
      as a batch and can be tidied, but not published or archived.
- [ ] Archiving a whole batch leaves its empty `DEVICE/YEAR/` folders in the
      darkroom. Remove them, or hide empty ones in the overview?
- [ ] Let the user hide a folder from the app, for example with a
      `.darkroom-ignore` file in it.
- [ ] Open the archive folder of a folder inside a batch. The old GUI offered
      it (and one in the showroom); the window does for a batch only.
- [ ] Tidy: a video in a subfolder of `PHOTOS`, or a photo in one of `VIDEOS`,
      is left alone. How can it move without losing its folders?
- [ ] Tidy: do files in a subfolder of a batch belong in that subfolder's
      `PHOTOS` and `VIDEOS`, or in the batch's own?
- [ ] An album counts as shared only with devices whose batch is still in the
      darkroom. Should a device whose batch is already archived be named too?
- [ ] A `._NAME.jpg` file, which macOS leaves on shared drives, counts as a
      photo of its own by its extension. Should such files be other files?

- [ ] Settings: an area written as another name for a folder, such as
      `\\localhost\C$\...` for the darkroom, is not seen as overlapping it.
- [ ] Settings: when the showroom is a parent of the darkroom, the reason is
      shown at the darkroom and archive, not at the showroom being typed.
- [ ] CLI: a darkroom set in the window as a link is not recognised from the
      folder it points to: `tidy .` there says it is outside the darkroom.
      `darkroom config set` stores the folder itself; the window, the link.
- [ ] The page's focus colour is the colour of errors, so a focused field
      looks wrong. The dialogs of new batch and rename use a neutral one; the
      design should decide for the whole page.

## To decide

- [ ] Is `dr` a good short name for the `darkroom` command?
