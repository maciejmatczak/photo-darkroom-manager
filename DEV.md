# Development

## Prerequisites

- [uv](https://docs.astral.sh/uv/) (installs and manages Python)
- Python **3.13** (see `requires-python` in `pyproject.toml`; uv can
  install it for you)
- [Node](https://nodejs.org/) **22** (22.12 or later), only to work on the
  GUI's page or to build the package. The core, the CLI and the tests need
  no Node; `uv sync` neither.

## One-time setup

From the repository root:

1. **Install dependencies** (runtime + dev tools: Ruff, ty, import-linter,
   pytest, pre-commit):

   ```bash
   uv sync --group dev
   ```

2. **Install the page's packages** (needs Node):

   ```bash
   cd src/photo_darkroom_manager/gui/page
   npm ci
   npm run build
   ```

3. **Install Git hooks** (lint/format on commit, conventional commit
   message on `commit-msg`):

   ```bash
   uv run pre-commit install
   uv run pre-commit install --hook-type commit-msg
   ```

4. **Optional — validate the whole tree** before your first push (close
   to what CI runs):

   ```bash
   uv run pre-commit run --all-files
   ```

   That runs Ruff, **ty**, the import contracts, and the other hooks. You
   can also run tools directly:

   ```bash
   uv run ruff check .
   uv run ruff format .
   uv run ty check
   uv run lint-imports
   uv run pytest
   ```

## Day to day

- Commits run **Ruff** (check + format), **ty** (`ty check`), the import
  contracts (`lint-imports`), and file hygiene hooks; the **commit
  message** must follow
  [Conventional Commits](https://www.conventionalcommits.org/) (e.g.
  `feat: …`, `fix: …`, `chore: …`).
- Run `uv run pytest` before you commit: the hooks don't run the tests.
- Run `uv run pre-commit run --all-files` anytime you want local hooks on
  the full tree without committing.
- Run `uv run ruff check .`, `uv run ruff format .`, or `uv run ty check`
  if you prefer calling tools directly (see
  `.cursor/rules/development-guide.mdc` for a suggested order).

**Merge/squash commits:** Messages produced by GitHub when merging may not
be conventional; align with your team (e.g. squash with a conventional
subject, or use merge strategies that satisfy the hook).

## Running the CLI

`darkroom` (short name `dr`) drives the core from a shell or an agent. It
is installed with the project by `uv sync`; run it as `uv run darkroom`
from the repository, or as `.venv/Scripts/darkroom` (Windows) or
`.venv/bin/darkroom` from anywhere, for example inside the darkroom.

```bash
uv run darkroom --help
uv run darkroom config set darkroom D:/scratch/darkroom \
  showroom D:/scratch/showroom archive D:/scratch/archive
uv run darkroom status
```

The three folders must exist. Use throwaway ones: see below.

The first `config set` must give all three areas together; later ones can change
any setting alone. `config list` shows every setting and `config get KEY` one
value. The settings are `darkroom`, `showroom`, `archive`, `devices`,
`cull_command`, `edit_command` and `transfer`. `devices` is one line of names,
like `"Camera, Phone"`, the main one first; an empty value, as for a command,
removes the setting. The names decide which folders in a batch are a device's: a
wrong one in the file means the app is not ready. For `transfer`, only `builtin`
works until the rclone adapter exists: `config set` refuses `rclone`, and
`status` reports a settings file that already has it. `config set` is refused
while a run goes on. It replaces the file in one step, and keeps a copy of a
file it could not read as `config.broken.yaml`.

Global options go before the command:

| Option | What it does |
| --- | --- |
| `--config DIR` | Use the `config.yaml` in this folder |
| `--json` | Print one JSON document |
| `-v`, `-vv` | Log more on stderr (info, debug); warnings by default |
| `--log-level LEVEL` | Level of the log file (default `INFO`) |

### Development runs are isolated

Code running from a source checkout (`uv run darkroom`, an editable
install) never uses your own settings, logs or run lock. They are kept in
`config/`, `logs/` and `data/` under `.dev/` in the checkout, which Git
ignores. Each checkout and worktree has its own, so the first run in one
says it is not set up: give it its own `config set`, on throwaway folders.
The settings are what decides which photos a command moves.

To keep the three folders somewhere else, set
`PHOTO_DARKROOM_MANAGER_HOME` to a folder; an empty value counts as not set.
It wins over `.dev/`, for installed versions too.

Only an installed version (`uv tool install`, see [README.md](README.md)) uses
your user folders. The run lock is kept in `data/`, so a development run and
an installed one don't exclude each other; never point a development run at
real photos.

`--config DIR` changes only the settings folder: logs and the run lock stay
where they would be without it.

### Commands

| Command | What it does |
| --- | --- |
| `status` | Whether the settings are ready, and what to fix |
| `config list \| get \| set` | Show or change settings |
| `inspect [TARGET] [--depth N]` | A folder: files, actions, children |
| `open`, `cull`, `edit TARGET` | Open the folder, or the configured app |
| `tidy`, `publish`, `archive TARGET` | Move files; preview first |
| `rename TARGET [--date D] [--title T \| --no-title]` | Rename a batch |
| `new-batch [DEVICE...] --date D [--title T]` | Create a batch for the devices, or add them to it |

Dates are `YYYY-MM` or `YYYY-MM-DD`. `rename` keeps the current date or
title when one is not given. `tidy`, `publish` and `archive` take a device's
folder, or a batch for every device in it. `tidy` also takes a year, and `tidy`
and `archive` a folder inside a device's.

Publishing a batch leaves files alone when two devices' `PUBLISH` hold the same
name; publish the devices one by one to settle it. Archiving also removes the
batch, and then the year, when nothing at all is left in it. Another device's
folder stays, even an empty one.

With `devices` set, any other folder in a batch is a project folder: `open` and
`archive` take it, every other command refuses it, and one on the whole batch
only archives it. `new-batch` without a device is for the main one; with one
that is not in `devices`, it adds it there, after the question.

### Targets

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

### Preview, then run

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

### What is counted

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

### Clashes

A clash is a file whose target name is taken by different content. An
identical file at the target is not a clash: it counts as already there,
and running only removes the source, which finishes an interrupted move.

With clashes, a run is refused (exit 3) and nothing moves, unless
`--on-conflict` says what to do:

- `skip` (tidy, publish, archive) moves the rest and leaves each clashing
  file where it is. Tidy works on whole photos and videos
  ([what a photo is](BIG_PICTURE.md#what-a-photo-is)): if one of its files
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

### Runs, progress and Ctrl+C

Only one changing command runs at a time, across processes: a second one
is refused as `busy` (exit 3).

While files move, progress is shown on stderr when stderr is a terminal,
and nowhere otherwise; stdout carries only the result. The first Ctrl+C
stops between files, never in the middle of one: the result says what
moved and what was not reached, and the exit code is 130. `rename` and
`new-batch` are a single step, which Ctrl+C does not interrupt.

A move to another drive copies to a hidden `.NAME.partial-<run id>` file,
checks its size, puts it in place and only then removes the source.
Partial files left by an interrupted run are removed by the next run that
writes to that folder.

### Logs

Both kinds are in the logs folder: `.dev/logs/` in a source checkout,
`logs/` under `PHOTO_DARKROOM_MANAGER_HOME` when it is set, and otherwise
the user's log folder.

- **Run logs**, in `runs/`: one file for each tidy, publish or archive that
  moves files, named `{date}_{time}_{action}_{path}.log` after the folder's
  path in the darkroom; inside, a publish or archive run also records its
  target folder. The result prints the log's path. They are never cleaned
  up.
- **Application logs**: one file for each command, deleted after 30 days.

### JSON and exit codes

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

## Running the GUI

```bash
uv run darkroom-gui
```

It opens a window on the built page, so build the page first (below). Set the
app up on its settings screen, or with `darkroom config set`. The folder dialog
needs the window; a browser has no "Choose…" button. The
window keeps no browser profile: WebView2 gets a temporary folder, deleted on
closing. Closing it during a run asks first, in the page; closing it a second
time stops the run between two files without an answer. A start that fails (an
unwritable folder, no WebView2 Runtime) is told in a system message box, and in
the log when there is one. `PYWEBVIEW_GUI=mshtml` imitates the missing Runtime.

The window has never run on Linux: pywebview needs GTK or Qt there, and neither
is chosen yet ([TODO.md](TODO.md)). Use the server and a browser instead.

To work on the page in a normal browser, start the server without a window:

```bash
uv run python -m photo_darkroom_manager.server
```

It prints the address to open, which holds this start's key, and runs until
Ctrl+C. `#blocks` after the address shows every building block.

### The page

Its source is `src/photo_darkroom_manager/gui/page`. Run these there:

| Command | What it does |
| --- | --- |
| `npm ci` | Install the packages |
| `npm run build` | Build into `../built/`, which the server serves |
| `npm run build -- --watch` | Build again on each change; then reload |
| `npm run check` | Type check (`svelte-check`) |
| `npm test` | Tests of the plain TypeScript (Vitest) |
| `npm run types` | Write `server/types.ts` from the API's description |
| `npm run types:check` | Fail when that file is out of date |

Python is the source of the data shapes: after changing what `server/api.py`
sends, or a core value it sends, run `npm run types` and commit the file. The
pre-commit hooks run `types:check` on changes to `core/` or `server/`, and
`check` and `test` on changes to the page; all need `npm ci` done.

New shadcn-svelte blocks are added with `npx shadcn-svelte@latest add NAME`;
they land in `blocks/`.

### End-to-end tests

They drive the built page in a real browser, against a real server and core on
temporary folders. Build the page first, then from the repository root:

```bash
uv run pytest tests/end_to_end
```

They use an installed Edge, Chrome or Chromium, so nothing is downloaded; set
`DARKROOM_BROWSER` to another Playwright channel. Plain `uv run pytest` leaves
them out and needs no browser.

#### The real window, unseen

Never open the app's window to check it: it would take the focus of whoever is
working on the computer. `tests/end_to_end/hidden_window.py` starts it on a
Windows desktop that is never shown, where it renders as usual, and drives its
page over the browser engine's debugging connection. Its tests,
`tests/end_to_end/test_window.py`, open the window, leave a batch with the
mouse's back button, close it, also during a run, and start it so that it fails.
They are skipped off Windows; GitHub's end-to-end job runs them on its Windows.
There the window is shown (`DARKROOM_SHOW_WINDOW=1`), where nobody is looking:
GitHub runs everything as administrator, and then WebView2
[does not work on a hidden desktop](https://github.com/MicrosoftEdge/WebView2Feedback/issues/2005).
Never set that yourself, nor run these tests as administrator.

To look at it by hand, give it a home folder of its own (`config/`, `logs/`
and `data/`; see [above](#development-runs-are-isolated)) on throwaway
folders. It writes a light and a dark screenshot and closes the window:

```bash
uv run python -m tests.end_to_end.hidden_window --home DIR --shots SHOTS
```

Set that home up with `PHOTO_DARKROOM_MANAGER_HOME=DIR uv run darkroom config
set …`; `--width 640` takes the narrow window, and `--program PATH` starts an
installed `darkroom-gui.exe` instead of the checkout's. To click around, write a
few lines of Python that use `hidden_window`, whose `page` is a Playwright page:

```python
from pathlib import Path

from playwright.sync_api import sync_playwright

from tests.end_to_end.hidden_window import hidden_window

with sync_playwright() as playwright:
    with hidden_window(playwright, Path("DIR")) as app:
        app.page.get_by_role("button", name="Refresh").click()
        app.page.screenshot(path="tree.png")
        app.close_window()  # as the window's close button would
```

Run it from the repository root, with `python -m` or with the root on
`PYTHONPATH`.

### The package

`uv build` needs the built page and fails without it. It makes a wheel and a
source package; installing either needs no Node, as both hold the built page.
`uv sync` installs from the source and needs neither.

#### Checking an installed package

On Windows, before a release that changed what is packaged or how the window
starts. Install into scratch folders, never over your own tools, and give every
run of the installed programs a home folder: without one they use your real
settings and logs. In PowerShell, with `C:\scratch` standing for any folder
made for this:

```powershell
uv build --out-dir C:\scratch\dist
$env:UV_TOOL_DIR = "C:\scratch\tools"; $env:UV_TOOL_BIN_DIR = "C:\scratch\bin"
uv tool install --force --reinstall --python 3.13 C:\scratch\dist\photo_darkroom_manager-0.1.0-py3-none-any.whl
$env:PHOTO_DARKROOM_MANAGER_HOME = "C:\scratch\home"
```

Then, from a folder outside the checkout, use `C:\scratch\bin\darkroom.exe`
as in [Running the CLI](#running-the-cli): settings, new batch, tidy, publish,
archive. From the checkout, drive the installed window on the hidden desktop:

```powershell
uv run python -m tests.end_to_end.hidden_window --home C:\scratch\home --shots C:\scratch\shots --program C:\scratch\bin\darkroom-gui.exe
```

Worth doing by hand with `hidden_window` too: a first start with no settings,
each action, closing during a run, and that no process is left. End with
`uv tool uninstall photo-darkroom-manager`, in the same shell.

An update or removal while the window or a command is running fails and leaves
the tool broken. Installing again is not always enough, as uv refuses an
environment whose Python is gone: run `uv tool uninstall` first, then install
with `--force`.

## Releases

A release is made by GitHub when a version tag is pushed
(`.github/workflows/release.yml`). It refuses a tag that is not `v` and the
version in `pyproject.toml`, builds and proves the package as CI does
(`package.yml`), and attaches the wheel and the source package,
`photo-darkroom-manager.tar.gz`, to a new GitHub release. The install command
in [README.md](README.md) takes that source package from the newest release, so
keep its name, and don't mark a release "latest" that should not be installed.

1. On `dev`, set the version: `uv version 0.2.0` (it updates `uv.lock` too),
   and commit.
2. Merge `dev` into `main` with a pull request. Choose a merge commit, not a
   squash: after a squash Git no longer knows that `main` holds those commits,
   and the next release conflicts.
3. Tag the merge on `main` and push the tag:

   ```bash
   git fetch origin
   git tag v0.2.0 origin/main
   git push origin v0.2.0
   ```

4. When the run is green, run the install command of the README once, into
   scratch folders as above.

## Package layout and import contracts

`photo_darkroom_manager` has four subpackages: `core`, `cli`, `server` and
`gui`. Frontends use the core only through its front door,
`core/__init__.py`. [docs/architecture.md](docs/architecture.md) describes the
folders and the rules between them. `uv run lint-imports` checks the seven
contracts under `[tool.importlinter]` in `pyproject.toml`; a new folder in
`core` must be added to the layers contract.

## CI

On pushes to `main` / `dev` and on all pull requests, GitHub Actions runs
separate jobs: **Lint** (`ruff check`), **Format** (`ruff format --check`),
**Typecheck** (`ty check`), **Import contracts** (`lint-imports`),
**Test** (`pytest`), **End-to-end** (the browser tests) and **Package**,
shared with the release: **Page** (types up to date, `svelte-check`, page tests,
page and package build) and **Install without Node** (installs the wheel and the
source package and gets the page from each). That mirrors the local checks even
if someone skips hooks (`--no-verify`).

Test and End-to-end run on both Ubuntu and Windows, the latter in Chrome on
Ubuntu and in Edge on Windows. On Linux this is the only proof that a change to
files, locks, paths or the window works on Windows: open a pull request, a draft
will do, and read the Windows jobs. Each ends with the tests it skipped.

## Branches

- `main`: releases.
- `dev`: the base for all work; must stay shippable.
