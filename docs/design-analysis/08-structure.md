# Phase 8: Structure

Where each piece from "Phase 7 at a glance" in
[07-interfaces.md](07-interfaces.md) lives, so the structure itself shows
the boundaries. Today's package layout, and the AGENTS.md hints that
describe it, are not inputs: they describe the current code, not this
redesign.

## 8a. The layout: roles inside a core

**Options compared (design it twice):**

| | A1. Roles at the top | A2. Roles inside `core/` | B. By feature, shared below |
|---|---|---|---|
| Folders | `cli/`, `gui/`, `compose.py`, then the roles | `cli/`, `gui/`, then `core/` holding the roles and `compose.py` | One folder per use case, `shared/` below |
| Change scenarios (Phase 5) | 1 folder each for 6 of 8 | The same | The same |
| Dependency rules | One layers contract | Two short layers contracts, one forbidden (six contracts since 8d) | Features independent of each other: a contract naming all eight |
| The core's interface | Not stated anywhere | `core/__init__.py`: one front door | Not stated |
| Composition root | Beside the frontends | Inside the backend it builds | Beside the frontends |
| Drawbacks | Frontends can reach any lower layer | One more level of nesting | `shared/` grows into a second `domain/`; the `archive/` feature clashes with the archive area |

A flat layout by knowledge was dropped early: with about 30 modules, its
rules would have to list modules one by one.

**Chosen: A2.**

```
photo_darkroom_manager/
  cli/                 driving adapter: commands         ─┐ independent of
  gui/                 driving adapter: the window        ─┘ each other
  core/
    __init__.py        the front door: build_core, the application
                       services, the values they pass around
    compose/           build_core(settings), open_setup(): the
                       composition root; logging: the app log's setup
    application/       tidying, publishing, archiving, renaming,
                       starting_batch, overview, opening, setting_up
    adapters/          driven: builtin_transfer, rclone_transfer,
                       file_run_log, os_external_apps,
                       yaml_settings_store
    ports/             file_transfer, run_log, external_apps,
                       settings_store
    domain/            batch, darkroom, showroom, archive, tidy_recipe,
                       publish_recipe, media, folder_view,
                       command_template, settings, move, fingerprint,
                       runs (Phase 9: shared run vocabulary),
                       darkroom_path (8h)
    filesystem/        folders, names (safe names, the same-name rule),
                       content (same_content), run_lock (Phase 9)
```

File names as settled in 8b and 8g.

Dependency direction, read top to bottom:

```
cli | gui  >  core
core:  compose  >  application | adapters  >  ports  >  domain  >  filesystem
```

Decided:

- **Roles name the folders.** The scenario counts are equal across the
  options, because scattering was settled by the modules (Phases 5 and 7);
  so the layout is chosen by how simply it states the rules, and roles
  state them in one line.
- **A `core/` package with a narrow front door.** A layers contract lets
  a higher layer import any lower one; without a boundary, a frontend
  could import a concrete adapter. `core/__init__.py` exports what a client
  needs and nothing else, so the core's interface is written in one place:
  a deep module at the package level (Ousterhout).
- **The composition root lives inside the core.** Both clients call the
  same `build_core`, and it wires backend parts only.
- **`cli/` and `gui/` are driving adapters at the top**, not under
  `adapters/`. Driving adapters call the application; driven adapters are
  called by it (Cockburn, hexagonal architecture). They sit at different
  heights: the frontends import the core's front door, the driven adapters
  only ports and the domain. One folder would hold two layers.
- **`filesystem/` is the bottom layer, below the domain.** Phase 6 gave the
  filesystem no port: it is the medium the darkroom is made of. The
  darkroom reads folders, `Renaming` calls `folders.rename`, and
  `InternalTransfer` copies files; all three need the same OS facts (safe
  names, when two names are the same, creating and renaming folders), and
  only a layer below them all can serve them. It holds no domain
  knowledge. A port sits above the domain and points down through an
  interface; a medium sits below it and is imported directly.
- **Migration is cheaper**: `core`, `cli` and `gui` exist today, so the
  redesign moves code inside `core/` instead of also reshaping the top.

Rejected:

- **A1**, roles at the top: it has the direction (layers) but no boundary
  (a front door), and it puts the composition root next to the frontends.
  First recommended, then dropped: a `core/` wrapper was wrongly judged to
  carry no rule of its own.
- **B**, by feature: see the table.

## 8b. Naming per level

One strategy per level: **folders encode the role, files encode the
knowledge they own.**

| Folder | A file is named after | Files |
|---|---|---|
| `domain/` | The decision it owns | `batch`, `darkroom`, `showroom`, `archive`, `tidy_recipe`, `publish_recipe` (Phase 9), `media`, `folder_view`, `command_template`, `settings`, `move`, `fingerprint` (the last two added in 8g), `runs` (Phase 9), `darkroom_path` (8h) |
| `application/` | The activity: the use case's policy | `tidying`, `publishing`, `archiving`, `renaming`, `starting_batch`, `overview`, `opening`, `setting_up` |
| `ports/` | The role: the port's name | `file_transfer`, `run_log`, `external_apps`, `settings_store` |
| `adapters/` | How it works, then the port | `builtin_transfer`, `rclone_transfer`, `file_run_log`, `os_external_apps`, `yaml_settings_store` |
| `filesystem/` | The OS fact | `folders` (create, rename), `names` (safe names, the same-name rule), `content` (`same_content`), `run_lock` (Phase 9) |

