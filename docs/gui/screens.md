# The screens

Agreed in December 2026. [mockup.html](mockup.html) shows them with made-up
data: download it and open it in a browser. It is a drawing, not source code.
Where the two differ, this page wins.

## The idea

**The tree is home.** It shows the whole darkroom, with every action on its
row, so you see the situation at a glance and act without selecting first.
Clicking a batch's name opens that batch alone, for working on one shoot.

Two other ideas were drawn and rejected: a list of batches beside the selected
one. The list stayed on screen where it made no sense (settings, a run), and
every action needed a selection first.

## Rules for every screen

- **One thing at a time.** Settings, preview, run and result each fill the
  window. Only the tree shows the tree. New batch and rename are small
  dialogs.
- **Three sections, always in this order:** darkroom, showroom, archive. Each
  has its own colour and icon, on every screen.
- **A button's look says its state.** Filled: something waits, with the number
  that waits. Outlined: available. Faded: nothing to do, with the reason in
  its tooltip. Tidy counts photos and videos, publish counts files; the
  tooltip says which.
- **No invented workflow.** The app shows counts from the disk. It never says
  what stage a batch is in, and never sorts by it.
- **Icons with words.** A narrow window may drop the words, never the tooltip.
- Light or dark follows Windows.

## The tree

One row per folder: year, batch, device or project folder, and the folders in a
device's folder.
A batch holds the name; the work is done in its devices' folders.

| Part of the row | Shows |
| --- | --- |
| Name | An icon for the kind of folder, and an arrow to open it |
| Counts | Photos, videos and other files, in it and below it, `PUBLISH` left out; the photos' tooltip says how many sidecars come along. For a batch, a bar with its size next to the biggest batch |
| Darkroom | Batch: open, rename, add device, tidy. Device and below: open, tidy, cull, edit |
| Showroom | Batch: publish, open the album. Device: publish |
| Archive | Batch, project folder, device and below: archive. A batch and a device also open their archive folder |

- Which buttons a row has comes from `core.overview.actions`. Cull and edit
  are left out when their command is not set.
- A batch's tidy, publish and archive work on all its devices, as one run. Cull
  and edit are a device's only: a program opens one folder of photos.
- **Order:** by name, A to Z. Clicking the heading reverses it.
- **Top:** totals for the darkroom, then open all, close all, refresh,
  settings and new batch.
