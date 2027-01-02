# Plan: one engine behind every frontend

Status: the direction is chosen, the steps are not designed yet. The work is
listed in [todo.md](../todo.md). Delete this file once it is built, and move
what lasts to [design/](../design/README.md).

## Intent

The **engine** is the core and everything needed to run it: the rules, the
session, the run going on, the stored knowledge, and in the end a program of its
own. Every frontend uses it in the same way and adds only how things look and
are asked for. What belongs where is a
[rule](../design/architecture.md#engine-or-frontend) already; this plan makes
the code follow it, then turns the engine into a daemon.

## Where the code breaks the rule today

Found by reading `server/`, `cli/_app.py` and the page's `tree/`.

| Where | What it does | Belongs in |
| --- | --- | --- |
| `server/current_core.py` | Keeps the core for today's settings; a gate keeps a save and a run apart | Session |
| `server/current_run.py` | Follows the run: progress, stop, result | Session |
| `server/current_tree.py` | Keeps the tree; reads again what changed | Session |
| `server/api.py`, `_then_read_again`, `_changing_a_folder` | After a change reads the changed folders again; forgets the tree when it broke off | Session |
| `server/api.py`, `_save` | Renews the core after a save, and forgets the ended run | Session |
| `server/api.py`, `_start_batch`, and `cli/_app.py`, `_planned` | Both store a new batch's devices in the settings afterwards: one step of the use case, written twice | The step of starting a batch |
| `server/api.py`, `_name_change` | Decides that a blank title removes the title | `NameChange` |
| `cli/_app.py`, `_main_device` | Decides that a batch without a device is for the main one | Starting a batch |
| `gui/page/tree/folders.ts` | Works out how many files wait to be published | `FolderView` |
| `gui/page/tree/device-view.ts` | Joins a batch and its device's folder, matches device names, adds up the totals | An overview of one device |

The last two also break the GUI's own rule that
[all sums come from the core](../design/gui/structure.md#rules).

What stays in the frontends: the access key, JSON and events; the question on
closing the window and the folder dialog; reading a typed target; open folders,
search and the order of rows.

## Where it goes

| | Today | The goal |
| --- | --- | --- |
| Engine | A library, in each program's process | One daemon for all frontends |
| Window | Starts its own server | Finds the daemon or starts it, then connects |
| CLI | Calls the core directly | The same; direct calls may stay until then |
| Knowledge of the folders | Read at each start | One database, kept fresh by a crawler |

How the daemon lives:

- The first frontend starts it, the window or a command. A later one finds it
  warm.
- A window closes at once when nothing runs. During a run it asks the user to
  wait or to stop, as today.
- The daemon ends by itself when no frontend has been connected and nothing has
  run for a while, say five minutes. It uses the time to tidy up after itself.
- It is the only one that crawls and writes the database. The database is safe
  to delete and rebuild, and every change is still planned from the disk.
- The same knowledge later covers the showroom and archive, so that an existing
  album name can be offered instead of typed.

## Steps

Each is useful alone, and the app works after every one.

1. **The session moves into the core**, with the sequences around it. No change
   the user can see.
2. **The rest of the table moves**: the two rules, and what the page works out.
3. **The cached tree**: a store behind the session, a crawler, and an event when
   something changed.
4. **The daemon**: the server as a program of its own, found and started by the
   window.
5. **The CLI uses the daemon**, in the same way.
6. **Albums and archived events** in the same store.

## To decide

One at a time, when its step comes.

| Step | Question |
| --- | --- |
| 1 | Is the session a new top layer, `core/session/`? Recommended: the use cases stay without memory |
| 2 | Does the core give the view of one device? It would overturn [change scenario 5](../design/change-scenarios.md), which has it in the page |
| 3 | What stores it, and what starts a crawl: a timer, or the system telling of changes? Network drives may not tell |
| 4 | How does a frontend find the daemon and get its key, with two starting at once? |
| 4 | What happens to a daemon that is older than the frontend, after an update? On Windows, can the app be updated while it runs? |
| 4 | Is there one daemon for each settings folder (`--config`), or one for all? |
| 5 | What does a command do when the daemon does not start: work directly, or fail? |
| 5 | Is a command faster through a warm daemon? Measure before building it |

## Rules this will change

- "No run outlives the window" in
  [structure.md](../design/gui/structure.md#rules): a run would belong to the
  daemon.
- R10 in [architecture.md](../design/architecture.md#the-rules), that the CLI
  does not know the server.
- That what follows a run is not in the core, in
  [structure.md](../design/gui/structure.md#why-a-server-of-its-own).