Across all folders:

- **A file is the snake-case name of its main class** (`tidying.py` holds
  `Tidying`).
- **A use case's own value objects live in its file** (`TidyPreview`,
  `PublishClash`, ...).
- **A file that outgrows itself becomes a package of the same name**
  (`domain/darkroom/`), whose `__init__.py` is its interface.

Decided:

- **The tidy recipe's plan lives in the domain.** `recipe.plan(path)`
  returns a `TidyPlan` holding `TidyClash` and `LeftAlone` (7c); the recipe
  is in `domain/`, and the domain cannot import `application/`. So those
  three go in `domain/tidy_recipe.py`, as the recipe's output, and
  `Tidying` turns the plan into its preview and report. Publish and archive
  plan inside their use cases, so their plan types stay in
  `application/`. The rule: a type lives with whoever builds it. *Phase 9
  (F2): publish's plan is now built by `domain/publish_recipe.py`, so
  `PublishPlan` and `PublishClash` live there.*
- **Adapters are named how it works, then the port** (a contract by role,
  an implementation by technology):

  | Phase 7 name | Becomes | Why |
  |---|---|---|
  | `InternalTransfer` | `BuiltinTransfer` | "Internal" says nothing about how; it is the copy, check and swap built into the app |
  | `SettingsFile` | `YamlSettingsStore` | The technology (YAML, the format in use; TOML until 8g) and the port it implements |
  | "an OS adapter" | `OsExternalApps` | It had no name yet |
  | `RcloneTransfer`, `FileRunLog` | Unchanged | Already follow the pattern |

- **The insides of `cli/` and `gui/` are not designed here.** They follow
  their frameworks (commands; windows and widgets), and this design stops
  at the core's front door. Parked for when the frontends are rebuilt on
  it.

## 8c. Dependency rules, in plain words

| # | Rule |
|---|---|
| R1 | `cli` and `gui` import only `core`'s front door, never anything inside it, and never each other |
| R2 | Nothing in `core` imports `cli`, `gui`, or a UI or CLI library |
| R3 | `domain/` imports only `filesystem/` (and the standard library) |
| R4 | `ports/` imports only `domain/`, for the types in its signatures (`Move`, `Settings`, `DarkroomPath`) |
| R5 | `application/` imports `ports/`, `domain/` and `filesystem/`, never `adapters/` |
| R6 | `adapters/` import `ports/`, `domain/` and `filesystem/`, never `application/`, and never each other |
| R7 | Only `compose` imports `adapters/`; nothing inside `core` imports `compose` except the front door |
| R8 | Use cases never import each other: what two of them share goes down into `domain/` or `filesystem/` |

**The front door** (`core/__init__.py`) exports what clients pass in or
read back, and nothing else:

- `build_core(settings) -> Core` and `open_setup() -> SettingUp`; the
  application services are reached through `Core` (`core.tidying`, ...);
- the values: `DarkroomPath`, `Fingerprint` (Phase 9), `BatchDate`,
  `NameChange`, `StopOrSkip`, `StopSkipOrReplace`, every preview and
  report, `FolderView`, `FolderKind`, `Counts`, `Settings`, `SetupState`,
  `CommandTemplate`;
- the refusals, and `RunWatch`, which the client implements.
- *Completed in Phase 9 (9j)*: also `configure_logging` (from
  `compose/logging`), the types inside previews and reports (`TidyClash`,
  `PublishClash`, `ArchiveClash`, `ArchiveBlocker`, `LeftAlone`,
  `Failure`), `Action`, `TransferKind`, `Setting`, `NOT_SET_UP`, and every
  refusal listed in "Phase 7 at a glance".

The front door's docstring states one rule for clients *(Phase 9, F3)*:
ask the user when a preview's `needs_confirmation` says so, unless the
user has said yes in advance (a `--yes` flag); never decide alone that no
question is needed. It also promises that changing runs never overlap,
across processes: a second one is refused with `RunInProgress` (F7).

Not exported: the domain services, the plans, the ports other than
`RunWatch`, the adapters, `filesystem/`.

On the caller side:

```python
from photo_darkroom_manager.core import build_core, open_setup  # a client

setup = open_setup()                    # builds YamlSettingsStore inside
settings = setup.current()
state = setup.check(settings) if settings else NOT_SET_UP
core = build_core(settings) if state.ready else None
```

Decided:

- **A layer may skip the ones below it.** `Renaming` calls
  `folders.rename`, past the domain. Forbidding that would force a domain
  method whose only job is to call it: a pass-through method, a red flag
  in Ousterhout's book (an interface that hides nothing). `filesystem/` is
  the medium every layer stands on.
