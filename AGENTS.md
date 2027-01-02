# Agent Instructions

## Keeping this file current

Every session reads this file as instructions, so a stale line misleads.
When a change makes something here untrue (a folder, a rule, a command, a
branch policy), fix it in the same piece of work. Keep it short: link to
the document that holds the details instead of repeating them.

## Where documents go

| Folder | Holds |
|---|---|
| `docs/` | Documentation for the people who use the app, and nothing else |
| `dev/` | Everything about developing it: [setup, CI](dev/README.md), tests, releases |
| `dev/design/` | How the app is designed, and why; kept true for good |
| `dev/plans/` | Ideas not built yet |

- A change the user can see also updates `docs/`; the CLI's behaviour is in
  [docs/command-line.md](docs/command-line.md).
- A change to a rule, a use case or the structure updates its document in
  `dev/design/` in the same piece of work. Its
  [README](dev/design/README.md) says which document owns what, and how to
  edit them.
- Plans, roadmaps, mockups and reports are temporary. When the work is done,
  move what lasts to `dev/design/` and delete the rest.
- In the root, only `README.md`, this file and the license.

## Writing Markdown

Wrap all generated markdown files at 80 columns.

## Committing

Never commit automatically. When a coherent unit of work is done and verified,
propose a commit (scope and message) and wait for the user to approve it.
Messages follow Conventional Commits; a hook checks them.

## How we work

Design and answers:

- Architecture before technology. One decision at a time, each with a
  recommendation and plain words.
- Small tables for comparisons, a drawn diagram only for a complex flow, never
  ASCII diagrams. Mockups and other visual work are shown as artifacts.
- Before proposing design alternatives, say whether the code was read: it
  pulls every idea towards what exists. Offer a fresh context without it.

Building something that takes several steps:

- One session coordinates: it designs, writes the brief, checks the result
  and merges. Each build step runs in a session of its own, on a cheaper
  model (Sonnet 5.6, medium effort), in its own worktree cut from the working
  branch. Its brief is complete, as it knows no conversation.
- That session commits on its own branch. The coordinator reviews, merges
  locally (fast-forward when possible) and runs all checks. No pull request
  for such a step.
- The coordinator tries to break each step in the real app before calling it
  done: stop it, kill it, lock a file, use thousands of files, and compare all
  file contents before and after. Twice this found what the tests did not.

Limits:

- Never touch real photos, nor the user's real settings, logs or data.
- Create files only in the worktree and the session's scratch folder; anywhere
  else, ask first.
- The user's own drives and photo programs are a private setup and not part of
  the plan. Starting a program stays generic: a command with placeholders,
  with nothing in the code about any particular program.

## Checks

Before calling work done, run:

```bash
uv run pytest
uv run pre-commit run --all-files
```

The second runs Ruff, ty and the import contracts (`lint-imports`).

For a change to the page, also run its build (the hooks run its checks):

```bash
npm --prefix src/photo_darkroom_manager/gui/page run build
```

After a change to the page, the server or the window, then run the end-to-end
tests (they need the built page and Edge, Chrome or Chromium):

```bash
uv run pytest tests/end_to_end
```

Check the real window only hidden, never visibly: it takes the user's focus
([testing.md](dev/testing.md#the-real-window-unseen)).

The app never uses the real user folders during development: runs from the
repo use `.dev/` ([dev/README.md](dev/README.md#development-runs-are-isolated)).

## Architecture

`cli` and `gui` are frontends over `core`; the GUI reaches it through
`server`. Imports point down: `gui` > `server` > `core`, and `cli` > `core`.

| Folder | Holds |
|---|---|
| `gui/` | The window, and the page's Svelte source in `gui/page/` |
| `server/` | The local API the page talks to |

The GUI's design is in [dev/design/gui/](dev/design/gui/structure.md). The
page's types are generated from the API (`npm run types`, see
[dev/README.md](dev/README.md#the-page)); never edit them.

Inside `core`, from top to bottom:

| Folder | Holds |
|---|---|
| `__init__.py` | The front door: all a frontend may import |
| `compose/` | The composition root: builds and wires everything |
| `application/` | One service per use case |
| `adapters/` | One implementation of a port per technology |
| `ports/` | `Protocol`s for what the core needs from outside |
| `domain/` | Rules and values of the darkroom, showroom and archive |
| `filesystem/` | Names, folders, file content, the run lock |

- All business logic and everything remembered belongs in `core`; frontends
  only translate. Test new code against the
  [questions](dev/design/architecture.md#engine-or-frontend), and add no
  logic to `cli`, `server` or `gui`.
- Imports point down. `application` and `adapters` never import each
  other: use cases are typed against ports, and only `compose` picks an
  adapter.
- Use cases never import each other, and neither do adapters. What two use
  cases share goes down into `domain/` or `filesystem/`.
- `core` imports no frontend and no UI, web or CLI library.
- Every expected "no" is a `Refusal`, raised before anything changes.

Seven contracts in `pyproject.toml` enforce the import rules. Fix a broken
contract by moving the code, not by changing the contract.

Before changing the core, read
[architecture.md](dev/design/architecture.md): it holds the rules in full, and
where to add a use case, setting or adapter.
[knowledge.md](dev/design/knowledge.md) says which module owns which rule, and
[changing-files.md](dev/design/changing-files.md) how a changing use case works.
If code and design disagree, say so; don't quietly change either.

### Naming

- An application service is named after its activity (`Tidying`,
  `Publishing`), a query after what it gives (`Overview`), an adapter
  after its technology and then its port (`BuiltinTransfer`).
- Use the domain's words: darkroom, showroom, archive, device, batch. See
  [the idea](docs/idea.md).
- A name must make sense without the code around it, private ones too.

### Modules and their tests

Every module's docstring says what knowledge it owns and what it promises;
each folder's `__init__.py` also says what the folder may import.

Tests mirror the source: `core/domain/tidy_recipe.py` is tested in
`tests/core/domain/test_tidy_recipe.py`. Tests of whole workflows through
`Core` stay at the top of `tests/core/`. Every adapter of a port must pass
that port's shared tests in `tests/core/ports/`. Tests of the whole app, in a
browser or its real window, are in `tests/end_to_end/`; plain `uv run pytest`
leaves them out.

## Open work

[dev/todo.md](dev/todo.md) is the one list of open work and its order. Put
anything left for later there, not in another document, and remove what is done.

## Branching

- `dev` is the base branch: cut feature branches from it and open pull
  requests against it. `main` holds releases.
