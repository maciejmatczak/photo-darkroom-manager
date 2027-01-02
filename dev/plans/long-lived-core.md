# Plan: one long-lived core

Status: the design is chosen; how far it is built is in [Progress](#progress).
The work is listed in [todo.md](../todo.md). Delete this file once it is built,
and move what lasts to [design/](../design/README.md).

## Intent

There is one object, `Core`. It is opened once, lives as long as its program,
and is the only way into the system. It always has the settings, the whole tree
and the current job, and answers from them. Every frontend uses it in the same
way and decides nothing
([core or frontend](../design/architecture.md#core-or-frontend)). In the end it
lives in a daemon that all frontends reach over HTTP.

There is no session and no second object around it. What it remembers is the
same for every client. What belongs to one client, such as open folders or a
result put away, that client remembers.

## Progress

Updated whenever a step is committed. What each step means is in
[Steps](#steps).

| Step | Status | Commit | Notes |
| --- | --- | --- | --- |
| 1. The small ones | Done | `38ea154` | Ctrl+C that comes too late to stop anything no longer counts as stopped |
| 2. Settings storage below the use cases | Done | `f565292` | |
| 3. Changes and jobs | Done | `d0a6925`, `3cbea64` | A publish preview had the same fault as a rename's, and is fixed too |
| 4. One `Core` | Done | `90fde64`, `fa5ade6` | Reading in the background came with it, as the new routes need it |
| 5. Device filter and crawl | Done | `b43b17c` | A publish could miss files of a folder it could not read, and is now refused |
| 6. Closing question and folder dialog | Done | `7589d39` | The line on what stays after an archive could go missing, and now comes from the core |
| 7. The daemon | In progress | | |
| 8. The command line uses it | To do | | |
| Full review | To do | | |
| Pull request | Draft | | [#23](https://github.com/maciejmatczak/photo-darkroom-manager/pull/23), pushed to after each step |

## Words

| Word | Means |
| --- | --- |
| Change | What is asked for, as a value: `Tidy`, `Publish`, `Archive`, `Rename`, `NewBatch`, `AddDevices` |
| Job | One change under way or just ended |
| Server | The HTTP surface of the core, and nothing else |
| Daemon | The program that holds the core and the server |

## Who owns what

| Part | Owns | Must not know |
| --- | --- | --- |
| `Core` | The one way in; putting the parts together; which settings hold now | HTTP, who asks |
| Use cases | What a change means: its plan, and doing exactly that | Threads, turns, the kept tree |
| Jobs | Taking turns, the agreement, progress, stop, the last result | What a change does |
| Known darkroom | The tree, crawling, reading again, whether anything changed | Who changed it |
| Settings | The file and its checks, also before the app is set up | Who uses them |
| `server/` | Routes, JSON, events, the access key | Any rule |
| Daemon | Starting, being found, ending when idle | Any rule |
| `cli/`, `gui/` | Asking and showing | Any rule |

## The API

Designed first, as for any backend service: from what a frontend does, not from
the code there is. The window's page is a web application that happens to be
shown in a desktop window; the command line is another client.

| Thing | Request | Answers |
| --- | --- | --- |
| Darkroom | `GET /darkroom/tree?path=&device=&depth=` | The tree as it is known: all of it or from one folder down, for one device or all, and how many levels below; `depth=0` is that folder alone |
| | `POST /darkroom/refresh` | Reads all folders again. Accepted at once; what differs comes as an event |
| | `POST /darkroom/refresh` with a `path` | The same for one folder and all below it |
| Previews | `POST /previews` with a change | What it would do, and its fingerprint |
| Jobs | `POST /jobs` with a change and the fingerprint | The new job, at once; or that one is going on |
| | `GET /jobs/current` | The job under way, or the last one |
| | `GET /jobs/{id}` | That job |
| | `POST /jobs/{id}/stop` | The job, stopping |
| Settings | `GET /settings`, `PUT /settings` | The settings, what is wrong with them, and whether the app is set up |
| | `POST /settings/check` | What is wrong with settings as typed |
| Devices | `GET /devices` | The devices to choose from, and the main one |
| Open | `POST /open` with a folder and what for: look, cull, edit, its album, its archive folder; or one side of a clash | The folder that was opened, or why not |
| Events | `GET /events`, a stream of Server-Sent Events (SSE) | What changed: `job`, `darkroom` or `settings` |
| Service | `GET /service`, `POST /service/quit` | Version; ends it after its job |

- **Each thing has its own place.** A progress bar knows jobs, the tree knows
  the darkroom, and neither knows the other.
- **The tree says of each batch whether its album is in the showroom, and of
  each batch and device whether its folder is in the archive**: yes, no, or not
  known with the reason. Only the paths expected for what is in the darkroom are
  looked at; the two areas are not crawled. The tree does not wait for a slow
  drive: it says "not known yet", and an event follows.
- **Events say what changed, not what it is now.** Who cares reads that thing
  again. Only a job's event holds the job itself, as progress is frequent. After
  a lost connection a client reads everything again; there is nothing to catch
  up with.
- **A change is a value** with a kind: `tidy`, `publish`, `archive`, `rename`,
  `new_batch`, `add_devices`. So previews and jobs need no route for each.
- **A job has** an id, its change, a phase (`checking`, `working`, `ended`), how
  far it is, and at the end an outcome (`done`, `stopped`, `failed`, `refused`)
  with its report or reason.
- **The service starts other programs**: the file manager, the cull and edit
  apps, the viewer. It is a service on a desktop, and the step would else be in
  every frontend. So the daemon has to run in the user's own desktop session.

The core offers the same things, as it has the same work to do: `core.darkroom`,
`core.jobs`, `core.settings` and so on, with no word of HTTP in it. `server/`
only carries them. The command line's client offers them too, over HTTP.

## How a change runs

Two workers, each with a thread of its own: one does the jobs, one reads the
folders. Neither holds up an answer.

1. Starting a job takes the turn and answers at once. If another job is going
   on, in any program, it is refused instead; jobs do not queue, as what a
   second one was agreed to may no longer hold after the first.
2. Read the settings file again if it changed, as it may be edited by hand.
3. Plan again, as *checking*. It can be stopped: on a network drive, files of
   the same name and size are compared whole.
4. Compare with what was agreed. A changed plan, or clashes when told to stop,
   ends the job as *refused*, and nothing has changed.
5. Do it, as *working*.
6. Read again what changed; everything after an unexpected error, or when the
   devices changed, as that can change what other folders are.
7. Give the turn back, then show the job as *ended*. In this order, or a client
   that reacts at once would be refused.

Changes are values, so that the core picks the settings that hold *after* the
job has its turn. A use case that a frontend holds on to could run with settings
that were replaced.

The use case gives one thing for steps 3 to 5, its preview together with the
function that does exactly that plan:

```python
@dataclass(frozen=True)
class Planned[P, R]:
    preview: P                    # carries the fingerprint
    do: Callable[[RunWatch], R]
```

So comparing the fingerprint is written once, and a use case is tested without
threads. Jobs does not know the tree: the core gives it what to do after a
change.

A new batch stores its new devices first and makes the folders after, in one
turn. A crash in between leaves a spare name, not a device's folder that shows
as a project folder.

## What is in the wrong place today

Found by reading `core/`, `server/`, `cli/_app.py` and the page.

| # | Today | Step |
| --- | --- | --- |
| 1 | How a run ended is worked out by the command line, the server and the page, which compares the text "you stopped it" in three files | 1 |
| 2 | Clashes when told to stop give a report of nothing moved, which the command line turns into a refusal | 1 |
| 3 | The command line picks the main device; the server decides what a blank title means | 1 |
| 4 | The page counts the files waiting to be published (`tree/folders.ts`) | 1 |
| 5 | The server and the command line each store a new batch's devices, after the batch is made and under a second lock | 2 |
| 6 | Every use case and `SettingUp` take the lock; the use cases compare the fingerprint themselves | 3 |
| 7 | `server/current_run.py` follows the run; `SettingUp` and `RunStatus` both answer whether one goes on | 3 |
| 8 | A `Core` never notices new settings; `open_setup` makes a second object beside it; `server/current_core.py` and `current_tree.py` remember the rest | 4 |
| 9 | `server/api.py` reads changed folders again, and keeps a save and a run apart | 3, 4 |
| 10 | The page filters by device and adds up the totals (`tree/device-view.ts`) | 5 |
| 11 | The server asks the window to close and to show the folder dialog, by calling into it | 6 |

### Faults found on the way

| Fault | Step |
| --- | --- |
| Another program takes the lock between making a batch and storing its device: the batch is there, the device is not stored, and the answer is that something else runs | 2 |
| A rename's fingerprint leaves out the darkroom, so a preview made for one is accepted in another that has the same batch. A new batch's leaves it out too | 3 |
| A folder that cannot be read counts as empty. It should be unknown, and a crawl should keep what was known | 5 |

## Steps

The app works after every one.

1. **The small ones**: rows 1 to 4.
2. **Settings storage moves below the use cases**, with a way to change them
   inside a turn already taken. Starting a batch uses it.
3. **Changes, `Planned` and Jobs** in the core, and previews, jobs and events in
   the API as designed above. The page and the command line both use them.
4. **One `Core`**, also before the app is set up, holding the settings and the
   tree, and the rest of the API as designed above. An import rule keeps it the
   only way in.
5. **The device filter** is part of asking the core for the tree: it hides
   batches without the device, joins each batch with the device's folder, and
   adds up the totals. Counts can be unknown, shown as a dash with the reason.
   A crawl runs in the background, all in memory. The window updates only when
   something changed, and never waits for a reading to end.
6. **The closing question and the folder dialog** move into the window.
7. **The daemon**, used by the window.
8. **The command line uses the daemon**, and is then only a way to ask and show.
   `--config` goes, as the daemon has one set of settings;
   `PHOTO_DARKROOM_MANAGER_HOME` still gives a separate copy of everything.

## Later: a database

Not part of this plan; it is here because the design must leave room for it.
Later a database holds what is in the darkroom, showroom and archive. Frontends
show it at once, and indexing at each start checks it against the folders.

What that asks of the design now:

- **Only the known darkroom knows where the tree comes from.** It is read from
  the folders and kept in memory now, and could come from a database later,
  without a change to `Core`, the use cases or a frontend.
- **Showing the tree and reading the folders are apart.** Frontends get what is
  known; a crawl finds what differs and says so.
- **Unknown is not empty**, as an area may be away.
- **Changes are planned from the folders**, never from what is known.

Nothing else is built for it ahead of time.

## The daemon

- The first frontend starts it. Later ones find it warm.
- A window closes at once when nothing runs. During a job it asks the user to
  wait or to stop, as today.
- It ends by itself when no frontend has been connected and nothing has run for
  a while, say five minutes.
- **Without it the app does not run.** When it cannot start, every frontend says
  so as a critical error, with the reason, all details and the path of the log.
  There is no second way of working.
- **Ctrl+C in a command stops its job.** The command tells the daemon to stop
  it, waits for the file it is on, and shows what was done, as today. Closing
  the terminal does the same where the system gives the command time to say so.
  A command that is killed outright cannot, and its job goes on.
- **`darkroom quit` comes with it**: updating while the app is open breaks the
  installation ([install.md](../../docs/install.md)), and a daemon has no window
  to close.
- It leaves the folder it was started in, or Windows may refuse to rename or
  remove that batch.
- To try early, on Windows and Linux: starting it without a console, and whether
  programs it opens appear in front.

### Found, started and ended

- **One daemon for each app folder, and any number of clients**, windows and
  commands alike. All see the same darkroom and the same job.
- **A lock of the system, held while it lives, keeps it the only one.** The
  system gives it back when the process dies, however it dies, so it cannot stay
  behind. Two frontends that start at once may both start a daemon: the second
  one finds the lock taken and ends, and its frontend uses the first.
- **A file says where it listens and holds the key**, readable by the user
  alone. A file left by a crash is noticed, as nobody holds the lock, and
  written again.
- **A daemon that holds the lock and does not answer** is hanging. The frontend
  says so and offers to end it and start a new one.
- It listens on `127.0.0.1`, not on a socket in the file system: the window
  shows a web page, and that can only reach HTTP.
- **Another version** than the frontend's: the frontend asks it to finish its
  job and quit, then starts its own. Updating needs `darkroom quit` first in any
  case; [install.md](../../docs/install.md) says so, and an installer may do it
  one day.
- A window that is gone without asking leaves the job running; the next frontend
  shows it.

## When the darkroom is read

- All of it when the core starts, and on Refresh.
- One folder whenever it has to be fresh, as after a job that changed it.
- No timer and no watching of folders.

## Measured

On the development computer, Linux, with 600 batches and 16,200 files: a full
read takes 1.1 s, `darkroom status` 0.47 s, a Python with only what a thin
command needs 0.05 s, and loading and starting the server 1.4 s.

## How it is built

- One branch and one worktree, and one pull request. It is a draft until all of
  it is done, and is pushed to after each step, so that the tests run on Windows.
- **Every step updates the design documents** in `dev/design/` that it makes
  untrue, in the same commit; a step without that is not done. Say what is true
  now and why, in the one document that owns it. Keep it short and to the point:
  no history, no copies of what the code or another document says, and remove
  what no longer holds.
- One coordinator: it writes the brief of each step, reviews and tests the
  result, tries to break it in the real app, and commits. It stops only for a
  big decision.
- The developers are subagents on Sonnet 5.6, at medium or high effort as the
  step needs, one at a time. Small reviews are by Sonnet 5.6, and one full
  review at the end by Opus 5.6 at medium effort.

## Rules this will change

- "No run outlives the window", and that what follows a run is not in the core,
  in [structure.md](../design/gui/structure.md).
- "`Core` holds no state of its own", in
  [architecture.md](../design/architecture.md#composition-root).
- R10 in [architecture.md](../design/architecture.md#the-rules), that the
  command line does not know the server, once it uses the daemon.