- **The application types against ports, never adapters** (R5), type
  hints included. A port is a `typing.Protocol`, so adapters implement it
  without inheriting and the application names only the port; the
  concrete class is chosen in `compose` alone (dependency inversion,
  Martin). Imports under `if TYPE_CHECKING:` count too: they couple all
  the same. If the application seems to need an adapter, the port is
  missing a method or a setting; widen the port.
- **Errors are part of the port.** Each adapter translates its failures
  into what the port declares (a `Failure` in `TransferResult`,
  `AppFailed`); the application never catches an adapter's exception.
- **The composition root builds every adapter**, the settings store
  included: `open_setup()` replaces the client building
  `TomlSettingsStore` itself in 7k, which broke R1.
- **Use cases never import each other** (R8). When two need the same
  check, importing one from the other is the easy drift; pushing the
  shared part down keeps each use case changeable on its own (Phase 5).
- **The rclone client stays inside `adapters/rclone_transfer`** if rclone
  is adopted, until a second user appears. A `clients/` folder for one
  file would hold nothing real.
- R1 needs an indirect-import allowance in its contract:
  `cli -> core -> compose -> adapters` is a legitimate chain. *(Corrected
  in 8d: a `protected` contract checks direct imports only, so no
  allowance is needed.)*

## 8d. Enforcement: import-linter contracts

Option names checked against the installed import-linter 2.15 source (the
version this project pins); the readthedocs pages returned 404. These
contracts apply once the layout exists; until then, today's two contracts
stay as they are.

```toml
[tool.importlinter]
root_package = "photo_darkroom_manager"
include_external_packages = true

[[tool.importlinter.contracts]]              # R1 (part), R2
name = "Frontends sit on the core; the core knows no frontend"
type = "layers"
layers = ["cli | gui", "core"]
containers = ["photo_darkroom_manager"]

[[tool.importlinter.contracts]]              # R2
name = "The core imports no UI library"
type = "forbidden"
source_modules = ["photo_darkroom_manager.core"]
forbidden_modules = ["nicegui", "webview"]

[[tool.importlinter.contracts]]              # R1: the front door
name = "Only the core reaches inside the core"
type = "protected"
protected_modules = ["photo_darkroom_manager.core.*"]
allowed_importers = ["photo_darkroom_manager.core"]

[[tool.importlinter.contracts]]              # R3-R7
name = "Inside the core, imports point down"
type = "layers"
layers = ["compose", "application | adapters", "ports", "domain",
          "filesystem"]
containers = ["photo_darkroom_manager.core"]
exhaustive = true

[[tool.importlinter.contracts]]              # R8
name = "Use cases never import each other"
type = "independence"
modules = ["photo_darkroom_manager.core.application.*"]

[[tool.importlinter.contracts]]              # R6 (part)
name = "Adapters never import each other"
type = "independence"
modules = ["photo_darkroom_manager.core.adapters.*"]
```

| Rule | Enforced by |
|---|---|
| R1 frontends use only the front door | `protected`: only `core`, as a package with its descendants, may import `core.*`. It checks direct imports, so `cli -> core -> compose` passes with no indirect-import allowance |
| R2 no UI library, no frontend in the core | The two contracts that exist today, kept |
| R3-R7 direction; application never adapters; only `compose` sees adapters | The inner layers contract: `\|` makes `application` and `adapters` independent siblings; a higher layer may skip down to any lower one (8c) |
| R6, R8 no imports among siblings | Two `independence` contracts with wildcards (`*` matches one level) |

Decided:

- **The smell test passes**: no contract lists individual modules; each
  names a folder or a wildcard, so a new use case or adapter needs no
  config change. **`exhaustive = true`** is the other half: a new folder
  inside `core/` fails the check until it is placed in a layer.
- **`protected` for the front door**, not the `forbidden` contract with
  `allow_indirect_imports` planned in 8c: it states the rule positively
  ("only the core may reach in") and checks direct imports only, so the
  legitimate chain through `compose` needs no workaround.
- **R4 is looser in config than in words**: the layers contract lets
  `ports/` import `filesystem/`. Accepted rather than adding a contract: a
  port has no reason to touch the OS, and review catches it.
- **Type-only imports count** (8c): `exclude_type_checking_imports` is off
  by default in 2.15, and stays off.
- **No CLI library to forbid**: the CLI uses `argparse` from the standard
  library.

## 8e. The composition root

`core/compose/` is the one place that knows every concrete class:
`__init__.py` holds what follows; `logging.py` sets up the app log (8g).

