# Agent Instructions

## Keeping this file current

Every session reads this file as instructions, so a stale line misleads.
When a change makes something here untrue (a folder, a rule, a command, a
branch policy), fix it in the same piece of work. Keep it short: link to
the document that holds the details instead of repeating them. Commands and
CLI behaviour belong in [DEV.md](DEV.md); update it the same way.

## Writing Markdown

Wrap all generated markdown files at 80 columns.

## Committing

Never commit automatically. When a coherent unit of work is done and verified,
propose a commit (scope and message) and wait for the user to approve it.
Messages follow Conventional Commits; a hook checks them.

## Checks

Before calling work done, run:

```bash
uv run pytest
uv run pre-commit run --all-files
```

The second runs Ruff, ty and the import contracts (`lint-imports`).

The app never uses the real user folders during development: runs from the
repo use `.dev/` ([DEV.md](DEV.md)).

## Architecture

`cli` and `gui` are frontends over `core`; `gui` is an empty placeholder.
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

- Imports point down. `application` and `adapters` never import each
  other: use cases are typed against ports, and only `compose` picks an
  adapter.
- Use cases never import each other, and neither do adapters. What two use
  cases share goes down into `domain/` or `filesystem/`.
- `core` imports no frontend and no UI or CLI library.
- Every expected "no" is a `Refusal`, raised before anything changes.

Six contracts in `pyproject.toml` enforce the import rules. Fix a broken
contract by moving the code, not by changing the contract.

Read [docs/architecture.md](docs/architecture.md) before changing the core:
it holds the rules in full, how a changing use case works, and where to add
a use case, setting or adapter. Keep it current like this file. The reasons
are in [docs/design-analysis/](docs/design-analysis/README.md). If code and
design disagree, say so; don't quietly change either.

### Naming

- An application service is named after its activity (`Tidying`,
  `Publishing`), a query after what it gives (`Overview`), an adapter
  after its technology and then its port (`BuiltinTransfer`).
- Use the domain's words: darkroom, showroom, archive, device, batch. See
  [BIG_PICTURE.md](BIG_PICTURE.md).
- A name must make sense without the code around it.

### Modules and their tests

Every module's docstring says what knowledge it owns and what it promises;
each folder's `__init__.py` also says what the folder may import.

Tests mirror the source: `core/domain/tidy_recipe.py` is tested in
`tests/core/domain/test_tidy_recipe.py`. Tests of whole workflows through
`Core` stay at the top of `tests/core/`. Every adapter of a port must pass
that port's shared tests in `tests/core/ports/`.

`docs/core-split/legacy-gui` is the old GUI, kept for reference only.

## Branching (redesign line)

This checkout is on `dev-core-split`, a long-lived side line for the core
redesign. Expect breaking changes here.

- Treat `dev-core-split` as the base branch: redesign work lands here, not
  on `dev` or `main`.
- Fix a bug found during the redesign here only. The architecture differs
  too much from `dev` to carry fixes across.
- Sync by merging `dev` into `dev-core-split` (`git merge dev`). Never rebase
  this branch and never merge it back into `dev` until the redesign is done.
- When a fix merged from `dev` touches a module deleted here, reapply it by
  hand in the new core, so it isn't lost in conflict resolution.
- The redesign ends with one PR `dev-core-split` -> `dev`; then the branch is
  deleted.
