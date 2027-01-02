# Design

What the app must do, and how it is built to do it. Each document answers one
question.

| Document | The question it answers |
| --- | --- |
| [product.md](product.md) | What is the app for, and what is not its job? |
| [context.md](context.md) | What is around it, and what do we promise there? |
| [knowledge.md](knowledge.md) | Which rules are there, and which module owns each? |
| [use-cases/](#use-cases) | What happens, step by step, when the user asks for something? |
| [changing-files.md](changing-files.md) | How is a change to the disk agreed to and made safe? |
| [architecture.md](architecture.md) | Where does code go, and what may import what? |
| [change-scenarios.md](change-scenarios.md) | What do we expect to change, and what should that touch? |
| [gui/](gui/screens.md) | [Screens](gui/screens.md), [stack](gui/stack.md) and [structure](gui/structure.md) of the window |

The words used are explained for users in [the idea](../../docs/idea.md); they
mean the same here.

## Use cases

| The user wants to | Document | Module in `core/application/` |
| --- | --- | --- |
| Point the app at the folders and programs | [set-up.md](use-cases/set-up.md) | `setting_up` |
| See what is there and what waits | [overview.md](use-cases/overview.md) | `overview`, `known_darkroom`, `showroom_and_archive` |
| Start a batch | [new-batch.md](use-cases/new-batch.md) | `starting_batch` |
| Fix a batch's date or title | [rename.md](use-cases/rename.md) | `renaming` |
| Sort photos and videos | [tidy.md](use-cases/tidy.md) | `tidying` |
| Send finished files to the showroom | [publish.md](use-cases/publish.md) | `publishing` |
| Put a batch away | [archive.md](use-cases/archive.md) | `archiving` |
| Open a folder in another program | [open-cull-edit.md](use-cases/open-cull-edit.md) | `opening` |

## Editing these documents

Treat them like code.

- **One place for each fact.** A rule is written in one document; the others
  link to it. Before adding one, look for the document that owns it.
- **Say what is true now.** Edit in place; no "changed in", no dates. Git keeps
  the history.
- **Put the reason beside the rule.** Name a rejected option only when someone
  could well propose it again.
- **Name the module, don't copy it.** Signatures, fields and messages are in
  the code, and each module's docstring holds its exact promises.
- **Change them together with the code.** If the two disagree, say so; don't
  quietly change either.
- **Plans live elsewhere.** What is not built is in [plans/](../plans/) or
  [todo.md](../todo.md).

The full analysis these documents grew from, with every option weighed, is in
Git: `git show 438ac55:docs/design-analysis/README.md`.