```python
APP = "photo-darkroom-manager"


@dataclass(frozen=True)
class Core:                              # what build_core hands a client
    tidying: Tidying
    publishing: Publishing
    archiving: Archiving
    renaming: Renaming
    starting_batch: StartingBatch
    overview: Overview
    opening: Opening


def open_setup(config_dir: Path | None = None) -> SettingUp:
    store = YamlSettingsStore(config_dir or Path(user_config_dir(APP)))
    return SettingUp(store)


def build_core(settings: Settings,
               log_dir: Path | None = None) -> Core:
    if problems := settings.problems():                 # Phase 9 (9j)
        raise NotReady(problems)
    darkroom = Darkroom(settings.darkroom)              # domain services
    showroom = Showroom(settings.showroom)
    archive = Archive(settings.archive)
    recipe = TidyRecipe(darkroom)
    publish_recipe = PublishRecipe(darkroom, showroom)  # Phase 9 (F2)

    transfer = (RcloneTransfer() if settings.transfer is TransferKind.RCLONE
                else BuiltinTransfer())                 # adapters
    run_log = FileRunLog(log_dir or Path(user_log_dir(APP)) / "runs")
    apps = OsExternalApps()
    run_lock = RunLock(Path(user_data_dir(APP)))  # Phase 9 (F7): given
                                                  # to every command
                                                  # use case

    return Core(                                        # application services
        tidying=Tidying(recipe, transfer, run_log),
        publishing=Publishing(darkroom, publish_recipe, transfer,
                              run_log),
        archiving=Archiving(darkroom, archive, transfer, run_log),
        renaming=Renaming(darkroom),
        starting_batch=StartingBatch(darkroom),
        overview=Overview(darkroom, recipe),
        opening=Opening(darkroom, apps,
                        settings.cull_command, settings.edit_command),
    )
```

| Built by | Lives as long as |
|---|---|
| `open_setup()` | The process |
| `build_core(settings)` | One version of the settings: built again after a change in the GUI, once per command in the CLI (7k) |

Decided:

- **Each service gets only what it needs**, never the whole `Settings`:
  `Opening` is given the two commands (7j corrected). A service holding
  all the settings depends on every setting, and its tests must build all
  of them. Explicit values and injected services, not a shared bag
  (Phase 7 of the method).
- **One transfer and one run log, shared** by tidying, publishing and
  archiving: they hold no per-run state (each run opens its own logger,
  7d), and the rclone choice stays one line.
- **`Core` is a frozen holder of services**, with no state of its own:
  dropping it releases everything, which the rebuild after a settings
  change relies on.
- **Where run logs go is wiring knowledge**: `user_log_dir(APP)/runs`,
  decided here, not a setting (Phase 5: where records are written is
  infrastructure). `config_dir` and `log_dir` can be overridden for tests
  or a portable install.
- **No hooks for test fakes.** Unit tests build a service directly
  (`Tidying(recipe, FakeTransfer(), FakeRunLog())`); a few integration
  tests run the real `build_core` on temporary folders. The composition
  root stays production wiring only.
- **The order reads as the architecture**: domain services, then
  adapters, then the application services that combine them. Needing a
  loop in that order would mean a dependency rule was broken.

## 8f. Maintenance guidance

**Where the guidance lives: two places.**

| Where | Holds | Reader |
|---|---|---|
| `docs/architecture.md` | One page: the tree (8a), the rules R1-R8 (8c), the front door, the composition root (8e), "where to add things"; it links to `design-analysis/` for the reasons | Anyone opening the repo |
| Each folder's `__init__.py` docstring | What the folder owns and what it may import | Whoever edits that folder |

No README or AGENTS.md per folder: a rule next to the code is where the
reader already is, and `lint-imports` enforces the import half; files per
folder would repeat it a third time and drift.

**The root AGENTS.md is rewritten from this page at the end of the
migration.** Its "Core and frontends" and "Modules and their tests"
sections describe today's layout. Its "Core services" naming hint becomes
the naming of 7a and 8b: application services after the activity, a
query after what it gives, an adapter after its technology then its port.

**A docstring for every module** states the knowledge it owns (one
sentence) and its promises (no match, errors, guarantees); it does not
narrate the code.

```python
"""The tidy recipe: what is untidy in a folder and where each file belongs.

Promises: plan() never changes the disk; a file it cannot place is left
alone with a reason, never guessed; the same folder gives the same plan.
"""                                        # domain/tidy_recipe.py
```

```python
"""FileTransfer done by the app itself: copy, check, swap in, remove.

Promises: a file never appears half-written at its target; an identical
target means an interrupted move, finished by removing the source; any
other target taken since the preview is a Failure, never an overwrite
(unless Move.replace); stops only between files (Phase 9, F4).
"""                                        # adapters/builtin_transfer.py
```

**Where to add things:**