- **One device alone:** a button for each device and one for all, above the
  tree. It starts at the main device, or at all when none is named. See
  [below](#one-device-alone).
- **Filters:** untidy, to publish, not recognised. Each has the number of
  device folders, or of folders not recognised, that it finds. A search by name
  finds batches and the folders in them. A filter hides rows; it never moves
  them.
- Years and batches start open, devices closed. A folder stays open or closed
  when a part of the tree is read again. This is not kept between starts.
- **A project folder**, one in a batch that is none of the user's devices, has
  an icon of its own, the counts of all it holds, and only open and archive. It
  cannot be opened up in the tree.
- **A folder that is not recognised** stays in its place, marked, with what is
  wrong and only the open button: one that is not a year, not a batch, or a
  `PHOTOS`, `VIDEOS` or `PUBLISH` directly in a batch. It has no counts: the
  core does not look inside it.
- **Photos and videos directly in a batch** are in no device's folder. The
  batch's row says how many; nothing moves them but the user.

### One device alone

With a device chosen, nothing of another device is in the tree, so that no click
can reach it.

- **A batch and the device's folder are one row**, with the batch's name and the
  device's icon. Its counts and its open, tidy, cull, edit, publish and archive
  are the device's. Rename, add device and opening the album are the batch's;
  the rename dialog names every device it covers.
- Batches without the device are hidden, and a line under the tree says how
  many. So are project folders, and the note about photos directly in a batch.
- A folder that is not recognised still shows: it may be anyone's, and has to
  be put right.
- The totals, the other filters and the search count only what is shown.
- **A batch's page** does the same. It names what is hidden, and "Show all
  devices" shows it on this page until you leave it.
- **Archive** says in its preview, and in the line at the end, which folders of
  the batch stay in the darkroom.

## One batch

The same information and buttons as its row, larger: counts, the three
sections with a line of text each, and its folders as tree rows, to work on one
device alone. The archive section says so when a `PUBLISH` still holds files.
Back (the button, Escape or the mouse's back button) returns to the tree as it
was left.

## Opening the album and the archive folder

A batch has a button for each; a device has one for its own archive folder. A
button is faded, with the reason in its tooltip,
when the folder is not there or its area cannot be reached. The app asks about
this beside reading the darkroom, so a slow drive never holds up the tree.

## A changing action

Tidy, publish and archive share one flow:

1. **Preview.** From where to where, how many files, and the files left alone
   with the reason. Clashes are listed. The main button names the number:
   "Publish 8 files". Tidy also says how many photos and videos those files
   are, like "12 photos (31 files)", and its clashes are whole photos or
   videos: all their files, and which target is taken by what.
2. **Run.** The count, the file being moved, one tile per file (a bar when
   there are too many), and "Stop after this file".
3. **End.** If every file moved, back to where you started, with a line at the
   bottom: "12 files tidied", and a button for the report. If a file was
   skipped, failed or not reached, the result screen opens instead.

**Clashes.** Leaving our file where it is comes preselected; Cancel is the
core's "stop". One choice covers all clashes of a run.

- Publish also offers "replace", never preselected. Each clash shows both
  files side by side with date and size, says which is newer and which is
  bigger, and opens either one, because it can be an older export or another
  device's photo. Choosing replace says that the showroom's files are gone for
  good; the main button then names both numbers, like "Publish 8 files,
  replace 2", and looks different. With only clashes there is no main button
  until replace is chosen.
- Archive also lists what blocks it: a file where a folder must go, with how
  many files it holds back. It never offers to replace.

**Opening a file of a clash** shows a photo or video in the system's viewer.
Any other file is only shown in its folder, because opening it could run it.

**What you agree to** includes the date and size of both files of a publish
clash: if either changes, the run is refused with the new preview. A file
rewritten with the same size and its old date put back is not noticed.

**Publish's preview** names the album with its full path, the files already
there, and the other devices that the batch has in the darkroom, as they share
the album. **Archive's preview** says above the main button when `PUBLISH` still
holds files: they go to the archive, not to the showroom.

**For a whole batch** both previews name the devices, archive's also the project
folders, and files are shown with
the device they are in. Left alone are two devices' files with one name in
`PUBLISH`, which are published from one device at a time, and for archive
whatever is in the batch but in no folder that it archives.

**After archiving a device** from its batch's page, you are on that page again,
with the line at the bottom. When nothing at all is left in the batch it is
removed, and then the year; you are in the tree instead. So you are when the
page showed that device alone: it must not turn into the other devices' page
under your hand. A result leads to the folders it touched: the device's, and the
album or the archive folder.

**During a run** you can leave its screen. A bar at the bottom shows the
progress on every other screen. Open, cull and edit still work; anything that
changes files waits. When the run ends while you are elsewhere, the bar says so
and nothing jumps.

**A run by someone else**, like the CLI, is told in the same bar before
anything is clicked: "The CLI or another window is tidying since 14:02".
Changing buttons wait until it ends. The app looks again when its window gets
the focus, on refresh and on "Check again", never in a loop.

**Closing the window during a run** asks first: "Archive is at 157 of 600. Stop
after this file and close?", with "Keep running" and "Stop and close". The
window says "Stopping after this file…" until that file is done, then closes.
If a file failed, it stays open and shows the result instead. If the page does
not answer, closing the window a second time, a second or more later, means
"Stop and close".

**A "no" from the core** (`Refusal`) shows its message where you clicked, and
changes nothing. `PlanChanged` shows the new preview. A program that fails is
told the same way, with the program named. The message floats at the button, so
no row moves, and stays until dismissed or the next action on that folder.

## New batch and rename

Two small dialogs over the tree or a batch's page. Each is one step, so there
is no preview, progress or result screen: the dialog shows what will happen,
and its button is the confirmation.

- **New batch** opens from the top bar. "New" has a date, today's at first
  (`YYYY-MM-DD`, or `YYYY-MM` for a month), and a title, which is optional.
  "Existing" has the batches, newest first, each with its devices, and a field
  to find one.
- **Devices** are boxes to tick, any number: the user's devices, or those found
  in the darkroom when none are named, and "Another" with a text field. For a
  new batch the device that the tree shows starts ticked, else the main one, or
  the only one there is. What the
  batch has already is ticked and stays so. Under the fields is each folder that
  will be made, and a note when it makes a new device, so that a typing mistake
  is seen. When the settings name the devices, the new one is added to them, and
  the note says that.
- **Add device**, on a batch's row and page, opens the same dialog with that
  batch chosen.
- **Typing the name of a batch that exists** is not refused: the dialog turns
  into "Add devices", and a note says what is added to it. When it has all the
  devices, the button does nothing and says so.
- **Rename** opens from a batch's row and from its page, filled in with the name
  as the core reads it. It names the devices it covers. Emptying the title
  removes it. When the batch has an album or an archive folder, a note says that
  they keep the old name. It shows the old and the new path, and while the name
  is the one the batch has, the button does nothing and says so.
- **As you type**, after a short pause, the core is asked what the fields would
  do. A name that cannot be used shows the core's reason at its field (a taken
  name at the path), except for a field not yet touched and still empty.
- **Pressing the button** acts on the fields as they are. If the answer brings
  a note that was not shown yet, nothing happens until it is pressed
  again. A change on the disk, a run under way or a folder another program
  holds is said in the dialog, and what was typed stays.
- **Afterwards**, a new batch's page opens; going back finds its row. A rename
  or an added device from the tree shows the batch's row, its folders open; from
  the batch's page you stay on it. The line at the bottom says what was done. A
  filter, search or chosen device that hides the batch is cleared, and the line
  says so.
- Escape, Cancel and the mouse's back button close the dialog, not the screen
  under it.

## Settings

Darkroom, showroom and archive under "Folders", "Your devices" under "Devices",
then "Cull with" and "Edit with" under "Programs". Each field has a hint, and
its reason right under it. A wrong value keeps its text; the other values stay.
It opens from the bar's Settings, and is the first screen when the app is not
set up or a required setting has a problem: then there is no Back.

- **As you type**, after a short pause, the core is asked what is wrong. At the
  first setup, a field not yet touched and still empty shows nothing until Save
  is pressed.
- **Problems block Save** (missing, overlapping, the darkroom is not a folder):
  pressing it shows them all and focuses the first. **Warnings do not**: a
  showroom or archive that is not there now, or a broken command.
- **Your devices** is one line of names with commas between them, the main
  device first; its hint says what becomes of other folders in a batch. It may
  be empty. A wrong name, or one there twice, is a problem.
- **Folders are full paths** (`~` allowed). Quotes around a pasted path and
  outer spaces are dropped.
- **Looking for the showroom and archive** can take long on a network, so it is
  asked apart and holds up nothing.
- **Choose…** opens the system's folder dialog. Without a window (a browser) the
  button is not there.
- **Transfer** has no field. A file that says `rclone` gets a button to use the
  built-in one.
- **A file that cannot be read** gives empty fields and says so. Saving keeps
  the old file beside it, as `config.broken.yaml`.
- **Saving waits for a run**, this app's or another program's.
- **Afterwards** you are where you were. With another darkroom, everything about
  the old one is forgotten. The line at the bottom says "Settings saved", with
  any warning that remains.
- **Leaving with unsaved text** (Back, Escape, the mouse's back button) asks
  first. Closing the window does not.

## What waits to be published

All the files directly in a device's `PUBLISH`, and for a batch those of all its
devices. The tree already has them.
