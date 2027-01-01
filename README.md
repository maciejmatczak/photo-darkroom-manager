# photo-darkroom-manager

Moves photos from the darkroom, where you work on them, to the showroom and
the archive. [BIG_PICTURE.md](BIG_PICTURE.md) explains the idea behind it.

The app is a command line tool for now. A new graphical interface is planned;
[the old one](#the-old-graphical-app) can still be installed.

## Installation

Install [uv](https://docs.astral.sh/uv/), then:

```bash
uv tool install --python 3.13 git+https://github.com/maciejmatczak/photo-darkroom-manager
```

Later, `uv tool upgrade photo-darkroom-manager` brings the newest version.

## First steps

The command is `darkroom`, or `dr` for short. Tell it once where your three
folders are; they must exist:

```bash
darkroom config set darkroom D:/Photos/darkroom showroom D:/Photos/showroom archive D:/Photos/archive
darkroom status
```

Then, for each batch of photos:

```bash
darkroom new-batch Camera --date 2026-10 --title Walk
darkroom inspect "id:Camera/2026/2026-10 Walk"
darkroom tidy "id:Camera/2026/2026-10 Walk"
darkroom publish "id:Camera/2026/2026-10 Walk"
darkroom archive "id:Camera/2026/2026-10 Walk"
```

| Command | What it does |
| --- | --- |
| `new-batch` | Creates a batch with its `PUBLISH` folder |
| `inspect` | Shows a folder: its files, what is untidy, what you can do |
| `tidy` | Sorts photos into `PHOTOS` and videos into `VIDEOS`, each with its sidecars |
| `publish` | Moves the files in `PUBLISH` to the showroom |
| `archive` | Moves the batch to the archive |
| `rename` | Changes a batch's date or title, in the darkroom only |
| `open`, `cull`, `edit` | Opens a folder, or your culling or editing app |

A photo is one picture, however many files it has: `A.raf`, `A.jpg` and
`A.xmp` are one photo ([what a photo is](BIG_PICTURE.md#what-a-photo-is)).

A command that changes files first shows its plan and the command that
carries it out; nothing changes until you run that. `--yes` skips the
preview. Nothing is overwritten unless you ask for it.

[DEV.md](DEV.md#commands) describes the commands in full: targets, clashes,
logs, JSON output and exit codes.

## Folders

A **batch** is a dated folder (`YYYY-MM[-DD][ title]`) of work from one
device. The darkroom is organized by device. The showroom holds **albums**,
each named after its batch and shared by all devices. The archive is organized
by batch, with one folder per device inside:

```text
darkroom/Camera/2026/2026-10 Walk/PUBLISH/
showroom/2026/2026-10 Walk/
archive/2026/2026-10 Walk/Camera/
```

Versions before batches used `darkroom/YEAR/ALBUM/DEVICE/`. Move such folders
to `darkroom/DEVICE/YEAR/BATCH/` by hand; the app does not migrate them.

## The old graphical app

The last version with a graphical interface is tagged `last-old-gui`:

```bash
uv tool install --force --python 3.13 git+https://github.com/maciejmatczak/photo-darkroom-manager@last-old-gui
```

It starts with `photo-darkroom-manager` or `dr-mng` and gets no fixes. Both
versions use the same settings file, but only one can be installed at a time.
The new one ignores `PHOTO_DARKROOM_MANAGER_CONFIG_PATH`; give it the folder
of the settings file with `--config` instead.

## Development

[DEV.md](DEV.md) covers setup, checks and CI,
[docs/architecture.md](docs/architecture.md) how the code is organized.
