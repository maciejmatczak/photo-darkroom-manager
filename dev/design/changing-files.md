# Changing files

How every change to the disk is agreed to and made safe. What each use case
adds is in [its own document](README.md#use-cases).

## Two calls: preview, then start

What is asked for is a **change**, a value: `Tidy`, `Publish`, `Archive`,
`Rename`, `NewBatch` or `AddDevices` (`domain/changes.py`).

1. **`preview`** reads the disk, changes nothing, and says what the change would
   do.
2. The client shows it, and asks the user if the preview says so.
3. **`start_job`** is given the same change and the preview's fingerprint, and
   answers at once with a job.

Nothing else passes between the two calls, so they may happen in two processes:
the command line previews in one and starts in the next (`--confirm`). That is
also why a job is not given a function that asks the user.

A use case has one method for a change, `plan`. It returns the preview together
with the function that carries out exactly that plan (`Planned`). A preview
takes the first half and a job uses both, so nothing can be planned anew between
the check and the moves.

**The fingerprint** is a short digest of the whole plan: every file to move,
every clash, every file left alone. Counts would not do, as they can stay equal
while the files change. Where the plan alone does not tell two darkrooms apart
(publish with only clashes, rename, new batch), the darkroom's folder is in it
too. It is stored nowhere.

## The order of a job

| | Step | What can stop it |
| --- | --- | --- |
| 1 | The answer to clashes is checked against the change | `AnswerNotAllowed` |
| 2 | The [turn](#one-run-at-a-time) is taken; the caller gets the job | `RunInProgress` |
| 3 | On the job's own thread, the change is planned again, with the settings stored then | A refusal, a stop |
| 4 | The fingerprint is compared with the one agreed to | `PlanChanged`, a stop |
| 5 | The plan is carried out | `StoppedOnClashes` and other refusals, a stop |
| 6 | What follows a change is done, if anything may have changed | |
| 7 | The turn is given back, and then the job shows as ended | |

- The job is **checking** until the plan's first progress report, and
  **working** from it. A use case raises every refusal before that report and
  changes nothing before it, so a refused job never shows as working.
- Step 3 may compare large files whole, slow on a network drive, so it can be
  stopped between two files and inside a large one.
- Step 6 brings [the known darkroom](use-cases/overview.md#choices-and-why) up
  to date. An error in it is logged and does not change how the job ended.
- Step 7 is in that order so that whoever reacts to the end at once is not
  refused.

**The preview says whether to ask** (`needs_confirmation`). Clients follow it
and never decide alone. The user may say yes in advance (`--yes`); a client may
not.

| Use case | The user is asked when |
| --- | --- |
| Tidy | A photo or video would move |
| Publish | There is anything to move, or a clash, as it could be replaced |
| Archive | A file would move; clashes alone change nothing |
| Rename | The name changes |
| New batch | It would create a new device, or add one to a batch that exists |

"Nothing to do" is not an error. It is a preview that needs no yes, and a run
that reports nothing.

Each use case has its own preview and report, in its own words. The plan, file
by file, stays in the core.

## Refusal or failure

A **refusal** is a "no" before anything changed. All inherit `Refusal`, and the
message says why in words for the user. It is raised by the call, or ends the
job as refused. A **failure** happens during the work:
it is in the report, with the file and the reason, and the file stays where it
was. One failed file does not stop the others.

**A folder or file that a plan needs and cannot read is a refusal**
(`Unreadable`): planned as empty, a publish would miss files and an archive
leave them behind. Tidy can do the rest, so it
[says what it left alone](knowledge.md#what-cannot-be-read).

The report of a run that moves files says how it ended, as a value
(`Outcome`): done, stopped (the user stopped it and files were not reached), or
failed (some files could not be moved). Stopped wins over failed. Frontends put
it in their own words.

## Clashes

A clash is a file whose name is taken at the target by other content. Names are
compared by the [same-name rule](knowledge.md#facts-about-operating-systems).
One choice covers all clashes of a run, and each change says which choices it
takes. With Stop, a run that has clashes, or for archive blockers, is refused
(`StoppedOnClashes`).

| Choice | Tidy | Publish | Archive |
| --- | --- | --- | --- |
| Stop: nothing moves | yes | yes | yes |
| Skip: the clashing files stay | yes | yes | yes |
| Replace the other file | no | yes | no |

Renaming and starting a batch have no clashes: a taken name is a refusal, as
half a folder name cannot be skipped.

**The same content is not a clash.** It means an earlier run was interrupted
after copying, so the run finishes the move by removing the source. Content is
compared only where names match.

**Replacing** is agreed to for one state of the other file: its size and date
are part of the plan, and are looked at again just before the swap. A file
rewritten with the same size and its old date is not noticed; nor is a change
in the instant between look and swap. A read-only file is not replaced.

## One file, step by step

On one drive a move is a single rename. To another drive it is four steps:

| Step | If it stops right after |
| --- | --- |
| 1. Copy to a hidden `.NAME.partial-<run id>` beside the target | The next run into that folder removes the leftover |
| 2. Check its size | The same |
| 3. Rename it to its real name | Both places hold the file; the next run finishes the move |
| 4. Remove the source | Done |

So running again after any crash gives the right result. There is no journal
and no repair command, because there would be nothing for them to do.

- The temporary name starts with a dot and ends in no image extension, so
  catalogues and backups pass over it.
- Only the size is checked after a copy. A hash would read every file back over
  the network.

The exact promises are in `core/ports/file_transfer.py`, and every adapter must
pass the tests in `tests/core/ports/test_file_transfer.py`.

## Following and stopping

`Jobs` (`application/jobs.py`) runs the changes and holds all there is to know
about one: its phase, files done and to do, the file being moved, whether it is
stopping, and once ended how (done, stopped, failed or refused), with its report
or error. A client reads it, waits for it, or asks it to stop. The last 20 jobs
are remembered, so a client can still read one that ended before another began.

- **A file is never interrupted in the middle.** A stop takes effect between two
  files, or before the first, and then nothing changed and there is no report.
- **An unexpected error** ends the job as failed, and is logged. What changed is
  then unknown, so the whole darkroom is to be read again.
- **No job is cut off by closing.** `close` starts nothing more, asks what runs
  to stop, and waits for it.

A report lists what moved, was skipped, failed and was not reached, and these
add up to what the preview showed. It also names the folders to read again
(`changed`).

## One run at a time

Every job, and every change of the settings, holds one lock. A second one is
refused (`RunInProgress`) with what is running and since when; jobs never queue.

- The lock is a file lock of the system, not a file that exists. It works
  across processes, and a crash cannot leave it behind.
- It is taken before planning, so nothing of ours changes between the check and
  the moves, and what is planned is what holds once the turn is taken, settings
  included. An edit of the settings file by hand takes no turn; a job goes on
  with what it planned with.
- Previews and the overview take no lock. An outdated preview is caught by its
  fingerprint.
- Asking whether a run goes on (`Jobs.going_on`) is about every program, and
  never gets a run refused.
- It holds for processes that share a data folder. A development run and the
  installed app do not.

## Two logs

| | Run log | App log |
| --- | --- | --- |
| Read by | The user, about one run | A developer |
| Holds | Every file of one tidy, publish or archive run | What the app did |
| Kept | For ever | 30 days |

Each run gets a log of its own, passed along as an argument. A run that moves
nothing has none; nor do rename and new batch, which either happened or did
not. Nothing reads a run log back. If undo or resume is ever wanted, it becomes
a journal with a fixed form, which it is not today.
