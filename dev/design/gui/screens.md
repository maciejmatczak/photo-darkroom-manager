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

One row per folder, with its counts, then the actions of the three areas. A
batch's row has the name, so it renames and adds devices. Its tidy, publish and
archive work on all its devices, as one run.

- Rows are ordered by name. Clicking the heading reverses that.
- Filters keep what is untidy, has something to publish or is not recognised.
  Search finds batches and the folders in them by name. Both hide rows and never
  move them.
- Years and batches start open, devices closed. What you open stays open when a
  part of the tree is read again, but not between starts.
- A folder that is not recognised stays in its place, marked, with what is wrong
  and only the open button.
- **Refresh reads everything again.** It turns until that ended; all stays
  usable, and what differs appears by itself. A reading that failed is said
  above what was read before.
- A project folder has an icon of its own and cannot be opened up in the tree.
- A batch's row says how many photos and videos lie directly in it, in no
  device's folder.
- Tidy counts photos and videos, publish counts the files directly in
  `PUBLISH`; the tooltip says which.

### One device alone

A button for each device and one for all, above the tree. It starts at the main
device, or at all when the settings name none. With a device chosen, nothing of
another device is in the tree, so no click can reach it
([what the view holds](../knowledge.md#one-devices-view)).

- Changing the device keeps the rows until the new ones are there; the button
  pulses meanwhile. A chosen device that is gone gives way to all.

- **A batch and the device's folder are one row**, with the batch's name.
  Rename, add device and the album are the batch's; everything else is the
  device's. The rename dialog names every device it covers.
- Batches without the device are hidden, and a line under the tree says how
  many. So are project folders. A folder that is not recognised still shows, as
  it may be anyone's.
- Totals, filters and search count only what is shown.
- **A batch's page** does the same. It names what is hidden, and "Show all
  devices" shows it until you leave the page.
- **Archive** says which folders of the batch stay in the darkroom.

## A folder that cannot be read

It never shows as empty or as 0.

- Never read, its numbers are dashes. Read before, they stay, with a question
  mark. So do the numbers above that include it. The tooltip names the folder
  and why.
- Tidy and publish stay usable, without a number where none is known: the
  preview reads the disk and decides.
- A darkroom folder that is away or cannot be read is a failed reading.

## One batch

The same information and buttons as its row, larger, with its folders as tree
rows, to work on one device alone. It says when a `PUBLISH` still holds files.
Back (the button, Escape or the mouse's back button) returns to the tree as it
was left.

Refresh here reads this batch only.

The buttons for the album and the archive folder, here and in the tree, are
faded, with the reason, when the folder is not there or its area cannot be
reached, and pulse while that is still being found out. A slow drive holds up
nothing else.

## Tidy, publish, archive

1. **Preview.** From where to where, how many files, clashes, and files left
   alone with the reason. The main button names the number: "Publish 8 files".
2. **Run.** The count, the file being moved, one tile per file (a bar when there
   are too many), and "Stop after this file". First the files are checked
   against the preview. A short check only keeps the preview's button busy; a
   longer one shows this screen with "Checking the files…", no count, and
   "Stop".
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
- **Publish** names the other devices that share the album.
- **For a whole batch** the previews name its devices, and show each file with
  the device it is in.
- **Archive** also lists what blocks it. It warns above the main button when
  files in `PUBLISH` would go to the archive.

**A run stopped while checking** changed nothing, so there is no result: you
are back where you were, and a line at the bottom says so.

**A result you closed** stays closed, also when the window loads again.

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

**After archiving a device** from its batch's page you are on that page again.
You are in the tree when nothing is left of the batch, or when the page showed
that device alone: it must not turn into another device's page under your hand.

## New batch and rename

Each is one step, so the dialog shows what will happen and its button is the
confirmation.

- **New batch** makes a new one, with today's date filled in, or takes an
  existing one from a list. "Add device", on a batch, opens it with that batch
  chosen.
- **Devices are boxes to tick**, and "Another" has a text field. For a new batch
  the device the tree shows is ticked, else the main one. What a batch has
  already stays ticked. Each folder that will be made is shown, with a note when
  a device is new.
- **Typing the name of a batch that exists** is not refused: the dialog turns
  into "Add devices" and says so.
- **Rename** is filled in with the batch's name and names the devices it covers.
  Emptying the title removes it. It shows the old and the new path, and says
  when an album or archive folder keeps the old name.
- **As you type**, after a short pause, the core is asked. Its reason appears at
  the field, but not at one that is untouched and empty.
- **The button acts on the fields as they are.** If the answer brings a note
  that was not shown yet, it must be pressed again.
- **If something is in the way**, such as a run or a folder held open, the
  dialog says so and keeps what was typed.
- **Afterwards** a new batch's page opens, and a renamed row is shown with its
  folders still open. A filter, search or chosen device that would hide it is
  cleared, and the line at the bottom says so.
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
- **Your devices** is one line of names, the main one first. Its hint says what
  becomes of other folders in a batch.
- **Choose…** opens the system's folder dialog. A browser has no such button.
- **Transfer has no field.** A file that asks for one this version cannot do
  gets a button to use the built-in one.
- **A file that cannot be read** gives empty fields and says so.
- **Saving waits for a run**, this app's or another program's.
- **Afterwards** you are where you were. With another darkroom, everything about
  the old one is forgotten.
- **Leaving with unsaved text** asks first. Closing the window does not.
