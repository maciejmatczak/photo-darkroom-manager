# To do

The one list of open work. A bigger item gets its own document in
[plans/](plans/) when it is taken up; link it here. Remove an item, and its
plan, when it is done: Git keeps the history.

## Next

- [ ] **Run on Windows and Linux alike.** The app is used on Windows and will
      be developed on Linux, so GitHub has to test what the development
      computer cannot. It runs all tests on both, with the real window on
      Windows ([CI](README.md#ci)). In this order:
  - [ ] Install the built package on both, start `darkroom status` and the
        window. A missing dependency once crashed the installed app, and no
        check saw it.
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
      [showroom-albums.md](plans/showroom-albums.md).
- [ ] **The drop-off folder**: sorting new files into batches, which is done by
      hand today. The core knows nothing about it, so it needs its own design.
- [ ] **One long-lived core**: one `Core` object that every frontend talks to,
      with the settings, the known darkroom and the jobs inside; later it runs
      as a daemon that the window and the command line share. What is in the
      wrong place, and what to decide, is in
      [long-lived-core.md](plans/long-lived-core.md). In this order:
  - [ ] The small ones: the outcome of a run, the main device, a blank title and
        the files to publish are decided in the core.
  - [ ] Move settings storage below the use cases. This fixes a fault: a new
        batch can be made without its device being stored in the settings.
  - [ ] Jobs in the core, given changes as values; the server and the command
        line both use them. A rename's preview names its darkroom.
  - [ ] One `Core` with the settings and the tree; the server becomes only its
        HTTP surface.
  - [ ] The view of one device from the core, and a crawl in the background:
        only a real change updates the window, and a folder that cannot be read
        is unknown, not empty.
  - [ ] Move the closing question and the folder dialog into the window.
  - [ ] Run the core as a daemon: started by the window, ended by
        `darkroom quit` or some minutes after the last use.
  - [ ] Let the command line use the daemon.
- [ ] **A database of what is in the three areas**, after the long-lived core:
      the window shows it at once, and indexing at each start checks it against
      the folders. It also holds album names, to offer them again. It needs its
      own design.
- [ ] **Archived events in New batch**: when photos arrive after their event
      was archived, offer its name instead of having it typed from memory.
      Typing it again works until then. The archive can be slow or away, so
      this waits for the database above, which knows the archive's batches.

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
- [ ] Let the user hide a folder from the app, for example with a
      `.darkroom-ignore` file in it.
- [ ] Open the archive folder of a folder inside a batch. The old GUI offered
      it (and one in the showroom); the window does for a batch and a device.
- [ ] A project folder's row does not say why it has so few buttons; only its
      icon hints at it. A device missing from `devices` looks like one, so a
      tooltip should say it: "Not one of your devices, so it is kept as a
      project folder".
- [ ] Tidy: a photo in a subfolder of `PHOTOS`, such as `PHOTOS/Day1/`, counts
      as untidy and moves to `PHOTOS/Day1/PHOTOS/`. The first design meant it to
      count as tidy. Which is wanted, and where should a video in there go?
- [ ] Tidy: do files in a subfolder of a device's folder belong in that
      subfolder's `PHOTOS` and `VIDEOS`, or in the device's own?
- [ ] A `._NAME.jpg` file, which macOS leaves on shared drives, counts as a
      photo of its own by its extension. Should such files be other files?
- [ ] Settings: an area written as another name for a folder, such as
      `\\localhost\C$\...` for the darkroom, is not seen as overlapping it.
- [ ] Settings: when the showroom is a parent of the darkroom, the reason is
      shown at the darkroom and archive, not at the showroom being typed.
- [ ] CLI: a darkroom set in the window as a link is not recognised from the
      folder it points to: `tidy .` there says it is outside the darkroom.
      `darkroom config set` stores the folder itself; the window, the link.
- [ ] When WebView2 is installed but fails to start, the window stays empty and
      says nothing; only the log has the reason. It should tell the user, as
      other failed starts do (`gui/window.py`).
- [ ] The page's focus colour is the colour of errors, so a focused field
      looks wrong. The dialogs of new batch and rename use a neutral one; the
      design should decide for the whole page.

## To decide

- [ ] Is `dr` a good short name for the `darkroom` command?
- [ ] Should a rename also rename the batch's album and archive folder? What
      makes it hard is in
      [change-scenarios.md](design/change-scenarios.md#3-a-rename-follows).
