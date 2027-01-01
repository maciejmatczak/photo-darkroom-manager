# Architecture

The package is a core that owns every darkroom rule, and frontends that sit
on it. This page describes the code as it is; the reasons are in
[design-analysis/](design-analysis/README.md), mostly
[08-structure.md](design-analysis/08-structure.md) (read the corrections at
its end too: they win over the earlier sketches).

## The tree

Under `src/photo_darkroom_manager/`:

| Folder | Holds |
| --- | --- |
| `cli/` | The `darkroom` / `dr` command line |
| `gui/` | The desktop window, and the page's source (`gui/page/`) |
| `server/` | The local API between the page and the core |
| `core/` | The front door, `__init__.py`: all that a frontend may import |
| `core/compose/` | The composition root, and the app log's setup |
| `core/application/` | One service per use case (tidying, publishing, ...) |
| `core/adapters/` | The ports, each implemented with one technology |
| `core/ports/` | What the core asks of the outside world, as interfaces |
| `core/domain/` | The darkroom's rules: layout, names, recipes, settings |
| `core/filesystem/` | OS facts: names, folders, same content, run lock |

Imports point down:

```text
gui  >  server  >  core  <  cli
in core:  compose > application | adapters > ports > domain > filesystem
```

## The rules

| # | Rule |
| --- | --- |
| R1 | `cli`, `server` and `gui` use only `core`'s front door |
| R2 | `core` imports no `cli`, `gui`, `server`, or UI, web or CLI library |
| R3 | `domain/` imports only `filesystem/` and the standard library |
| R4 | `ports/` imports only `domain/`, for the types in its signatures |
| R5 | `application/` never imports `adapters/` |
| R6 | `adapters/` never import `application/` or each other |
| R7 | Only `compose` imports `adapters/`; only the front door `compose` |
| R8 | Use cases never import each other: shared parts move down |
| R9 | `gui` imports `server`, never the other way round |
| R10 | `cli` imports neither `gui` nor `server` |

A layer may skip the ones below it. Type-only imports count.

```bash
uv run lint-imports
```

This checks the contracts in `pyproject.toml`, also in pre-commit and CI. A
broken contract is fixed by moving the code, not the contract. A new folder
in `core/` fails the check until it has a layer. Three things rest on review,
not on the check: R2 forbids only `webview`, `fastapi`, `starlette` and
`uvicorn` by name, R3 says nothing about outside libraries, and R4 would let
`ports/` import `filesystem/`.

## The front door

A client imports from `photo_darkroom_manager.core` and nothing deeper:

```python
from photo_darkroom_manager.core import (
    StopOrSkip,
    build_core,
    darkroom_path,
    open_setup,
)


class Watch:  # a RunWatch, written by the client
    def progress(self, done, total, current):
        print(f"{done}/{total}")

    def cancelled(self):
        return False


setup = open_setup()
state = setup.state()
if not state.ready:
    # show state.problems, then setup.store(Settings(...))
    raise SystemExit("not set up")
core = build_core(setup.current())

path = darkroom_path("2026/2026-10 Walk/Camera")
preview = core.tidying.prepare(path)
if not preview.needs_confirmation or input("Tidy? [y/N] ") == "y":
    report = core.tidying.run(
        path, preview.fingerprint, StopOrSkip.SKIP, Watch()
    )
```

**The one rule for clients:** ask the user when a preview's
`needs_confirmation` says so, unless the user said yes in advance (a `--yes`
flag); never decide alone that no question is needed.

A client may type a folder in any letter case: each use case first spells the
path as on disk (`Darkroom.spelled_as_on_disk`), and previews, reports and
`core.opening`'s answers carry that spelling. Show those, not the typed one.

`core.overview` reads the darkroom as a `FolderView` tree, and a report's
`changed` names the folders to read again. `core.whereabouts` says which batches
the showroom and archive hold; it is a question of its own, so a slow or missing
drive never holds up the tree. `core.opening` opens a folder, an album, or the
archive folder of a batch or a folder in it, in another program. None of these
has a preview. `core.run_status` says whether a changing run is going on, in
this process or another, and since when; asking changes nothing.

`core.opening` also opens one side of a publish clash, named by the device's
folder and the file's name, never by a full path. The system's "open" would run
a program or a script, so only photos and videos are opened; any other file is
shown in its folder. `open_setup()` works before there are settings.

## Composition root

`core/compose/__init__.py` is the one place that knows every concrete class.

`core/compose/app_folders.py` alone decides where the settings, logs and data
folders are when a client passes none: under `PHOTO_DARKROOM_MANAGER_HOME`,
else under `.dev/` in a source checkout, else the user's folders.

- `open_setup(config_dir=None, data_dir=None)` builds `SettingUp` on
  `YamlSettingsStore` and the run lock.
- `build_core(settings, log_dir=None, data_dir=None)` refuses settings with
  problems (`NotReady`), then builds the domain services, then the adapters,
  then the application services, and returns them as `Core`.