| Change | Where |
|---|---|
| A tweak to the tidy recipe | `domain/tidy_recipe.py` only |
| A darkroom layout rule | `domain/darkroom.py` |
| A new folder kind, or what a kind allows | `domain/darkroom.py` (recognising it) and `domain/folder_view.py` (`FolderKind.allows`) |
| A new use case | `application/<activity>.py`, with its preview and report in that file; added to `Core` and `build_core`; exported from the front door |
| A new setting | `Settings` in `domain/settings.py`, with its rule in `Settings.problems()` if it has one; passed in `compose` only to the service that needs it. The YAML adapter reads and writes fields generically (9j) |
| A new outside program or system | A port in `ports/` if it can be swapped or needs a test fake; an adapter `adapters/<technology>_<port>.py`; one line in `compose` |
| A new OS fact (a name rule) | `filesystem/names.py` |
| A new CLI command or GUI view | `cli/` or `gui/`, through the front door only |
| A value a client needs | Exported from `core/__init__.py` |
| Tests | Mirror the folders (`tests/core/domain/test_tidy_recipe.py`); unit tests build services with fakes (8e) |

Decided:

- Every row names one or two places; a common change needing more would be
  change amplification, the first thing Phase 9 checks.
- A module's promises are its interface spec: "never guesses", "never
  half-written", "stops only between files" are the guarantees of Phases
  2 and 7, written at the top of the module that keeps them.

## 8g. Migration path

Built from today's layout (module names, docstrings and top-level names
only): about 4,700 lines in 22 core modules; `gui/` is empty, so the CLI is
the only frontend.

**Where today's code goes:**

| Today | Target |
|---|---|
| `engine.py` (config, a scanned tree held in memory, jobs, actions) | Wiring to `compose`; each action to its `application/` service; the tree to `Overview` and `FolderView`; the held state dropped (7i) |
| `jobs.py` (worker thread, progress, cancel, job log) | Progress and cancel to `RunWatch` (7d); the job log to `FileRunLog`; the thread to the client |
| `actions/tidy`, `publish`, `archive`, `rename`, `new_batch` | `application/tidying`, `publishing`, `archiving`, `renaming`, `starting_batch` |
| `actions/apps.py` | `application/opening`, `domain/command_template`, `adapters/os_external_apps` |
| `actions/_moves.py`, `file_utils.py` | `adapters/builtin_transfer` (safe moves, re-check, prune); the merge preview to archive's blockers |
| `actions/_base.py` (`ActionPlan`, `Question`, answers, fingerprint) | Typed previews and choices replace generic questions and answers; `fingerprint` to `domain/` |
| `library/layout.py` | `domain/batch` (name format), `domain/darkroom` (folder kinds, recognition); device-name safety to `filesystem/names` |
| `library/media.py` | Classification to `domain/media`; `collect_files_to_tidy`, `is_untidy` to `domain/tidy_recipe` |
| `library/tree.py`, `_scan.py` | `domain/folder_view` (`FolderView`, `Counts`, `FolderKind.allows`); the scan to `Darkroom` |
| `library/_resolve.py` | `Darkroom` (`DarkroomPath`, `on_disk`); case-insensitive names to `filesystem/names` |
| `paths.translate_path` | `Showroom.path_for`, `Archive.path_for` |
| `user_config.py` | `domain/settings`, `application/setting_up`, `adapters/yaml_settings_store` |
| `logging_config.py` | `compose/logging.py` |

Decided, from reading the code:

- **The settings stay YAML**: today's file is YAML, and 7k's TOML was
  chosen without checking. The adapter is `YamlSettingsStore`; no user's
  config needs converting, and a later change of format is one adapter.
- **Two domain files added to 8b's list**: `domain/media` (photo and video
  classification, shared by see, tidy and cull, apart from the recipe) and
  `domain/fingerprint` ("the plan is honoured", domain in Phase 5). Both
  sit below the use cases, which may not share code among themselves (R8).
- **`compose` becomes a small package**: `compose/__init__.py` with
  `build_core` and `open_setup`, and `compose/logging.py` with the app log's
  setup (file sink, retention), exported through the front door. The level
  is the client's (7k); the shared setup is wiring.
- **The worker thread leaves the core.** `run` is a plain blocking call
  that takes a `RunWatch`; the CLI calls it directly, the GUI runs it on
  its own thread. The job slot (`JobSlot`, `JobBusyError`) goes away.

