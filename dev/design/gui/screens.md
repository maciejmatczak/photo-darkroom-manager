# Screens

How the window behaves. What it looks like is in the app itself; `#blocks`
after the page's address shows every building block.

**The tree is home.** It shows the whole darkroom with every action on its row,
so you act without selecting first. A batch's name opens that batch alone. A
list beside the selected batch was rejected: it stayed on screen where it made
no sense, and every action needed a selection.

## Rules for every screen

- **One thing at a time.** Settings, preview, run and result each fill the
  window. New batch and rename are small dialogs.
- **Darkroom, showroom, archive, always in this order**, each with its own
  colour and icon.
- **A button's look says its state.** Filled: something waits, with the number.
  Outlined: available. Faded: nothing to do, with the reason in its tooltip.
- **No invented workflow.** Counts come from the disk. The app never says what
  stage a batch is in, and never sorts by it.
- **Icons with words.** A narrow window may drop the words, never the tooltip.
- **The page asks the core** which actions a folder has, and never decides.
- **A "no" is shown where you clicked**, moves nothing on the screen, and stays
  until dismissed or the next action on that folder.
- Light or dark follows the system.

## The tree

One row per folder, with its counts, then the actions of the three areas.

- Rows are ordered by name. Clicking the heading reverses that.
- Filters keep batches that are untidy or have something to publish, or folders
  that are not batches. Search is by name. Both hide rows and never move them.
- Devices and years start open, batches closed. What you open stays open when a
  part of the tree is read again, but not between starts.
- A folder that is not a batch stays in its place, marked, with what is wrong
  and only the open button.
- Tidy counts photos and videos, publish counts the files directly in
  `PUBLISH`; the tooltip says which.

## One batch

The same information and buttons as its row, larger, with its folders as tree
rows. It also names the devices that share its album, and says when `PUBLISH`
still holds files. Back (the button, Escape or the mouse's back button) returns
to the tree as it was left.

The buttons for the album and the archive folder are faded, with the reason,
when the folder is not there or its area cannot be reached. This is asked beside
reading the darkroom, so a slow drive holds up nothing.

## Tidy, publish, archive

1. **Preview.** From where to where, how many files, clashes, and files left
   alone with the reason. The main button names the number: "Publish 8 files".
2. **Run.** The count, the file being moved, one tile per file (a bar when there
   are too many), and "Stop after this file".
3. **End.** When every file moved, back to where you started, with a line at the
   bottom and a button for the report. When a file was skipped, failed or not
   reached, the result opens instead.

**Clashes.** Leaving our file where it is comes preselected; Cancel means stop.
One choice covers all clashes.

- **Publish** also offers replace, never preselected. Both files are shown side
  by side with date and size, which is newer and which is bigger, and either can
  be opened. After choosing replace, the main button looks different and names
  both numbers: "Publish 8 files, replace 2". With only clashes there is no main
  button until replace is chosen.
- **Archive** also lists what blocks it. It warns above the main button when
  files in `PUBLISH` would go to the archive.

**During a run** you can leave its screen. A bar at the bottom shows the
progress everywhere else. Open, cull and edit still work; whatever changes files
waits. When the run ends while you are elsewhere, the bar says so and nothing
jumps.

**A run by another program**, such as the command line, is told in the same bar
before anything is clicked. The app looks again when its window gets the focus,
on refresh and on "Check again", never in a loop.

**Closing the window during a run** asks first. "Stop and close" waits for the
file being moved, then closes. If a file failed, the window stays open and shows
the result. If the page does not answer, closing a second time, a second or more
later, means "Stop and close".

**When the plan changed** since the preview, the new preview is shown.

**After archiving a whole batch** from its page you are back in the tree.

## New batch and rename

Each is one step, so the dialog shows what will happen and its button is the
confirmation.

- **New batch** offers the known devices, or "Another" with a text field. From a
  device's row that device is chosen; from the top bar none is, unless there is
  only one. The date starts as today. It shows the path that will be made, and
  says when it makes a new device.
- **Rename** is filled in with the batch's name. Emptying the title removes it.
  It shows the old and the new path.
- **As you type**, after a short pause, the core is asked. Its reason appears at
  the field, but not at one that is untouched and empty.
- **The button acts on the fields as they are.** If the answer brings a note
  about a new device that was not shown yet, it must be pressed again.
- **If something is in the way**, such as a run or a folder held open, the
  dialog says so and keeps what was typed.
- **Afterwards** a new batch's page opens, and a renamed row is shown with its
  folders still open. A filter or search that would hide it is cleared, and the
  line at the bottom says so.
- Escape, Cancel and the mouse's back button close the dialog only.

## Settings

The first screen when the app is not set up, or a required setting has a
problem; then there is no Back. What counts as wrong is in
[set up](../use-cases/set-up.md#what-counts-as-wrong).

- Each reason stands right under its field. A wrong value keeps its text, and
  the other values stay.
- **Problems block Save:** pressing it shows them all and goes to the first.
  Warnings do not.
- At the first setup, an untouched empty field says nothing until Save.
- **Choose…** opens the system's folder dialog. A browser has no such button.
- **Transfer has no field.** A file that asks for one this version cannot do
  gets a button to use the built-in one.
- **A file that cannot be read** gives empty fields and says so.
- **Saving waits for a run**, this app's or another program's.
- **Afterwards** you are where you were. With another darkroom, everything about
  the old one is forgotten.
- **Leaving with unsaved text** asks first. Closing the window does not.
