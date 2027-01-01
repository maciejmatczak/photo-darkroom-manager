# The idea

Photos come off a camera and a phone, get sorted, developed and finished, and
then have to be kept. Doing that by hand in folders is slow, because every
place has its own layout. It is risky, because a file gets overwritten or a
copy to a network drive dies halfway. And nobody sees what is still waiting.

Darkroom does the moving and shows what waits. It does not edit, catalogue or
back up: other programs do that well. Your photos stay ordinary files in
ordinary folders, so you can leave the app at any time and lose nothing.

## Three places

| Place | Holds | Organized by |
| --- | --- | --- |
| **Darkroom** | Work in progress | Year, batch, device |
| **Showroom** | Finished photos, to look at and share | Year, album |
| **Archive** | Everything worth keeping, used or not | Year, batch, device |

```text
darkroom/2026/2026-10 Walk/Camera/PUBLISH/
showroom/2026/2026-10 Walk/
archive/2026/2026-10 Walk/Camera/
```

Files only ever leave the darkroom. An empty darkroom means the work is done.

## A batch

A **batch** is one event: a day, a trip, a party. It is a folder named by its
date and, if you like, a title: `2026-10-05 Walk`, or `2026-10` for a month.

Inside it, each **device** has a folder of its own, like `Camera` and `Phone`.
That is where the work is done, so you can finish the camera's photos while the
phone's still wait. In a device's folder are:

- `PHOTOS` and `VIDEOS`, where tidying sorts the files
- `PUBLISH`, where you export finished photos
- any other folders you make

A batch can also hold a **project folder**, like one of a video program. It is
kept and archived with the batch, and never tidied or published.

An **album** is a batch's folder in the showroom. All its devices share it, so
the photos of a walk from a camera and a phone end up side by side.

## The way of a photo

1. Start a batch, and move new files into your device's folder in it with your
   file manager.
2. **Tidy** it, so photos and videos are apart.
3. **Cull** and **edit**, in the programs you already use.
4. Export the finished photos to `PUBLISH`, and **publish** them.
5. **Archive** what is left. The darkroom is free for the next batch.

The app does not force this order. It shows what is there and never decides
what stage a batch is in.

## What you can count on

- You see what will happen before it happens, and it does exactly that. If the
  files changed in the meantime, it shows you the new plan instead.
- Nothing is overwritten unless you choose it, and only in the showroom. The
  archive never replaces a file.
- A file never appears half-copied. If a run is interrupted, the next one
  finishes the work.
- A run can be stopped between two files, and every moved file is recorded.
- There is no undo.

## What a photo is

Counts and tidying mean the same by these words.

| Word | Meaning |
| --- | --- |
| **Image file** | A file that holds a picture, in any format: raw, JPEG, HEIC, TIFF... All formats are equal. Only an image file makes a photo |
| **Photo** | One picture: the image files with the same name in one folder. `A.raf` and `A.jpg` are one photo |
| **Video** | The same with video files |
| **Sidecar** | A file that is neither image nor video and is named after a photo or video in the same folder: `A.xmp`, `A.raf.dop`. It moves along with its photo or video |
| **Other file** | Everything else, also an `A.xmp` with no photo or video `A` beside it. Tidying leaves it where it is |

- A file's **name** is everything before its last dot; letter case does not
  matter. `IMG_1.jpg` and `IMG_1.edit.jpg` are two photos.
- A file is a sidecar when its name starts with a photo's or video's name plus
  a dot. When several fit, the longest name wins.
- A photo and a video with one name are two things. A sidecar named after a
  whole file (`A.mov.xmp`) goes with that file; a plain `A.xmp` goes with the
  photo.
- Tidying moves a photo or video whole, with its sidecars, or not at all.
- `PUBLISH` holds exports of photos already counted, so it adds nothing to the
  counts of the folders above it.
- Publishing, archiving and renaming take every file, whatever it is.
