# Architecture

A core that owns every darkroom rule, and frontends that sit on it. Which
module owns which rule is in [knowledge.md](knowledge.md).

## The tree

Under `src/photo_darkroom_manager/`:

| Folder | Holds |
| --- | --- |
| `cli/` | The `darkroom` / `dr` command line |
| `gui/` | The desktop window, and the page's source (`gui/page/`) |
| `server/` | The local API between the page and the core |
| `core/` | The front door, `__init__.py`: all that a frontend may import |
| `core/compose/` | The composition root, and the app log's setup |
| `core/application/` | One service per use case, the known darkroom, the jobs |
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
| R8 | Use cases never import each other: what two share moves down |
| R9 | `gui` imports `server`, never the other way round |
| R10 | `cli` imports neither `gui` nor `server` |

A layer may skip the ones below it. Type-only imports count.

```bash
uv run lint-imports
```

This checks the seven contracts in `pyproject.toml`, also in pre-commit and CI.
A broken contract is fixed by moving the code, not the contract. A new folder
in `core/` fails the check until it has a layer. Three things rest on review,
not on the check: R2 forbids only `webview`, `fastapi`, `starlette` and
`uvicorn` by name, R3 says nothing about outside libraries, and R4 would let
`ports/` import `filesystem/`.

### Why this shape

- **Folders are roles, files are knowledge.** A role (`domain`, `ports`) says
  what a file may import, so the rules fit in one line each. Grouping by feature
  would need a shared folder that grows into a second domain.
- **The front door** keeps frontends from reaching an adapter. Layers alone
  allow every import downwards.
- **`filesystem/` is below the domain**, as the darkroom is made of folders. It
  holds facts about systems and nothing about photos.
- **Use cases share nothing directly.** When two need the same rule, it moves
  down; importing one from the other would tie their changes together.
- **Type-only imports count**, because they tie modules together all the same.

## Core or frontend

The core is everything the app knows and does. A frontend (`cli`,
`server`, `gui`) only translates: what the user asks into a call, and the answer
into text, JSON or a screen.

Ask these of each piece of code. One yes puts it in the core:

| # | Question | Example |
| --- | --- | --- |
| E1 | Would a second frontend have to do the same to be right? | Storing the devices of a new batch |
| E2 | Does it decide what a folder, name or count means? | How many files wait to be published |
| E3 | Does it say what must happen before, after or never together with something else? | Reading again what a run changed |
| E4 | Does it remember something about the darkroom, the settings or a run? | The tree, a run's progress |
| E5 | Would it be needed with no window, web or terminal at all? | Following and stopping a run |

It belongs in a frontend only if every answer is no, and it is one of these:

| Frontend | Its own |
| --- | --- |
| `server` | Requests, JSON, events, the access key |
| `gui` | The window and its dialogs, screens, words; what is open, searched for and in which order |
| `cli` | Arguments, typed targets, text output, exit codes |

- **Two frontends with the same step is a fault**, however small: the step moves
  into the core.
- **Remembering and doing are apart.** Use cases remember nothing between calls;
  what lasts longer has a place of its own in the core.
- **Needed by one frontend only is no reason** to keep it there. The questions
  count, not who asks today.

The code does not follow this everywhere yet: the
[plan of one long-lived core](../plans/long-lived-core.md) lists where, and the
way there.

## The front door

A client imports from `photo_darkroom_manager.core` and nothing deeper. A
program opens one `Core`, set up or not, and keeps it as long as it runs. It is
the only way to the use cases, and holds all that is remembered: which settings
hold now, the darkroom as known, and the jobs.

```python
from photo_darkroom_manager.core import OnClash, Tidy, darkroom_path, open_core

core = open_core()
state = core.settings.state()
if not state.ready:
    # show state.problems, then core.settings.store(Settings(...))
    raise SystemExit("not set up")

change = Tidy(darkroom_path("2026/2026-10 Walk/Camera"))
preview = core.preview(change)
if not preview.needs_confirmation or input("Tidy? [y/N] ") == "y":
    job = core.start_job(change, preview.fingerprint, OnClash.SKIP)
    job = core.jobs.wait(job.id)  # job.report, or job.error
core.close()
```

A client that shows the darkroom once reads it with `core.darkroom.read()` and
waits. One that stays open asks `core.darkroom.known()`, which never waits,
has it read again with `core.darkroom.refresh()`, and sees by `version` that it
or the settings changed.

**The one rule for clients:** ask the user when a preview's
`needs_confirmation` says so, unless the user said yes in advance (a `--yes`
flag); never decide alone that no question is needed.

A client may type a folder in any letter case: each use case first spells the
path as on disk (`Darkroom.spelled_as_on_disk`), and previews, reports and
`core.open`'s answers carry that spelling. Show those, not the typed one.