Each service gets only what it needs, never the whole `Settings`. The three
file-moving use cases share one transfer and one run log; every changing use
case shares one run lock. `Core` holds no state of its own: build a new one
when the settings change.

The transfer is `BuiltinTransfer`. An rclone transfer is planned (see
[TODO.md](../TODO.md)); until then, `transfer: rclone` is a settings
problem, and `SettingUp.store` refuses it (`SettingUnavailable`).

## Settings

`SettingUp` serves two kinds of client. One has whole settings (`current`,
`store`); the other edits them as texts (`to_edit`, `check_texts`, `look`,
`save_texts`), so one bad value never hides the others.

- **The devices decide what is worked on.** `Darkroom` is given their names, and
  only it says whether a folder in a batch is a device's or a project folder
  (`kind_of`); every use case asks it. So a list that cannot be read is a
  problem that stops the core, not a warning.
- **A new device from a new batch** joins the list. The use case only reports it
  (`joins_settings`), as it knows no settings; the frontend then calls
  `SettingUp.add_devices`, and the server renews its core.
- **Saving takes the run lock**: it is refused during a run, and no run starts
  during a save. This holds for `config set` too.
- **Checking never touches the showroom or archive**: on Windows, one look at a
  network folder that is off takes about 40 s. Loading does not either. A link
  from an area into the darkroom is found by `look`, and again before publish
  and archive. An area written as another name for the same drive, such as
  `\\localhost\C$`, is not recognised.
- **The file is replaced in one step**, so it is the old one or the new one. A
  file that cannot be read is copied aside before it is replaced.

## How a changing use case works

Tidying, publishing, archiving, renaming and starting a batch are two calls.

1. **`prepare`** takes the request, reads the disk, changes nothing, and
   returns a preview with a `fingerprint` and `needs_confirmation`.
2. The client asks the user if the preview says to.
3. **`run`** takes the request again and the agreed fingerprint. It takes the
   run lock, plans again under it, and does the work only if the plan still
   has that fingerprint (`PlanChanged` if not).

Nothing but the request and the fingerprint crosses from one call to the
other, so they may happen in two processes (`--confirm`).

- **The fingerprint** is a short digest of the plan
  (`domain/fingerprint.py`). It is stored nowhere.
- **The run lock** allows one changing run at a time, across processes. A
  second one is refused with `RunInProgress`. Its holder also locks
  `run.live`, which is what asking about a run looks at, so that asking never
  takes the run lock itself (`core/filesystem/run_lock.py`).
- **Clashes** are settled by the user's choice passed to `run`: stop or skip,
  and for publishing also replace. Renaming and starting a batch have none.
- **`Refusal`** is the base of every "no" the core says before changing
  anything; its message says why. Catch it once to show any of them.
  `InvalidName` also says which part of a batch's name is wrong (`part`).
  `AppFailed` and `SettingsUnreadable` are failures, not refusals.
- **Moving runs** (tidy, publish, archive) also take a `RunWatch` for
  progress and stopping between files, and leave a run log, named by the
  folder's darkroom path. The watch is told each file before it is moved, and
  once more at the end.
- **Replacing** is agreed to for one state of the showroom's file: its size
  and date are part of the publish plan, and the transfer looks at them again
  just before the swap. What is promised, and what is not, is written in
  `core/ports/file_transfer.py`.

## Where to add things

Paths are under `src/photo_darkroom_manager/`.

| Change | Where |
| --- | --- |
| A tweak to the tidy recipe | `core/domain/tidy_recipe.py` only |
| What counts as a photo, video or sidecar | `core/domain/media.py` only |
| A darkroom layout rule | `core/domain/darkroom.py` |
| A new folder kind, or what a kind allows | `core/domain/darkroom.py` (recognising it) and `core/domain/folder_view.py` (`FolderKind.allows`) |
| A new use case | `core/application/<activity>.py`, with its preview and report; then `Core` and `build_core` in `core/compose/__init__.py`, and the front door |
| A new setting | `Settings` in `core/domain/settings.py`, with its rule in `Settings.problems()`; pass it in `compose` only to the service that needs it; add its key to `cli/_app.py` |
| A new outside program or system | A port in `core/ports/` if it can be swapped or needs a test fake; `core/adapters/<technology>_<port>.py`; one line in `compose` |
| A new OS fact (a name rule) | `core/filesystem/names.py` |
| A new CLI command | `cli/_app.py`, with its output in `cli/_render.py`, through the front door only |
| A new GUI screen or building block | `gui/page/screens/`, `gui/page/blocks/` ([structure](gui/structure.md)) |
| A new request of the GUI | `server/api.py`, then `npm run types` and `gui/page/server/api.ts` |
| A value a client needs | Export it from `core/__init__.py` |

Tests mirror the folders
(`tests/core/domain/test_tidy_recipe.py`). Unit tests build a service
directly with fakes; `compose` has no hooks for them. A new transfer joins
`ADAPTERS` in `tests/core/ports/test_file_transfer.py`.

Each folder's `__init__.py` says what it owns and may import; each module's
docstring says what it knows and what it promises.
