# The GUI's structure

The parts of the GUI and what each is responsible for. What they are built
with is in [stack.md](stack.md).

| Folder | Part | Its one job | Must not |
| --- | --- | --- | --- |
| `core/` | Core (exists) | Decides and does everything about photos | Know who uses it |
| `server/` | `CurrentRun` | Runs a changing use case on its own thread and remembers its progress, the stop request and the result | Decide whether a run may start |
| `server/` | API | Translates: a request into a core call, the answer into JSON | Decide anything |
| `gui/` | Page | Draws the screens; remembers open folders, filter and search | Build paths, or judge what is allowed |
| `gui/` | Window | Starts the server, shows the page, stops the server on closing | Do anything else |

Imports point down: `gui` > `server` > `core`. The CLI stays directly on the
core and imports neither. `server` never imports `gui`; an import contract
will enforce both.

## Rules

- **A run does not belong to the page.** If the page reloads, the run goes on
  and the page picks it up again.
- **The page asks and never guesses.** Which actions a folder has comes from
  the core. After a run, only the folders in the report's `changed` are read
  again.
- **The API follows the core's use cases, not the screens.** A new screen
  layout does not change the API.
- **Only this computer, only this app.** The API listens on `127.0.0.1` and
  refuses a request without the secret key made at each start.

## What is known about a run, and by whom

| Question | Who knows |
| --- | --- |
| Is a run going on? May another start? | The core, through its run lock; this includes runs of the CLI |
| How far is it? | The core reports it as it goes, and does not keep it |
| Should it stop? | The core asks; the client answers |
| What was the result? | The core returns it once, and does not keep it |

The core cannot yet be asked the first question: a client finds out only when
its own run is refused. It gets a way to ask, so that the GUI can show "the
CLI is archiving since 14:02" before anything is clicked.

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

## Open

- What happens when the window is closed during a run.
- The modules inside `server/` and `gui/`, and what is tested without a window.
