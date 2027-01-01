# Plan: the event on top

Status: agreed in January 2027. Steps 1 to 3 are built, and so are the project
folders; the other documents describe them. Steps 4 and 5 are open. Delete this
page when they are done; the layout's rules are in
[BIG_PICTURE.md](../BIG_PICTURE.md).

## The decision

```text
darkroom/2027/2027-01 winter trip/
    Camera/  PHOTOS/  VIDEOS/  PUBLISH/
    Phone/   PHOTOS/  PUBLISH/
```

> Folders hold the event, because that is what gets named and renamed.
> Anything else to see things by, such as the device, is a view in the app.
> If a view is missing, add it to the app; don't move the folders.

A photo has an event and a device, and folders can put only one first:

| On top | What is missing | How the app fills it |
| --- | --- | --- |
| **Event** | Seeing one device only | A filter: a view, nothing on disk |
| Device | One folder for the event | Keeping copies of its name the same |

The first is the smaller gap. With devices on top, one event means a batch to
create, and to rename, for each device. With the event on top, other devices'
folders are in the way of the main camera's work, which is most of the work.
The filter solves that in the app. In a file manager it stays: accepted.

The names stay provisional, as now: `2027-01` alone is a valid batch.

**Reopen this only when** a real import breaks the rule above and a filter or a
button in the app cannot fix it.

## The rules

**Words.** A **batch** is the event's folder, `YEAR/BATCH`, for all devices. A
**device folder** is one device's part of it. The batch holds the name, the
device folder holds the work.

- **The devices in the settings decide which folders in a batch are a
  device's.** Any other is a **project folder**, like `Resolve` for a video
  project: see below. While no device is named, every folder is a device's.
  `PHOTOS`, `VIDEOS` and `PUBLISH` there are neither; they are shown as not
  recognised.
- **Each device folder has its own `PUBLISH`.** So one device can be finished
  alone, and two devices' exports cannot overwrite each other.
- **Loose files directly in a batch have no device.** The app counts and marks
  them, and never tidies, publishes or archives them. The user moves them.
- **The app knows only this layout.** No migration, and no mention of an
  older one. A folder at the top that is not a year is not recognised.
- **Showroom and archive do not change**: `YEAR/ALBUM`, and
  `YEAR/BATCH/DEVICE`. The archive now has the darkroom's own layout.

### What each folder allows

| Action | Batch | Device folder | Project folder |
| --- | --- | --- | --- |
| Open | Yes | Yes | Yes |
| Rename | Yes, for all devices at once | No | No |
| Add devices | Yes | No | No |
| Tidy | Every device folder in it | That device | Never |
| Publish | Every `PUBLISH` in it, as one run | Its own `PUBLISH` | Never |
| Cull, edit | No: the programs open one folder of photos | Yes | Never |
| Archive | Every device and project folder in it | That device | On its own |

- **Publishing a batch** can find one name in two devices' `PUBLISH`. Both
  files are left alone, with the reason; the rest are published. Publishing
  the devices one by one then brings the usual clash, with both files shown.
- **A project folder** is one row with the counts of all it holds: the folders
  in it are another program's business. It is never untidy. When the last device
  is archived alone, it stays, and so does the batch.
- **Archiving** the last device folder leaves an empty batch. The batch, and
  then the year, is removed when nothing at all is left in it. A batch with
  loose files, or another device's folder, even an empty one, stays.

## Devices in the settings

```yaml
devices: Camera, Phone, Drone
```

- The first is the **main device**. Order is the only thing to set.
- One line of text, in the file, the settings screen and `config set` alike. It
  becomes a value object around text, which the settings file's store already
  supports. A name in the list cannot hold a comma; the other rules for a
  device's name are today's.
- A name that is wrong, or there twice, blocks saving and is quoted at the
  field. One written into the file by hand stops the app until it is fixed:
  running without the list would tidy project folders.