**The order: grow the new core beside the old one, bottom layer first.**
After each step the old modules delegate to the new ones, so the CLI keeps
working. Tests marked `contract` ("user-visible behaviour the core
redesign must keep") are the gate after every step.

| Step | Move | Why at this point |
|---|---|---|
| M1 | `filesystem/`: `names`, `folders` | No dependencies; everything above stands on it |
| M2 | `domain/`, biggest leaks first: `tidy_recipe` (today across `media.py` and `tidy.py`, scenario 2), then `showroom` and `archive` (today one shared function, scenarios 1 and 4), then the rest | Where Phase 5 found the most scattering |
| M3 | `ports/` and `adapters/`: transfer, run log, external apps, settings store; the transfer contract suite, which `BuiltinTransfer` passes *(Phase 9)* | Use cases need them before they move |
| M4 | `application/`, one use case per step: tidying first (the reference shape), then publish, archive, rename, new batch, opening, overview, set up; each `Engine` method then delegates | Small, reversible steps |
| M5 | `compose/` and the front door; the CLI switches from `Engine` to `Core`; the thread moves to the client | Once every service exists |
| M6 | Delete `engine.py`, `jobs.py`, `actions/`, `library/`, `file_utils.py`, `paths.py`, `user_config.py`; turn on the six contracts (8d) | `lint-imports` passing all six is done |
| M7 | Write `docs/architecture.md`; rewrite AGENTS.md (8f) | They describe the finished layout |
| M8 | `adapters/rclone_transfer.py`, passing the transfer contract suite written in M3 *(Phase 9)* | The first feature on the new core; the redesign stays a pure refactor |

- **Each step is its own PR against `dev-core-split`.** Fixes landing on
  `dev` meanwhile touch the old modules; while they delegate, it is
  visible where each fix must be ported (the AGENTS.md porting rule).
- The approach is the strangler fig: the new code grows inside the old
  until the old shell can be removed, so the branch is never broken for
  long and keeps merging `dev`.

## 8h. Corrections from the migration (M2)

The M2 session, building `core/domain/`, reported eight places where the
design was wrong or unclear. Decided:

| # | Found | Decided |
|---|---|---|
| 1 | `InvalidName` cannot live in `darkroom` (9j): `Batch` raises it, and `darkroom` imports `batch` | Defined in `domain/batch`; `darkroom` re-exports it |
| 2 | `folder_view` needs `DarkroomPath` and `darkroom` needs `FolderKind`: an import cycle | `DarkroomPath` moves to its own module, `domain/darkroom_path`, imported by both. Not a type-only import: those count (8c) |
| 3 | No kind for the darkroom root; nothing said what an unrecognised folder allows | `FolderKind.DARKROOM` added; an unrecognised folder allows open only (walkthrough 2: "at least open") |
| 4 | A year folder that disagrees with its batch's date | `Darkroom.folder_at` refuses it: walkthrough 2's rule that a folder breaking the layout is unrecognised. A behaviour change, visible once M4 moves the use cases |
| 5 | A tidy bug, also on `dev`: a video's sidecar goes to `PHOTOS`, and inside `PHOTOS` to `PHOTOS/PHOTOS` | Fixed on `dev` first (AGENTS.md), then merged forward. The new recipe picks the target from the whole file group |
| 6 | Mapping a showroom or archive path back to the darkroom has no home | Left in the old code: no walkthrough needs it; decided if a use case ever does |
| 7 | `PublishPlan` lacks the "already there" group of 9e | `PublishPlan` and `ArchivePlan` gain `already_there: list[Move]` (7e, 7f) |
| 8 | Which path `Failure.file` holds | Two types: the transfer reports full paths in `TransferFailure` (`ports/file_transfer`); reports carry `Failure` with a `DarkroomPath` (9j #5) (7d) |

**One more addition: a `Refusal` base class.** Errors live with the rule
that raises them (`InvalidName` in `batch`, row 1), grouped by knowledge,
not by kind: a `domain/errors.py` would collect unrelated rules, become a
dependency of every module, and separate each error from its rule. What
clients need in common is to catch "any refusal" once:

```python
class Refusal(Exception):                 # domain/refusal.py: a leaf
    """The core refused before changing anything; the message says why."""


try:                                      # a client
    preview = core.starting_batch.prepare(device, date, title)
except Refusal as refusal:
    show(refusal)
```

- Every refusal inherits it: `NotABatch`, `NameTaken`, `InvalidName`,
  `PlanChanged`, `AreasOverlap`, `AreaUnreachable`, `NotReady`,
  `TemplateBroken`, and in the application `NotConfigured` and
  `NoImageFound`. `AppFailed` does not: it is a failure while starting a
  program, not a refusal before a change.
- **`RunInProgress` moves up to the domain.** The filesystem sits below the
  domain and cannot inherit `Refusal`, so `filesystem/run_lock` raises an OS
  fact, `LockHeld`; `domain/runs` offers `exclusive(lock, action)`, which
  turns it into `RunInProgress(Refusal)`, and every command use case runs
  inside it. One translation in one place, not five.
- The front door exports `Refusal`; clients may still catch a specific
  refusal when they handle it differently.

Asking a migration session to report gaps instead of fixing them quietly
kept the documents authoritative: import cycles (1, 2) only show once the
modules exist, and paper design cannot catch them.

## 8i. Corrections from the migration (M3)

The M3 session, building `core/ports/` and `core/adapters/`, reported six
gaps. Decided:

| # | Found | Decided |
|---|---|---|
| 1 | `SettingsStore.load()` could not report a file that exists but is broken, or a missing required setting | `SettingsUnreadable(problems)` on the port, keyed by setting or `file`; `SettingUp` reports it (M4) |
| 2 | `RunLogger` was never defined | A small value in `ports/run_log`: a logger with `info` and `warning`, and its `path`; structlog stays out of the ports |
| 3 | What "verify" checks after a copy | The size, as today: a hash would re-read every file from the NAS. `same_content` still hashes, only to detect an identical target (9e) |
| 4 | `RunWatch.progress(done, total)` has no current file, so the CLI would lose the name it shows today | `progress(done, total, current: Path \| None)` (7d) |
| 5 | Where the CLI keeps `log_level` after the migration | Decided in M5, when the CLI moves; until then the settings store keeps keys it does not own |
| 6 | 7k says `TransferKind.INTERNAL` | `TransferKind.BUILTIN`, matching `BuiltinTransfer` (8b) |

## 8j. Corrections from the migration (M4)

| # | Found | Decided |
|---|---|---|
| 1 | 7j's token `first_image`; the code and template contract use `first_image_in_folder` | `first_image_in_folder` |
| 2 | 7j looks for the first image in the folder, then its `PHOTOS`; today's contract test refuses a folder with images only in `PHOTOS/` | **The design holds**: look in the folder, then its `PHOTOS` (the user's decision). The contract test changes in M5 |
| 3 | `Overview.actions` needs to know whether culling and editing are set; R8 stops it importing `Opening` | `Overview(darkroom, recipe, culling=..., editing=...)`, given by `compose` |
| 4 | `Overview.darkroom()` clashes with a `self.darkroom` attribute | The attribute is private |
| 5 | `Overview.folder()` on a missing folder | `NoSuchFolder(Refusal)`, added to the refusals |
| 6 | Untidy marks | Buckets can show as untidy too (`TidyRecipe.is_untidy`); the old scan marked only batches and subfolders |
| 7 | `SettingUp` reports `SettingsUnreadable` (8i) but had no call for it | `SettingUp.state()`: `NOT_SET_UP`, an unreadable store's problems, or `check` |
| 8 | The type of `Setting` | `str`, so the store and `Settings.problems()` stay generic |
| 9 | A command with bad quoting | The adapter raises `AppFailed`; the old `actions/apps.py` maps it to a refusal until M5 |

`overview` and `setting_up` are not yet behind `Engine`: they move with the
stateful tree and the config handling in M5.

## 8k. Corrections from the migration (M5)

The M5 session built `core/compose/`, the front door and the CLI on `Core`.
It settled 8i #5 and reported eight deviations; all are accepted as the
design:

| # | Found | Decided |
|---|---|---|
| — | 8i #5: where `log_level` lives | A client preference: the CLI takes `--log-level` for the log file, beside `-v`/`-vv` for stderr. `config get log_level` is an unknown key; an old `log_level:` line is kept and ignored |
| 1 | The front door exports more than the 8c/9j list | Also `Core`, `SettingUp`, `SettingsUnreadable`, `darkroom_path` and `DARKROOM`: a client needs them to build, set up and type its calls |
| 2 | Where `RunLock` keeps its lock file | `build_core(..., data_dir)`; `configure_logging`'s `logs_dir` is optional |
| 3 | What `--config` names | The settings folder, not the file; the `PHOTO_DARKROOM_MANAGER_CONFIG_PATH` override is gone from the CLI |
| 4 | The front door has no call from a typed path to a `DarkroomPath` | The CLI reads typed paths lexically against `Settings.darkroom`; the old "spell each part as on disk" step is gone. Revisit if case differences on disk cause refusals |
| 5 | `SettingUp` stores a whole `Settings` | The first `config set` gives all three areas together |
| 6 | 9d's always-two-calls on a folder with nothing to do | Tidying a tidy folder reports "ok, 0 moved" instead of a "nothing to do" plan; `open`, `cull` and `edit` take neither `--apply` nor `--confirm` |
| 7 | Acting on the wrong kind of folder | The use case's refusal: exit 3, kind `refused` (was `not_allowed`) |
| 8 | Rename and new batch wrote a job log | They no longer do: only runs that move files keep a run log (7d) |

The CLI's flags: `--yes` is the user's own yes (`--apply` stays as an
alias), and `--confirm FINGERPRINT` runs a plan prepared in an earlier
process (9b). After M5 nothing outside the core used `Engine`, `jobs.py`
or `actions/`; `DEV.md` still describes the old CLI and is rewritten in M7.

## 8l. Corrections from the migration (M6)

The M6 session deleted the old modules (`engine`, `jobs`, `actions/`,
`library/`, `paths`, `file_utils`, `user_config`) and switched on the six
contracts of 8d, unchanged; all six hold. Before deleting, it checked each
old test against the new suites, and found two guards the new use cases had
lost:

| # | Found | Decided |
|---|---|---|
| 1 | Lost guard: tidy, archive, publish and open on a missing folder or a file (tidy said "cannot be read", archive raised `FileNotFoundError`, publish previewed an empty batch) | They refuse with `NoSuchFolder` (7 at a glance, refusals) |
| 2 | Lost guard: starting a batch under a link that leads out of the darkroom | A new refusal, `LinkedOutside`, on both `prepare` and `run` |
| 3 | `NoSuchFolder` lived in `application/overview`; R8 stops other use cases importing it | It moves to `domain/darkroom`. The front door also exports `NoSuchFolder` and `LinkedOutside` |
| 4 | Renaming a missing batch raises `NotABatch("no such folder")`, unlike the other use cases | `NoSuchFolder`, like the other use cases (the user's decision); `NotABatch` now means only a folder that is not a batch |
| 5 | `ArchivePreview.needs_confirmation` ignores clashes when nothing would move; publish counts them | **Intended** (the user's decision): an archive never replaces a clash, so a run with clashes alone changes nothing and needs no yes; publish can replace clashes, so it asks (9d) |
| 6 | Wording left by the old code | `InvalidName` is no longer a `ValueError`; log cleanup speaks of run logs, not job logs |

The test count fell from 943 to 524: about 460 tests of the old modules
went, each mapped to the new suite that covers it, and about 40 were added.
`test_batch_workflow` became `tests/core/test_workflows.py`, through `Core`.
The unused `nicegui` and `pywebview` dependencies are dropped (the user's
decision). The empty `gui/` package stays, with the contracts that name
it, as the place for a future frontend over `Core`.

## 8m. Corrections from the migration (M7)

M7 wrote `docs/architecture.md`, which describes the code as it is and wins
over the sketches above. After it, development runs were isolated from the
user's folders.

| # | Found | Decided |
|---|---|---|
| 1 | A run from the repo read the user's real settings and wrote to their real logs and run lock; `--config` redirects only the settings | `compose/app_folders` alone decides the three folders: an explicit argument, then `PHOTO_DARKROOM_MANAGER_HOME`, then `.dev/` in a source checkout, then the user's folders. Automatic (the user's decision): a variable someone must remember guarantees nothing |
| 2 | The run lock lives in the data folder | "Changing runs never overlap" holds for processes that share a data folder; a development run and an installed one do not |
| 3 | 8c's caller example starts with `setup.current()`, which raises on a broken settings file | `setup.state()` first (8j #7) |
| 4 | 8e's wiring sketch lacks `darkroom`, `run_lock` and, for `Publishing`, `showroom` | The code holds |
| 5 | 8f: a new setting touches `Settings` and `compose` | Also `cli/_app.py`, which lists and parses the keys |
| 6 | The contracts enforce R2 only for `nicegui` and `webview`, and R3 not for outside libraries | These parts rest on review |

## 8n. Corrections before M8

Four bugs found while rewriting `DEV.md` and by M7, and one found while
fixing them.

| # | Found | Decided |
|---|---|---|
| 1 | A path typed in another letter case was used as typed, so publishing `phone/...` created `phone` in the showroom (8k #4) | Every use case first spells the path as on disk: `Darkroom.spelled_as_on_disk`. `Opening`'s methods return that path, for the client to show |
| 2 | On a case-sensitive system a bare name read from the current folder still needs the case on disk | Accepted: `./name` and `id:` work |
| 3 | Publish and archive run logs were named after the target's full path, cut before the batch | Named by the darkroom path, like tidy; the target is in the log's first line. The path part is still cut at 60 characters |
| 4 | A run refused for clashes did not say which files clash (8l #5) | The CLI lists them, and what blocks an archive |
| 5 | `transfer: rclone` was accepted before its adapter exists | `Settings.unavailable()` is part of `problems()`, and `SettingUp.store` refuses it with a new refusal, `SettingUnavailable`. M8 removes the check, and the refusal if nothing else uses it |
| 6 | A folder stored as `publish` was published from on Windows, but tidied as an ordinary subfolder | `PUBLISH`, `PHOTOS` and `VIDEOS` count in any letter case (the user's decision), and an existing one is used as it is spelled |

## 8o. Corrections from the GUI build (B1)

The GUI's Tidy button shows how many files wait, so a yes or no is no longer
enough. `TidyRecipe.is_untidy(path)` is now `untidy_files_in(path)`, a number,
and `FolderView` holds `untidy_here` and `untidy_total` in place of `untidy`
and `needs_attention`. These replace the sketches in 7 and above.

## 8p. One meaning of "photo"

The core told files apart one by one: raw files counted as other files and
tidy ignored them, and an extension began at the first dot, so a name with
dots was counted but never tidied. The user set one definition for the whole
app ([BIG_PICTURE.md](../../BIG_PICTURE.md)). These replace the sketches
above.

| # | Was | Now |
|---|---|---|
| 1 | Extensions checked where needed | `domain/media` alone groups a folder's files into photos, videos and other files; counts and tidy ask it |
| 2 | `Counts(photos, videos, other)`, all files | `photos`, `videos` and `sidecars` name things, `other` the rest, `files` every file |
| 3 | `PUBLISH` added to the totals | It adds nothing above itself |
| 4 | `untidy_files_in`, files | `untidy_media_in`, photos and videos |
| 5 | Tidy planned, clashed and reported by file | By photo and video; `TidyClash` holds all its files and the taken targets (`TakenTarget`) |
| 6 | A photo and a video with one name were left alone | Each goes to its bucket |
| 7 | A failed file never stopped the others (port) | Except a move that `needs` it (`Move.needs`): tidy's image files wait for their sidecars, so a sidecar is never left behind alone |
