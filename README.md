# photo-darkroom-manager

A desktop app that moves photos from the darkroom, where you work on them, to
the showroom and the archive. It shows the darkroom as a tree, with what waits
in each batch, and moves files only after showing you what it will do.
[BIG_PICTURE.md](BIG_PICTURE.md) explains the idea behind it.

The app is called **Darkroom**. It is made and tried on Windows; its window has
never run on Linux. There is also a [command line](#command-line).

## Install

Install [uv](https://docs.astral.sh/uv/), then run:

```powershell
uv tool install --force --reinstall --python 3.13 https://github.com/maciejmatczak/photo-darkroom-manager/releases/latest/download/photo-darkroom-manager.tar.gz
```

The same command **updates** to the newest release, and replaces the old
graphical app if you have it. **Close Darkroom first**: an update or removal
while it is open fails and leaves the app broken. To repair it, close the
window, run this, and then the install command again; your settings stay:

```powershell
uv tool uninstall photo-darkroom-manager
```

The window uses the Microsoft Edge WebView2 Runtime, which Windows 11 and
current Windows 10 already have. Darkroom says so if it is missing.

## Start

The command is `darkroom-gui`. To start it without a terminal:

1. Open the folder `%USERPROFILE%\.local\bin` in File Explorer (paste it into
   the address bar; `uv tool dir --bin` prints the folder if it is elsewhere).
2. Right-click `darkroom-gui.exe` and choose **Pin to Start**, or **Create
   shortcut** and move the shortcut to your desktop.

The shortcut keeps working after an update. If the app cannot start, it says
why in a message.

## First start

The settings screen opens. Give it your three folders, which must be separate:
the **darkroom**, the **showroom** and the **archive**. The darkroom must
exist. Optionally, say which programs **Cull with** and **Edit with** start:
`{folder}` stands for the folder you open, `{first_image_in_folder}` for its
first photo.

## What you can do

A **batch** is the dated folder of one event. In it, each device has a folder
of its own, where the work is done. Tidy, publish and archive work on one
device, or on the whole batch for all its devices.

Say what your devices are in the settings ("Your devices"). Any other folder in
a batch, like `Resolve` for a video project, is then a **project folder**: the
app shows and archives it, and never tidies or publishes what is in it. Until
you name your devices, every folder in a batch is taken for a device's.

The app starts with your main device alone, the first you named: each batch is
one row, and every button works on that device only. The buttons above the list
show another device, or all.

The actions are:

| Action | What it does |
| --- | --- |
| New batch | Creates a batch with a folder for each device you tick, or adds devices to one |
| Rename | Changes a batch's date or title, in the darkroom only |
| Open | Opens the folder, its album or its folder in the archive |
| Cull, Edit | Starts your program on the folder |
| Tidy | Sorts photos into `PHOTOS`, videos into `VIDEOS` |
| Publish | Moves the files in `PUBLISH` to the showroom |
| Archive | Moves the folder to the archive |

A photo is one picture, however many files it has: `A.raf`, `A.jpg` and
`A.xmp` are one photo ([what a photo is](BIG_PICTURE.md#what-a-photo-is)).

Tidy, publish and archive first show a preview. Nothing changes until you
confirm, nothing is overwritten unless you ask for it, and a run can be stopped
between two files. Closing the window during a run asks first.

## Folders

A batch is named `YYYY-MM[-DD][ title]` and sits in the folder of its year. The
darkroom and the archive have one folder per device in it. The showroom holds
**albums**, each named after its batch and shared by its devices:

```text
darkroom/2026/2026-10 Walk/Camera/PUBLISH/
showroom/2026/2026-10 Walk/
archive/2026/2026-10 Walk/Camera/
```

Put photos into a device's folder, not directly into the batch: the app counts
and marks files that are in no device's folder, and never moves them.

## Command line

`darkroom`, or `dr` for short, does the same from a terminal. If the command is
not found, run `uv tool update-shell` and open a new terminal.

```powershell
darkroom config set darkroom D:/Photos/darkroom showroom D:/Photos/showroom archive D:/Photos/archive
darkroom config set devices "Camera, Phone"
```

Then, for each event (add `/Camera` to an id to work on that device alone):

```bash
darkroom new-batch Camera Phone --date 2026-10 --title Walk
darkroom inspect "id:2026/2026-10 Walk"
darkroom tidy "id:2026/2026-10 Walk"
darkroom publish "id:2026/2026-10 Walk"
darkroom archive "id:2026/2026-10 Walk"
```

A command that changes files first shows its plan and the command that carries
it out. [DEV.md](DEV.md#commands) describes the commands in full.

## The old graphical app

The last version before this window is tagged `last-old-gui`. To go back to it:

```powershell
uv tool install --force --python 3.13 git+https://github.com/maciejmatczak/photo-darkroom-manager@last-old-gui
```

It starts with `photo-darkroom-manager` or `dr-mng` and gets no fixes. Both
versions use the same settings file, but only one can be installed at a time.
The new one ignores `PHOTO_DARKROOM_MANAGER_CONFIG_PATH`; give the command line
the folder of the settings file with `--config` instead.

## Development

[DEV.md](DEV.md) covers setup, checks, CI and releases,
[docs/architecture.md](docs/architecture.md) how the code is organized.