The use cases are listed in [their own documents](README.md#use-cases), and how
a change is planned and carried out is in
[changing-files.md](changing-files.md).

## Composition root

`core/compose/` is the one place that knows every concrete class.

- `__init__.py` holds `Core` and `open_core`. Opening builds only what needs no
  settings, so it works before set up, reads nothing and makes nothing on disk.
- `services.py` builds the rest for one version of the settings: it refuses
  settings with problems (`NotReady`), then builds the domain services, the
  adapters and the application services. Each time one is needed, it asks the
  store [which settings hold](use-cases/set-up.md#choices-and-why).
- `app_folders.py` alone decides where the settings, logs and data folders are
  when a client passes none: under `PHOTO_DARKROOM_MANAGER_HOME`, else under
  `.dev/` in a source checkout, else the user's folders.

Which use case plans which change is decided in `services.py` and nowhere else.
Each service gets only what it needs, never the whole `Settings`, so a test
builds only that. The three file-moving use cases share one transfer and one
run log.

## Ports and the filesystem

A port is an interface for something outside that the core uses. It is a
`typing.Protocol`, so an adapter does not inherit from it, and its errors are
part of it: an adapter turns its own failures into the port's.

| Port | Adapter | Why it is a port |
| --- | --- | --- |
| `file_transfer` | `BuiltinTransfer` | Crashes and taken files are easy to play with a fake; [rclone](change-scenarios.md#6-rclone) may come |
| `external_apps` | `OsExternalApps` | Tests never start real programs; systems differ |
| `settings_store` | `YamlSettingsStore` | Keeps the file's format out of the core |
| `run_log` | `FileRunLog` | Keeps where and how logs are written out of the core |

The last two would do without a port. They have one so that use cases import no
adapter.

**The filesystem has no port.** Reading folders is what the domain is about,
there is nothing to swap, and tests use real temporary folders. Each area has no
port either, or a move between two areas would belong to neither.

## Names

| In | A file is named after | Example |
| --- | --- | --- |
| `domain/` | The decision it owns | `tidy_recipe` |
| `application/` | The activity, or for a query what it gives | `tidying`, `overview` |
| `ports/` | The role | `file_transfer` |
| `adapters/` | The technology, then the port | `builtin_transfer` |
| `filesystem/` | The fact about the system | `names` |

- A file is named after its main class: `tidying.py` holds `Tidying`. A suffix
  such as `Service` would tell nothing apart.
- A type lives with whoever builds it: a use case's preview and report in its
  module, a recipe's plan with the recipe.
- `x_at(path)` recognises what is at a path; `path_for(x)` says where it goes.
- A file that outgrows itself becomes a folder of the same name, whose
  `__init__.py` is its interface.

## Where to add things

Paths are under `src/photo_darkroom_manager/`.

| Change | Where |
| --- | --- |
| A tweak to the tidy recipe | `core/domain/tidy_recipe.py` only |
| What counts as a photo, video or sidecar | `core/domain/media.py` only |
| A darkroom layout rule | `core/domain/darkroom.py` |
| A new folder kind, or what a kind allows | `core/domain/darkroom.py` (recognising it) and `core/domain/folder_view.py` (`FolderKind.allows`) |
| A new change | The value in `core/domain/changes.py`; `core/application/<activity>.py` with `plan`, its preview and report; its case in `core/compose/services.py`; the front door |
| A new query | `core/application/<name>.py`; then `core/compose/services.py` and `Core`, and the front door |
| A new setting | `Settings` in `core/domain/settings.py`, with its rule in `Settings.problems()`; pass it in `compose` only to the service that needs it; add its key to `cli/_app.py` |
| A new outside program or system | A port in `core/ports/` if it can be swapped or needs a test fake; `core/adapters/<technology>_<port>.py`; one line in `compose` |
| A new OS fact (a name rule) | `core/filesystem/names.py` |
| A new CLI command | `cli/_app.py`, with its output in `cli/_render.py`, through the front door only |
| A new GUI screen or building block | `gui/page/screens/`, `gui/page/blocks/` ([structure](gui/structure.md)) |
| A new request of the GUI | `server/api.py`, then `npm run types` and `gui/page/server/api.ts` |
| Something only the window can do | `gui/bridge.py` and `gui/page/server/window.ts` |
| A value a client needs | Export it from `core/__init__.py` |

Tests mirror the folders
(`tests/core/domain/test_tidy_recipe.py`). Unit tests build a service
directly with fakes, as `compose` has no hooks for them; others run the real
`open_core` on temporary folders. A new transfer joins `ADAPTERS` in
`tests/core/ports/test_file_transfer.py`.

Each folder's `__init__.py` says what it owns and may import; each module's
docstring says what it knows and what it promises.
