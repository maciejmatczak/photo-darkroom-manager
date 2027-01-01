# The GUI's structure

The parts of the GUI and what each is responsible for. What they are built
with is in [stack.md](stack.md).

| Folder | Part | Its one job | Must not |
| --- | --- | --- | --- |
| `core/` | Core (exists) | Decides and does everything about photos | Know who uses it |
| `server/` | `CurrentRun` | Runs a changing use case on its own thread and remembers its progress, the stop request and the result | Decide whether a run may start |
| `server/` | API | Translates: a request into a core call, the answer into JSON | Decide anything |
| `gui/` | Page | Draws the screens; remembers open folders, device, filter and search | Build paths, or judge what is allowed |
| `gui/` | Window | Starts the server, shows the page, stops the server on closing | Do anything else |

Imports point down: `gui` > `server` > `core`. The CLI stays directly on the
core and imports neither. `server` never imports `gui`; an import contract
will enforce both.

## Rules

- **A one-step change is not followed.** New batch and rename are answered
  when done, with the changed folders read again; they do not go through
  `CurrentRun`.
- **A run does not belong to the page.** If the page reloads, the run goes on
  and the page picks it up again.
- **The page asks and never guesses.** Which actions a folder has comes from
  the core. After a run, only the folders in the report's `changed` are read
  again.
- **The API follows the core's use cases, not the screens.** A new screen
  layout does not change the API.
- **No run outlives the window.** Closing it during a run asks, then stops the
  run between two files ([screens.md](screens.md#a-changing-action)). Work that
  goes on unseen would need a way to report later.
- **Only this computer, only this app.** The API listens on `127.0.0.1` and
  refuses a request without the secret key made at each start.

## Modules

`server/`:

| Module | What it knows |
| --- | --- |
| `current_run.py` | The one run being followed: its thread, progress, stop request and result |
| `closing.py` | Whether the window may close while that run goes on |
| `current_core.py` | The core for today's settings; builds a new one when settings are saved, and lets no change start while one is being saved |
| `current_tree.py` | The darkroom's tree as last read, with changed folders swapped in |
| `threads.py` | Work that may take long, on a thread that does not hold up closing |
| `folder_chooser.py` | Asking for a folder, through what the window hands over; one dialog at a time |
| `access.py` | Who may talk to the server: this computer, with the secret key |
| `api.py` | The list of requests, and which core call each one makes |

A run's events are server-sent events: the present state first, so a page that
connects late or again needs nothing else, then what changes, at most ten
times a second.

`gui/`:

| Part | What it holds |
| --- | --- |
| `window.py` | Starts the server, opens the window, asks before closing, shows the folder dialog |
| `page/design/` | Design values: colours, sizes, spacing |
| `page/blocks/` | Building blocks: button, dialog, section, tree row |
| `page/screens/` | The tree, one batch, preview, run, result, settings |
| `page/tree/` | Works out what the tree and a batch show: one device alone, order, filters, buttons |
| `page/actions/` | Actions under way, and the words for what went wrong |
| `page/server/` | Talks to the server; holds the generated types |
| `built/` | The finished page, made by Vite; never edited or committed |

**No module for data shapes.** The core's views, previews, reports and settings
go out as JSON as they are; a trial showed that they can. The server adds only
the allowed actions to a folder. So a renamed field in the core changes the
page's types, and the page's type check finds every place that used it.

## What is known about a run, and by whom

| Question | Who knows |
| --- | --- |
| Is a run going on? May another start? | The core, through its run lock; this includes runs of the CLI |
| How far is it? | The core reports it as it goes, and does not keep it |
| Should it stop? | The core asks; the client answers |
| What was the result? | The core returns it once, and does not keep it |

`core.run_status` answers the first question, so the GUI can say that another
program is changing files before anything is clicked. It does not know which
program it is, and asking never gets a run refused.

A changing action is made once: `page/actions/` gives each one its words and
requests (`tidy.ts`, `publish.ts`, `archive.ts`), and the session, the screens
and `CurrentRun` know none of them. New batch and rename are the same:
`new-batch.ts` and `rename.ts` hold their words and requests, and
`name-dialog.svelte.ts` what they share, which asks the server as you type.
The settings are `settings-form.svelte.ts`, with their words in
`settings-words.ts`.

## Why the server is a folder of its own

The core reports progress and returns the result, and keeps neither. The CLI
needs no more: it waits, prints and exits. A page can reload or ask again
later, so something must remember for it. That is `CurrentRun`, and it holds
the only copy.

| Where it could live | Verdict |
| --- | --- |
| In the core | Rejected. The old core had it, as a job slot; it could not see a run in another process, and the CLI does not need it |
| In `gui/` | Rejected. It serves clients and knows nothing about a window |
| In `server/`, with the API | Chosen |

This also leaves a way open. If a background program (a daemon) is ever
wanted, it is this server started on its own, with the CLI as one more client.
It is not planned: who starts it, when it stops and what an update does to it
are questions version one does not have.

## Reading the tree again

Timed on 600 batches with 16,000 files: the whole darkroom takes about 0.9 s,
one batch 7 ms, and the whole tree as JSON 2 ms (350 KB). So:

- The server keeps the last tree. After a run it reads only the report's
  `changed` folders and swaps them in with the core's `FolderView.replaced`,
  which works out the sums again.
- The page gets the whole new tree and never calculates totals.
- The page keeps the open folders apart from the tree, by path, so a new tree
  closes nothing.
- Refresh reads everything again, for changes made outside the app.

The kept tree is only for showing. Before every change the core plans again
from the disk and compares fingerprints, so an old tree can show a wrong
number but never cause a wrong move.

## What is tested

| Part | How |
| --- | --- |
| Server | Python tests, with the real core on temporary folders |
| Page | A type check on every commit |
| Page's logic | Few tests of behaviour (Vitest) for `page/tree/` and `page/actions/` |
| Main flows | A few end-to-end tests in a real browser (`tests/end_to_end/`): tidy, publish and archive, with a clash, a stop and a reload; new batch and rename; the settings |
| Look | The page of building blocks, checked by eye |
| Window | On Windows, on a desktop that is never shown: first start, open, back, close, ask before closing |

Page components have no tests of their own: the page draws and asks, and
decides nothing. Logic that appears there moves to the server or gets a test;
it lives in plain TypeScript modules, not in components.
