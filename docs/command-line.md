# Command line

`darkroom`, or `dr` for short, does everything the window does, from a
terminal. It is installed with the app. If the command is not found, run
`uv tool update-shell` and open a new terminal.

Say once where your folders are. They share their settings with the window:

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
it out.

## Commands

| Command | What it does |
| --- | --- |
| `status` | Whether the settings are ready, and what to fix |
| `config list \| get \| set` | Show or change settings |
| `inspect [TARGET] [--depth N]` | A folder: files, actions, children |
| `open`, `cull`, `edit TARGET` | Open the folder, or the configured app |
| `tidy`, `publish`, `archive TARGET` | Move files; preview first |
| `rename TARGET [--date D] [--title T \| --no-title]` | Rename a batch, for all its devices |
| `new-batch [DEVICE...] --date D [--title T]` | Create a batch for the devices, or add them to it |

Dates are `YYYY-MM` or `YYYY-MM-DD`. `rename` keeps the current date or
title when one is not given; `--title ""` drops the title, as `--no-title`
does.

**What a command works on.** `tidy`, `publish` and `archive` take a device's
folder, or a batch for every device in it. `tidy` also takes a year, and `tidy`
and `archive` a folder inside a device's.

- Publishing a batch leaves files alone when two devices' `PUBLISH` hold the
  same name; publish the devices one by one to settle it.
- Archiving also removes the batch, and then the year, when nothing at all is
  left in it. Another device's folder stays, even an empty one.
