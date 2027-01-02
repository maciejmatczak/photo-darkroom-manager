# Structure of the GUI

The parts between the core and the screen, and the one job of each.

| Part | Its job | Must not |
| --- | --- | --- |
| `server/followed_run.py` | Remembers which job the page follows, until dismissed | Keep progress or results of its own |
| The rest of `server/` | Translates a request into a core call, and the answer into JSON | Decide anything about photos |
| The page, `gui/page/` | Draws the screens; remembers open folders, device, filter and search | Build paths, or judge what is allowed |
| The window, `gui/window.py` | Starts the server, shows the page, stops the server on closing | Do anything else |

## Rules

- **The page asks and never guesses.** Which actions a folder has comes from the
  core, and so do all sums.
- **The API follows the use cases, not the screens.** A new layout does not
  change it.
- **A run does not belong to the page.** If the page reloads, the run goes on
  and the page picks it up again: the first event is always the present state.
- **No run outlives the window.** Work that goes on unseen would need a way to
  report later.
- **A one-step change is not followed.** New batch and rename are answered when
  done.
- **Only this computer, only this app.** The server listens on `127.0.0.1` and
  refuses a request without the key made at each start.
- **No module for data shapes.** The core's views, previews and reports go out
  as they are, and the page's types are generated from them. A renamed field
  shows up in the page's type check.

## Why a server of its own

A page cannot call Python, so something must translate. A run, with its
progress, stop and result, is the core's
([following and stopping](../changing-files.md#following-and-stopping)), for
every frontend alike. The server adds only which run the page follows, so that
a page that reloads can ask again.

It is not in `gui/`, as it knows nothing about a window. Should a background
program ever be wanted, it is this server started on its own.

## Where things are

Each module of `server/` says in its docstring what it knows.

| In `gui/page/` | Holds |
| --- | --- |
| `design/` | Design values: colours, sizes, spacing |
| `blocks/` | Building blocks: button, dialog, section, tree row |
| `screens/` | The tree, one batch, preview, run, result, settings |
| `tree/` | What the tree and a batch show: one device alone, order, filters, buttons |
| `actions/` | One file per action, with its words and requests; the session and the screens know none of them |
| `server/` | Talking to the server; holds the generated types |

`gui/built/` is the finished page, made by Vite. It is never edited or
committed.

## Reading the tree again

Reading 600 batches with 16,000 files takes about a second, one batch a few
milliseconds. So the server keeps the last tree and, after a run, reads only the
folders the report calls `changed`. Refresh reads everything.

The kept tree is only for showing. Before a change the core plans again from the
disk, so an old tree can show a wrong number but never cause a wrong move.

## What is tested

| Part | How |
| --- | --- |
| Server | Python tests, with the real core on temporary folders |
| Page's logic in `tree/` and `actions/` | Vitest |
| Main flows | [End-to-end tests](../../testing.md) in a real browser |
| The window | The same, on a Windows desktop that is never shown |
| Look | The page of building blocks, by eye |

Page components have no tests of their own, as they decide nothing. Logic that
appears in one moves to a plain TypeScript module or to the server.
