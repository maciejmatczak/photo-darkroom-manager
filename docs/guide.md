# Guide

The words used here are explained in [the idea](idea.md).

## The tree

The first screen is your darkroom: years, batches and the folders in them, each
with its counts and its buttons. Click a batch's name to open it alone.

The app starts with your main device alone: each batch is one row, and tidy,
publish and archive work on that device only. The buttons above the list show
another device, or all of them. With all shown, a batch's buttons work on all
its devices, and each device also has a row of its own.

- A **filled** button has something waiting, and says how much. An **outlined**
  one can be used. A **faded** one has nothing to do; its tooltip says why.
- The filters show only what is untidy, has something to publish, or is a folder
  the app does not recognise.
- A folder that cannot be read, say for lack of permission or on a network
  drive that does not answer, never shows as empty. Its numbers are a dash, or
  the last ones known with a question mark, and so are those that include it.
  The tooltip says what could not be read.
- **Refresh** reads the disk again, after you changed files elsewhere. Above
  the list it reads everything; on a batch's page, only that batch. You can go
  on working meanwhile.

## Start a batch

**New batch** asks for a date, a title if you like, and the devices. It makes a
folder for each device, with `PUBLISH` inside. Then move your new files in with
your file manager; the app does not fetch them from a card or phone.

Put files into a device's folder, not directly into the batch. The app counts
and marks files that are in no device's folder, but never moves them.

**Add device** gives a batch another device later, for example when the phone's
photos arrive after the camera's.

**Rename** changes a batch's date or title, for all its devices. It changes the
darkroom only: an album or archive folder made earlier keeps the old name.

## Tidy

Sorts photos into `PHOTOS` and videos into `VIDEOS`, in the folder you choose
and the folders in it. Sidecars go along. `PUBLISH` and other files are left
alone.

## Cull and edit

Start your own programs on the folder. Without a command in the settings, the
buttons are not there. **Open** shows the folder in the file manager.

## Publish

Moves the files in `PUBLISH` to the batch's album in the showroom. Folders
inside `PUBLISH` stay where they are.

When you publish a whole batch and two devices have a file with the same name,
both stay. Publish the devices one by one to settle it.

## Archive

Moves a device's folder, one folder in it, or the whole batch to the archive
with every file in it, and removes the folders this empties. The batch itself
goes when nothing is left in it. Files still in `PUBLISH` go to the archive too,
not to the showroom; the preview warns you.

## The preview

Tidy, publish and archive first show what will move and where. Nothing changes
until you confirm. When a folder or file they need cannot be read, publish,
archive and rename say so and do nothing; tidy leaves it alone, lists it and
does the rest.

A **clash** is a file whose name is taken by a different file at the target.
Leaving it where it is comes preselected. When publishing you can also
**replace** the showroom's file. Look first: the album is shared by all
devices, so that file may be another device's photo. The replaced file is gone
for good.

An identical file at the target is no clash. It is what an interrupted run
leaves behind, and the run finishes it.

## During a run

First the files are checked against the preview. When that takes a moment, the
screen says so, and **Stop** ends it with nothing changed.

Then you see each file as it moves. **Stop after this file** ends the run
between two files, and closing the window asks first. You can leave the screen
while it runs; other changes wait until it ends. If a file could not be moved,
the result says which and why, and it stays where it was.

## The showroom or archive is not connected

Everything in the darkroom keeps working. Publishing or archiving says that the
place cannot be reached, and changes nothing.
