# Structure of the GUI

The parts between the core and the screen, and the one job of each.

| Part | Its job | Must not |
| --- | --- | --- |
| `server/` | Translates a request into a core call, and answers and news into JSON | Decide anything about photos, know of a window, or remember anything of the darkroom, the settings or a run |
| The page, `gui/page/` | Draws the screens; remembers open folders, device, filter, search and the results put away | Build paths, or judge what is allowed |
| The window, `gui/` | Opens the core, starts the server on it, shows the page, stops both on closing; asks before closing during a run, and shows the folder dialog | Decide anything about photos |

## Rules

- **The page asks and never guesses.** Which actions a folder has comes from the
  core, and so do all sums and what one device sees.
- **The API follows the use cases, not the screens.** A new layout does not
  change it.
- **A run does not belong to the page.** If the page reloads, the run goes on
  and the page reads it again. Every page of one server sees the same jobs.
- **No run outlives the window.** Work that goes on unseen would need a way to
  report later.
- **Every change is a job.** Asking for one is answered at once, and the news
  say how it goes. A dialog of one step waits for the end.
- **Only this computer, only this app.** The server listens on `127.0.0.1` and
  refuses a request without the key made at each start.
- **No module for data shapes.** The core's views, previews and reports go out
  as they are, and the page's types are generated from them. A renamed field
  shows up in the page's type check.

## How the page hears of changes

The server sends events. Each says **what changed, not what it is now**: the
page reads that again. Only a job's event carries the job, as progress comes
often.

The server finds what changed in the jobs and in the core's version numbers of
the settings and of the darkroom. The darkroom's also grows when a reading
ends. Settings changed outside the app are noticed at the next request that
needs them.

Nothing is replayed, so after connecting, and again after losing the server,
the page reads what it shows. A job's end is told after the kept tree was
brought up to date, so whoever asks for the tree then gets the new one. What
the job changed in the showroom and archive may be told later.

In the page one module, `actions/jobs.svelte.ts`, holds the jobs. News and
answers can arrive in either order, and it never goes back to an older state.

## Reading the darkroom

No request waits for a reading or for the showroom and archive: the tree is
answered as the core knows it, and reading it again is a request of its own.
The server asks for one as it starts. The page replaces the tree it shows only
when the version or the device differs, and keeps what is open, searched for
and focused.

The page asks for the device it shows. The old tree stays until the new one is
there, and an answer for a device no longer chosen is never shown. Where a
batch's page or a dialog needs the devices that the view hides, it asks for
them too.

## The page and its window

The question on closing and the folder dialog belong to one window, not to a
server that may serve several clients, so they do not pass through it. The page
and `gui/` talk over pywebview's own bridge: `gui/bridge.py` on one side,
`server/window.ts` on the other.

| From | What crosses |
| --- | --- |
| The page | Choose a folder; the closing state; the answer to the question |
| The window | A DOM event: the closing state changed, read it again |

- **These functions and no more.** No path of a file to read, no general "run
  this".
- **A plain browser has no window.** The page learns of one only when it is
  there; without it nothing is asked and no folder dialog is offered.
- **A page that hangs cannot hold the window.** Nothing waits for it, and
  closing twice is a yes.
- **The question needs little of the jobs:** the current one, one by id, stop
  and wait. `gui/closing.py` names that as a protocol, so it does not care where
  the jobs are.

## Why a server of its own

A page cannot call Python, so something must translate. A run, with its
progress, stop and result, is the core's
([following and stopping](../changing-files.md#following-and-stopping)), for
every frontend alike. The server only passes it on.

It is not in `gui/`, as it knows nothing about a window. Should a background
program ever be wanted, it is this server started on its own.

## Where things are

Each module of `server/` and `gui/` says in its docstring what it knows.

| In `gui/page/` | Holds |
| --- | --- |
| `design/` | Design values: colours, sizes, spacing |
| `blocks/` | Building blocks: button, dialog, section, tree row |
| `screens/` | The tree, one batch, preview, run, result, settings |
| `tree/` | What the tree and a batch show: order, filters, buttons, words |
| `actions/` | One file per action, with its words and requests; the session and the screens know none of them |
| `server/` | Talking to the server and to the window; holds the generated types |

`gui/built/` is the finished page, made by Vite. It is never edited or
committed.

## What is tested

| Part | How |
| --- | --- |
| Server | Python tests, with the real core on temporary folders |
| The window's question, dialog and bridge | Python tests, with no window |
| Page's logic in `tree/`, `actions/` and `server/` | Vitest |
| Main flows | [End-to-end tests](../../testing.md) in a real browser |
| The window | The same, on a Windows desktop that is never shown |
| Look | The page of building blocks, by eye |

Page components have no tests of their own, as they decide nothing. Logic that
appears in one moves to a plain TypeScript module or to the server.
