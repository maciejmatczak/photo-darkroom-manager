# Plan: the event on top

Status: agreed in January 2027, not built. Until it is, the code and the other
documents describe `DEVICE/YEAR/BATCH`. Delete this page when the work is done
and its rules are in [BIG_PICTURE.md](../BIG_PICTURE.md).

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

- **Any folder directly in a batch is a device folder**, whether or not the
  device is in the settings: its place decides, so the darkroom can be read
  without settings. `PHOTOS`, `VIDEOS` and `PUBLISH` there are not devices;
  they are shown as not recognised.
- **Each device folder has its own `PUBLISH`.** So one device can be finished
  alone, and two devices' exports cannot overwrite each other.
- **Loose files directly in a batch have no device.** The app counts and marks
  them, and never tidies, publishes or archives them. The user moves them.
- **The app knows only this layout.** No migration, and no mention of an
  older one. A folder at the top that is not a year is not recognised.
- **Showroom and archive do not change**: `YEAR/ALBUM`, and
  `YEAR/BATCH/DEVICE`. The archive now has the darkroom's own layout.

### What each folder allows

| Action | Batch | Device folder |
| --- | --- | --- |
| Rename | Yes, for all devices at once | No |
| Add devices | Yes | No |
| Tidy, archive | Every device folder in it | That device |
| Publish | Every `PUBLISH` in it, as one run | Its own `PUBLISH` |
| Cull, edit | No: the programs open one folder of photos | Yes |

- **Publishing a batch** can find one name in two devices' `PUBLISH`. Both
  files are left alone, with the reason; the rest are published. Publishing
  the devices one by one then brings the usual clash, with both files shown.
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
- The setting is optional. New batch offers the list, then any other device
  found in the darkroom. A device typed in New batch is not added to the
  settings.

## New batch

One dialog for a new event and for one that exists:

| Part | Shows |
| --- | --- |
| Event | **New**, with a date and a title, or **Existing**, from a list |
| Devices | A box to tick for each known device, and "Another" |

- Any number of devices, at least one. The main device starts ticked.
- **The existing events** are listed newest first, with the devices they have.
  Those are ticked and fixed: only missing ones can be added.
- **"Add device"** on a batch opens the same dialog with that event chosen.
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

- Batches without that device are hidden, and so are other devices' folders.
- **A batch and its device folder become one row.** Its counts and its tidy,
  publish, archive, cull and edit are that device's only. So a click can never
  move files of a device that is hidden.
- Rename is still the batch's, and its dialog names every device it renames.
- The other filters, the search and the totals count only what is shown.

The batch's own page follows the filter too, and says which devices are hidden.

## Steps

The steps go one after another: they touch the same files. Before steps 4 and
5, the dialog and the joined row are drawn as a mockup and agreed.

Two branches under way touch the same code. Merge them before step 1, or expect
conflicts: titles in any language (`domain/batch.py`), and the tests on Windows
(`click_through/` moves to `tests/end_to_end/`).

Each step leaves a working app, with its tests and documents up to date. All
five are one release: the new layout without the filter is worse than today.

### 1. The layout

The same features as today, in the new layout. New batch still takes one
device on the page; the core already takes several.

- `domain/batch.py`: `Batch` is a date and a title. The device leaves it.
- `domain/darkroom.py`: a new `DeviceFolder` (a batch and a device); recognise
  `YEAR/BATCH/DEVICE`; `BatchFolder` becomes a folder in a device folder.
- `domain/folder_view.py`: what a batch and a device folder allow.
- `domain/archive.py`, `showroom.py`, `publish_recipe.py`: take the new types.
- `application/`: publish and archive work on a device folder; rename on a
  batch; `starting_batch.py` takes several devices and an existing batch.
  `whereabouts.py` answers the album for a batch and the archive for a device
  folder. `album_shared_with` goes: a batch now shows its own devices.
- `cli/`, `server/`, then `npm run types`, and the page's tree, batch page and
  dialogs for the moved levels.
- `tests/data/` and its script, then the tests and `click_through/`.
- README, BIG_PICTURE, DEV, AGENTS, `docs/architecture.md` and
  `docs/gui/screens.md`. The README's note on moving older folders goes.

**Done when** one event with two devices goes through new batch, tidy, publish
and archive, device by device, and one rename covers both.

### 2. Actions on a whole batch

Tidy, publish and archive on a batch. The tidy recipe passes over the batch's
loose files, the publish recipe joins several `PUBLISH` folders, and archiving
removes an emptied batch and year.

**Done when** tests cover: loose files stay and are reported; one name in two
devices' `PUBLISH` stays in both; archiving one device never touches another's
folder, even an empty one; a stopped run continues from either level.

### 3. Devices in the settings

The setting, its field on the settings screen and its key in `config set`.

**Done when** a wrong name is explained at its field and hides no other
setting's problem, and a settings file without the key still loads.

### 4. New batch for several devices

The dialog above, and "Add device" on a batch. The list of events comes from
the tree the page already has.

**Done when** an event is created for three devices in one go, and a device is
added later without typing the event's name.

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

## Open work this settles

Remove from [TODO.md](../TODO.md) with the step that does it:

- Empty `DEVICE/YEAR/` folders left by archiving a batch (step 2).
- Naming a device whose batch is already archived as sharing an album (step
  1). Before replacing a file, the publish preview shows both sides anyway.

[Albums in the showroom](research/showroom-albums.md) stays open. It gets
easier: one batch is one event, so it needs one `batch.yaml`.
