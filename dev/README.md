# Development

| Document | Holds |
| --- | --- |
| This page | Setup, daily work, running the app, CI, branches |
| [testing.md](testing.md) | The end-to-end tests, and the real window unseen |
| [releases.md](releases.md) | Checking an installed package, making a release |
| [todo.md](todo.md) | The one list of open work |
| [design/](design/README.md) | How the app is designed, and why |
| [plans/](plans/) | Ideas not built yet; each is deleted once built |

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

## Running the CLI

`uv sync` installs `darkroom` (short name `dr`) with the project. Run it as
`uv run darkroom` from the repository, or as `.venv/Scripts/darkroom`
(Windows) or `.venv/bin/darkroom` from anywhere, for example inside the
darkroom. [The command line](../docs/command-line.md) describes its commands.

```bash
uv run darkroom --help
uv run darkroom config set darkroom D:/scratch/darkroom \
  showroom D:/scratch/showroom archive D:/scratch/archive
uv run darkroom status
```

The darkroom must exist; to publish or archive, so must the other two. Use
throwaway folders: see below.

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

Only an installed version ([Installing](../docs/install.md)) uses your user
folders. The run lock is kept in `data/`, so a development run and an installed
one don't exclude each other; never point a development run at real photos.

`--config DIR` changes only the settings folder: logs and the run lock stay
where they would be without it.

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
is chosen yet ([todo.md](todo.md)). Use the server and a browser instead.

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
