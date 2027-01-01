# TODO

The one list of open work. A bigger item gets its own document when it is
taken up; link it here. Remove an item when it is done: Git keeps the history.

## Now

- [ ] **Build the new GUI**, a frontend over the core. The steps and their
      order are in the [GUI roadmap](docs/gui/roadmap.md).
- [ ] **Before `gui` is merged into `dev`:** the install command in
      [README.md](README.md) builds from source, which now needs the built
      page and so fails. GitHub has to build the package
      ([stack.md](docs/gui/stack.md#installing)).

## Next, once the app is usable

- [ ] **rclone transfer**: first check whether rclone keeps the promises in
      `core/ports/file_transfer.py`, then write the adapter. It must pass
      `tests/core/ports/test_file_transfer.py`. Until then
      `transfer: rclone` is refused (`Settings.unavailable`).
- [ ] **Albums in the showroom**: a batch keeps its album in a `batch.yaml`,
      chosen at the first publish. The questions are in
      [showroom-albums.md](docs/research/showroom-albums.md).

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
      `dr-mng-ignore` file in it.
- [ ] Tidy: a video in a subfolder of `PHOTOS`, or a photo in one of `VIDEOS`,
      is left alone. How can it move without losing its folders?
- [ ] Tidy: do files in a subfolder of a batch belong in that subfolder's
      `PHOTOS` and `VIDEOS`, or in the batch's own?
- [ ] An album counts as shared only with devices whose batch is still in the
      darkroom. Should a device whose batch is already archived be named too?
- [ ] A `._NAME.jpg` file, which macOS leaves on shared drives, counts as a
      photo of its own by its extension. Should such files be other files?
- [ ] CI: install the built package on Windows and run `darkroom status`. A
      missing dependency crashed the installed app, and no check saw it.

## To decide

- [ ] Is `dr` a good short name for the `darkroom` command?