- With `devices` set, any other folder in a batch is a
  [project folder](idea.md#a-batch). `open` and `archive` take it, and every
  other command that works on a folder refuses it. On the whole batch, only
  `archive` includes it.
- `new-batch` without a device is for the main one. One that is not in
  `devices` is added there, after the question. If the settings cannot be read
  or written, nothing is made.

Global options go before the command:

| Option | What it does |
| --- | --- |
| `--config DIR` | Use the `config.yaml` in this folder |
| `--json` | Print one JSON document |
| `-v`, `-vv` | Log more on stderr (info, debug); warnings by default |
| `--log-level LEVEL` | Level of the log file (default `INFO`) |

## Settings

The first `config set` must give all three folders together; later ones can
change any setting alone. `config list` shows every setting and
`config get KEY` one value. The settings are `darkroom`, `showroom`,
`archive`, `devices`, `cull_command`, `edit_command` and `transfer`.

- `devices` is one line of names, like `"Camera, Phone"`, the main one first.
  They decide which folders in a batch are a device's. A wrong name in the file
  means the app is not ready.
- An empty value removes `devices` or a command.
- `transfer` is how files are copied. Only `builtin` works; `rclone` is
  refused for now.
- `config set` is refused while a run goes on. It replaces the file in one
  step, and keeps a copy of a file it could not read as `config.broken.yaml`.
- An open window uses a changed setting from your next step in it; it needs no
  restart.
- `--config DIR` changes only the settings folder. To keep settings, logs and
  the run lock together somewhere else, set `PHOTO_DARKROOM_MANAGER_HOME` to a
  folder.

## Targets

A TARGET is an id or a folder in the darkroom:

- `id:2026/2026-10 Walk/Camera` is an id, the path below the darkroom;
  `id:` alone is the darkroom itself.
- An absolute path, or one starting with `.`, is a path from the current
  folder: `darkroom archive .` inside a device's folder archives it.
- A bare name is tried as both. `Camera` inside `2026/2026-10 Walk` and
  `2026/2026-10 Walk` from anywhere both work. If it names two different
  folders, the command is refused; write `id:` or `./` to choose.
- Paths outside the darkroom are refused.

`inspect` without a target shows the current folder when it is in the
darkroom, and the darkroom otherwise.

Letter case does not matter for folders that exist: the core uses their
spelling on disk, in the showroom, the archive and the output. The one
exception is a bare name read from the current folder on a case-sensitive
system, which needs the case on disk; start it with `./` instead.

## Preview, then run

A command that moves, creates or renames files prints its plan and changes
nothing:

```text
$ darkroom archive .
Archive 2026/2026-10 Walk/Camera: 2 files, 0 already there, 1 clashes, 0 blocked
To:   ...\archive\2026\2026-10 Walk\Camera
Clashes: 1
  2026/2026-10 Walk/Camera/c.jpg (taken by ...\2026-10 Walk\Camera\c.jpg)

plan ee4cdb266279
run it: darkroom archive "id:2026/2026-10 Walk/Camera" --confirm ee4cdb266279
```

- `--confirm FINGERPRINT` runs the plan only if it is still the one shown;
  if files changed since, it is refused. The fingerprint is derived from
  the plan and stored nowhere.
- `--yes` (or `--apply`) says yes in advance and runs the plan as it is
  prepared now. It cannot be combined with `--confirm`.
- When the use case says nothing needs confirming, the command runs at
  once: tidying a tidy folder prints a result with 0 files moved.
- `open`, `cull` and `edit` change no files and run at once.
- No command ever waits for input, so all are safe to run without a
  terminal.

## What is counted

`inspect` counts what a folder holds, and `tidy` what it moves. Photos,
videos and sidecars are counted as things, `files` counts every file:

```text
  files total: 84 photos, 3 videos, 90 sidecars, 2 other (261 files)
```

A tidy preview reads `Tidy X: 12 photos, 3 videos (31 files)`. Its report
says `skipped` in photos and videos, and `failed` and `not reached` in files.
An image or video file whose sidecar could not be moved is not moved either,
and is reported as failed; the next tidy takes them together.

In `--json`, counts are `{photos, videos, sidecars, other, files}`. A tidy
plan has `photos`, `videos`, `files` and `clashes`, each clash
`{kind, files, taken: [{file, target, taken_by, reason}]}`. A tidy result
has `photos_moved`, `videos_moved` and `files_moved`.

When one device's or project folder is archived, the plan and the result name
the batch's others, which stay: `staying` in `--json`. The plan to publish one
device's folder names the other devices, which share the album: `shared_with`.

A folder that cannot be read is never shown as empty. `inspect` shows `?` with
the reason, and under `not all known` what the sums above it miss. In `--json`
its counts and `child_count` are null, with the reason in `problem` (a folder
read before keeps them), and `unread` lists, as `{id, reason}`, the folders
whose numbers are not certain. A command that needs something it cannot read is
refused (exit 3), except `tidy`, which leaves it alone and lists it.

## Clashes

A clash is a file whose target name is taken by different content. An
identical file at the target is not a clash: it counts as already there,
and running only removes the source, which finishes an interrupted move.

With clashes, a run is refused (exit 3) and nothing moves, unless
`--on-conflict` says what to do:

- `skip` (tidy, publish, archive) moves the rest and leaves each clashing
  file where it is. Tidy works on whole photos and videos
  ([what a photo is](idea.md#what-a-photo-is)): if one of its files
  has a clash, all of its files stay, and that is one clash.
- `replace` (publish only) puts the new file in place of the one in the
  showroom. Look first: an album is shared by all devices, so that file may
  be another device's photo, not an older export of yours. The size and date
  of both files are part of what you agree to (`--json` shows them): if either
  changes, `--confirm` is refused. A read-only file is not replaced.

Any other combination is a usage error (exit 2). Add `--on-conflict` to
the preview, and the printed `run it` line carries it. Nothing is ever
overwritten without `replace`. When an archive has only clashes and
nothing else to move, it is refused without a preview. A run refused for
clashes lists them, in text and in `--json`.

## Runs, progress and Ctrl+C

Only one changing command runs at a time, across processes: a second one
is refused as `busy` (exit 3).

While files move, progress is shown on stderr when stderr is a terminal,
and nowhere otherwise; stdout carries only the result. The first Ctrl+C
stops between files, never in the middle of one: the result says what
moved and what was not reached, and the exit code is 130. `rename` and
`new-batch` are a single step, which Ctrl+C does not interrupt.

Before anything changes, a run looks at the files once more, which can take
long on a network drive. Ctrl+C then ends it with nothing changed and exit
code 130; there is no report.

A move to another drive copies to a hidden `.NAME.partial-<run id>` file,
checks its size, puts it in place and only then removes the source.
Partial files left by an interrupted run are removed by the next run that
writes to that folder.

## Logs

They are in the user's log folder for the app, or in `logs/` under
`PHOTO_DARKROOM_MANAGER_HOME` when it is set.

- **Run logs**, in `runs/`: one file for each tidy, publish or archive that
  moves files, named `{date}_{time}_{action}_{path}.log` after the folder's
  path in the darkroom; inside, a publish or archive run also records its
  target folder. The result prints the log's path. They are never cleaned
  up.
- **Application logs**: one file for each command, deleted after 30 days.

## JSON and exit codes

With `--json`, stdout holds exactly one document:
`{"format": 1, "command": ..., "ok": ...}`, plus `result`, `error` or both.
A `result` is a view, a plan or a report:

- A plan is `{kind: "plan", action, id, ...its own fields, fingerprint,
  needs_confirmation, confirm}`. `confirm` is the command to run as a list
  of arguments, `null` when nothing needs confirming.
- A report is `{kind: "result", action, outcome, ...its own fields}`.
  Actions that move files report `failed`, `skipped`, `not_reached`,
  `stopped` and `log`.

The own fields are those of the core's preview and report classes. An
`error` has a `kind`, a `message` and, where known, a `fix`; a refused run
returns its current plan with the error.

| Exit code | Meaning |
| --- | --- |
| 0 | Done, nothing to do, or a preview printed |
| 1 | The command or some of its files failed |
| 2 | Usage error (bad options or arguments) |
| 3 | Refused; the error's `kind` is e.g. `refused`, `busy`, `ambiguous` |
| 4 | The settings are missing or invalid |
| 5 | No such folder, or a path outside the darkroom |
| 130 | Stopped with Ctrl+C |