- The setting is optional. New batch offers the list. A device typed there
  **joins the list**, or its folder would be a project folder. Without a list
  nothing is added: a first name in it would turn the other devices' folders
  into project folders.

## New batch

One dialog for a new batch and for one that exists:

| Part | Shows |
| --- | --- |
| Batch | **New**, with a date and a title, or **Existing**, from a list |
| Devices | A box to tick for each known device, and "Another" |

- Any number of devices, at least one. The main device starts ticked.
- **The existing batches** are listed newest first, with the devices they have.
  Those are ticked and fixed: only missing ones can be added.
- **"Add device"** on a batch opens the same dialog with that batch chosen.
- **Typing the name of an existing batch is not refused.** The preview says
  "Adds Phone to this batch", so the use case stays one: make the folders that
  are missing. Asking for nothing new changes nothing and says so.
- Each new device folder gets its `PUBLISH`.
- Create a folder for a device when it has files, not in advance: adding one
  later takes two clicks.

On the command line: `new-batch [DEVICE ...] --date D [--title T]`. Without a
device it is the main one; with none in the settings it is a usage error.

## The device filter

A choice above the tree: all devices, or one. It starts at the main device, or
at all when there is none, and is not kept between starts, like the rest of the
tree's state.

With one device chosen:

- Batches without that device are hidden, and so are other devices' folders and
  project folders.
- **A batch and its device folder become one row.** Its counts and its tidy,
  publish, archive, cull and edit are that device's only. So a click can never
  move files of a device that is hidden.
- Rename is still the batch's, and its dialog names every device it renames.
- The other filters, the search and the totals count only what is shown.

The batch's own page follows the filter too, and says which devices are hidden.

## Steps

The steps go one after another: they touch the same files. Before steps 4 and
5, the dialog and the joined row are drawn as a mockup and agreed.

Each step leaves a working app, with its tests and documents up to date. All
five are one release: the new layout without the filter is worse than today.

### 1. The layout (done)

The same features in the new layout. New batch takes one device on the page; the
core and the command line take several, and add devices to a batch that exists.
Tidy already takes a batch, as it takes a year: it was built that way.

### 2. Actions on a whole batch (done)

Publish and archive on a batch, and tidy on its row. The publish recipe joins
several `PUBLISH` folders, and archiving removes an emptied batch and year.

**Done when** tests cover: loose files stay and are reported; one name in two
devices' `PUBLISH` stays in both; archiving one device never touches another's
folder, even an empty one; a stopped run continues from either level.

### 3. Devices in the settings (done)

The setting, its field on the settings screen and its key in `config set`.

**Done when** a wrong name is explained at its field and hides no other
setting's problem, and a settings file without the key still loads.

### 4. New batch for several devices

The dialog above, and "Add device" on a batch. The list of batches comes from
the tree the page already has.

**Done when** a batch is created for three devices in one go, and a device is
added later without typing the batch's name.

### 5. The device filter

`page/tree/rows.ts` decides the rows; the joined row sends the device folder's
path. Add a click-through test that archives with a filter on and finds the
hidden device's files untouched.

**Done when** choosing Camera shows no other device anywhere in the tree, and
every button acts on Camera alone.

## Not in this plan

Offering archived events in New batch, for photos that arrive late: see
[TODO.md](../TODO.md). Until then, typing the event's name again works: the
archive keeps both under one batch.

## Watch for

- **Renaming an event that is partly archived or published** splits it: the
  rename changes the darkroom only, as today. With devices archived one by one
  this will happen more often. In step 1, the rename dialog says so when the
  whereabouts already know of an album or an archive folder.
- **One open folder blocks the rename of the whole event** on Windows, now for
  every device. The existing message covers it.
- **One more level in the tree.** The joined row removes it again while the
  filter is on.

## Work this makes easier

[Albums in the showroom](research/showroom-albums.md) stays open. It gets
easier: one batch is one event, so it needs one `batch.yaml`.
