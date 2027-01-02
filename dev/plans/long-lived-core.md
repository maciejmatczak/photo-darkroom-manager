# Plan: one long-lived core

Status: the direction is chosen, the details are not designed yet. The work is
listed in [todo.md](../todo.md). Delete this file once it is built, and move
what lasts to [design/](../design/README.md).

## Intent

There is one object, `Core`. It is opened once, lives as long as its program,
and is the only way into the system: it does every operation, keeps the
settings, knows the darkroom, and knows what is running. Every frontend uses it
in the same way and decides nothing
([core or frontend](../design/architecture.md#core-or-frontend)). In the end
the program it lives in is a daemon that all frontends share.

The core always has the whole tree, the settings and the current job, and
answers from them. `CurrentCore`, `CurrentRun` and `CurrentTree` in `server/`
exist only because the core was designed to remember nothing between calls; all
three go. Until the tree is stored (step 4), the core reads it when it is first
asked for, so a short command that needs no tree does not wait for one.

There is no session and no second object around it. Nothing it remembers belongs
to one client: the settings, the darkroom and the jobs are the same for all.
What does belong to one client, such as open folders or a result put away, that
client remembers.

## Words

| Word | Means |
| --- | --- |
| Core | The whole system behind one object |
| Job | One change under way or just ended: its folder, progress, outcome and report |
| Server | The HTTP surface of the core, and nothing else |
| Frontend | The window's page or the command line |
| Daemon | Later: the program that holds the core and the server |

## Who owns what

| Part | Owns |
| --- | --- |
| `Core` | The one way in; putting the parts together; using new settings as soon as they are saved |
| Use cases, in `application/` | One activity each: its plan, the agreement, doing it, what it changed |
| Jobs, in the core | One change at a time, progress, stop, outcome, the last report |
| Settings, in the core | Reading, checking and storing them, whoever asks: the form, a command, or a new batch |
| The known darkroom, in the core | The tree as last read, and reading again what a job changed |
| Ports and adapters | The outside: moving files, the settings file, run logs, other programs, later the database |
| `server/` | Requests, JSON, events, the access key |
| `cli/` | Arguments, typed targets, text output, exit codes |
| `gui/` | The window and its dialogs, screens, words, what is open or searched for |

A use case hands its work to the jobs, as it takes the run lock today. So taking
turns, following, and reading again what changed are written once, behind a
small interface, and no use case or frontend can forget them.

## What is in the wrong place today

Found by reading `core/`, `server/`, `cli/_app.py` and the page.

| # | Today | Then |
| --- | --- | --- |
| 1 | `build_core` makes a `Core` for one set of settings, which never notices a save; `open_setup` makes a second object beside it | One `Core`, also before the app is set up; what depends on the settings is replaced inside it |
| 2 | `server/current_core.py`, `current_run.py` and `current_tree.py` remember the core, the run and the tree | Inside the core; the server keeps no state about the darkroom |
| 3 | `server/api.py` reads changed folders again, and keeps a save and a run apart | Inside the core |
| 4 | The server and the command line each store the devices of a new batch in the settings, after the batch is made and under a second lock | Starting a batch does it, by the same operation as editing the settings, in the same job |
| 5 | Both `SettingUp` and `RunStatus` answer whether something runs | The jobs answer |
| 6 | How a run ended is worked out by the command line, the server and the page, which compares the text "you stopped it" in three files | The report says the outcome as a value |
| 7 | The command line picks the main device; the server decides what a blank title means | Starting a batch, and `NameChange` |
| 8 | The page counts the files waiting to be published (`tree/folders.ts`) | `FolderView` |
| 9 | The page builds the view of one device and adds up its totals (`tree/device-view.ts`) | `Overview` |

Number 4 is also a fault: when another program takes the lock in between, the
batch is made, its device is not stored, and the answer is that something else
is running. The device's folder then shows as a project folder.

## The daemon

- The first frontend starts it, the window or a command. A later one finds it
  warm.
- A window closes at once when nothing runs. During a job it asks the user to
  wait or to stop, as today.
- It ends by itself when no frontend has been connected and nothing has run for
  a while, say five minutes. It uses the time to tidy up after itself.
- It is the only one that crawls and writes the database. The database is safe
  to delete and rebuild, and every change is still planned from the disk.
- The same knowledge later covers the showroom and archive, so that an existing
  album name can be offered instead of typed.

## Steps

Each is useful alone, and the app works after every one.

1. **The small ones**: 6, 7 and 8.
2. **The long-lived core**: 1 to 5. The server and the command line both open
   one `Core` and nothing else, and an import rule keeps it so. Apart from the
   fault in 4, the user sees no change.
3. **The view of one device**: 9.
4. **The cached tree**: a store behind a port, a crawler, and an event when
   something changed.
5. **The daemon**: the server as a program of its own, found and started by the
   window.
6. **The command line uses the daemon**, in the same way.
7. **Albums and archived events** in the same store.

## To decide

One at a time, when its step comes.

| Step | Question |
| --- | --- |
| 2 | How does a use case hand its work to the jobs, and when does a job count as started? A run with an outdated preview takes the lock today and is refused after |
| 2 | How does a frontend follow a job: by asking, or by being told? |
| 2 | How are the settings replaced while something is still reading with the old ones? |
| 3 | It overturns [change scenario 5](../design/change-scenarios.md), which has the view of one device in the page |
| 4 | What stores it, and what starts a crawl: a timer, or the system telling of changes? Network drives may not tell |
| 5 | How does a frontend find the daemon and get its key, with two starting at once? |
| 5 | What happens to a daemon that is older than the frontend, after an update? On Windows, can the app be updated while it runs? |
| 5 | Is there one daemon for each settings folder (`--config`), or one for all? |
| 6 | What does a command do when the daemon does not start: work directly, or fail? |
| 6 | Is a command faster through a warm daemon? Measure before building it |

## Rules this will change

- "No run outlives the window", and that what follows a run is not in the core,
  in [structure.md](../design/gui/structure.md).
- "`Core` holds no state of its own", in
  [architecture.md](../design/architecture.md#composition-root).
- R10 in [architecture.md](../design/architecture.md#the-rules), that the
  command line does not know the server, once there is a daemon.
