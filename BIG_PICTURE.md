# Big Picture

How does the photo darkroom manager fit into the big picture?

## What a photo is

The whole app, its counts and tidy alike, means the same by these words.

| Word | Meaning |
| --- | --- |
| **Image file** | A file that holds a picture, in any format: raw, JPEG, HEIC, TIFF... All formats are equal. Only an image file makes a photo |
| **Photo** | One picture: the image files with the same name in one folder. `A.raf` and `A.jpg` are one photo |
| **Video** | The same with video files |
| **Sidecar** | A file that is neither image nor video and is named after a photo or video in the same folder: `A.xmp`, `A.raf.dop`. It makes no photo and decides nothing; it moves along with its photo or video |
| **Other file** | Everything else, also an `A.xmp` with no photo or video `A` beside it. Tidy leaves it where it is |

- A file's **name** is everything before its last dot; letter case does not
  matter. `IMG_1.jpg` and `IMG_1.edit.jpg` are two photos.
- A file is a sidecar when its name starts with a photo's or video's name
  plus a dot. When several fit, the longest name wins.
- A photo and a video with one name are two things. A sidecar named after a
  whole file (`A.mov.xmp`) goes with that file; a plain `A.xmp` goes with
  the photo.
- A photo or video moves whole, with its sidecars, or not at all.
- `PUBLISH` holds exports of photos already counted, so its contents add
  nothing to the counts of the folders above it.
- Publish, archive and rename take every file, whatever it is.

The extension lists are in
[`core/domain/media.py`](src/photo_darkroom_manager/core/domain/media.py).

## Structure

### Drop off

Where all of the files from multiple sources are dropped off for further processing. Ingest input point.

```
/.../<DROP_OFF>/
	<DEVICE>/
		<files in any structure>
```

- input
	- phone: from Google Photos
	- camera: from SD card
- location: PC
- definitions
	- `DROP_OFF` - drop off directory
	- `DEVICE` - universe unique name, can have user prefix for team-like scenarios
- backup
	- remote: no
	- nas
		- Synology Drive - bare copy
		- snapshots?
- flow
	- review the files
	- recognize events
	- move files from one event into that device's folder in the event's
	  Darkroom batch
- operations
	- "tidy" - put files in year/month folders + PHOTOS/VIDEOS?
- transition
	- to Darkroom Batch

### Darkroom

The place for edits and active work for photos culling end developing. After job is done, photos and videos are published.

```
/.../<DARKROOM>/
	<YEAR>/
		<BATCH>/
			<DEVICE>/
				PUBLISH/
				PHOTOS/
				VIDEOS/
```

Folders hold the event, because that is what gets named and renamed. Anything
else to see things by, such as the device, is a view in the app. If a view is
missing, add it to the app; don't move the folders.

A photo has an event and a device, and folders can put only one first. With
devices on top, one event is a batch to create and to rename for each device.
With the event on top, other devices are in the way of the main camera's work;
the app's device filter solves that, and in a file manager it is accepted.
Reconsider this only when a real import breaks the rule and nothing in the app
can fix it.

- input
	- moved files from Drop off into their `DEVICE`'s folder in the event's
	  `BATCH`
- location: PC
- definitions
	- `DARKROOM` - Darkroom directory
	- `BATCH` - the folder of one event, for all devices
		- must include date and optional name; may be provisional
		- holds the name, so one rename covers every device
	- `DEVICE` - one device's part of the event: the folder the work is done in
		- the devices named in the settings decide which folders in a batch are
		  one; while none is named, every folder is, except `PHOTOS`, `VIDEOS`
		  and `PUBLISH`, which belong inside it
		- each has its own `PUBLISH/`, so one device can be finished alone
	- project folder - any other folder in a batch, like a video project of
	  another program: shown, kept and archived with the batch, and never
	  worked in
	- loose files directly in a batch have no device: they are counted and
	  marked, and never moved
	- `PHOTOS/`, `VIDEOS/` - additional buckets as photos and videos are ingested differently
	- `PUBLISH/` - folder containing the finished exports, ready for the Showroom
- backup
	- remote: no
	- nas
		- Synology Drive - bare copy
		- snapshots?
- flow
	- tidy files
		- put files in PHOTOS/VIDEOS
			- this stage explicitly it should be done automatically when creating a batch?
	- photos/video cull, development
	- if done, export to `PUBLISH/`
- operations
	- tidy, publish and archive work on one device, or on a whole batch
	- tidy - put files in PHOTOS/VIDEOS
	- publish - moves `/PUBLISH` file to the Showroom
	- archive - moves currently selected folder into Archive
		- a batch, and then its year, goes when nothing at all is left in it
		- supports high granularity of folder bases archivization, depending on cull and develop progress

### Showroom

The golden catalog of all of photos in videos in a known structure.

```
/.../<SHOWROOM>/
	<YEAR>/
		<ALBUM>/
```

- input
	- moved files from each device's `PUBLISH` in the Darkroom into the
	  `BATCH`'s `ALBUM`
- location: NAS
- definitions
	- `SHOWROOM` - Showroom directory
	- `ALBUM` - the published photos and videos of one event, from all devices
		- named after its batch for now
		- no folder per device, so it can be browsed by date as one folder
		- the same file name from two devices is a clash; the user decides
- backup
	- remote: **yes**
	- local: **yes**
	- snapshots & hyper backup
- flow
	- no flow, final stage
- suggestion
	- consume Showroom as External Library in the Immich

### Archive

Archival of all of the photos, used or not used to the Showroom.

```
/.../<ARCHIVE>/
	<YEAR>/
		<BATCH>/
			<DEVICE>/
				PHOTOS/
				VIDEOS/
```

- input
	- moved files from Darkroom into Archive
- location: NAS
- definitions
	- `ARCHIVE` - Archive directory
- backup
	- remote: **yes**
	- local: **yes**
	- snapshots & hyper backup
- flow
	- no flow, final stage
