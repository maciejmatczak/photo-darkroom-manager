# Changing files

How every change to the disk is agreed to and made safe. What each use case
adds is in [its own document](README.md#use-cases).

## Two calls: prepare, then run

1. **`prepare`** reads the disk, changes nothing, and returns a preview.
2. The client shows it, and asks the user if the preview says so.
3. **`run`** is given the same request again and the preview's fingerprint. It
   plans again, and works only if the plan is still the one agreed to.

Nothing else passes between the two calls, so they may happen in two processes:
the command line previews in one and runs in the next (`--confirm`). That is
also why `run` is not given a function that asks the user.

**The fingerprint** is a short digest of the whole plan: every file to move,
every clash, every file left alone. Counts would not do, as they can stay equal
while the files change. It is stored nowhere. If it no longer fits, the run is
refused (`PlanChanged`) before anything changes.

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
message says why in words for the user. A **failure** happens during the work:
it is in the report, with the file and the reason, and the file stays where it
was. One failed file does not stop the others.

The report of a run that moves files says how it ended, as a value
(`Outcome`): done, stopped (the user stopped it and files were not reached), or
failed (some files could not be moved). Stopped wins over failed. Frontends put
it in their own words.

## Clashes

A clash is a file whose name is taken at the target by other content. Names are
compared by the [same-name rule](knowledge.md#facts-about-operating-systems).
One choice covers all clashes of a run. With Stop, a run that has clashes, or
for archive blockers, is refused (`StoppedOnClashes`).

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

The client gives a run a watch (`RunWatch`). It is told each file before the
work on it begins, and is asked between files whether to stop. A file is never
interrupted in the middle. `run` simply blocks; a client that must stay alive
calls it on its own thread.

A report lists what moved, was skipped, failed and was not reached, and these
add up to what the preview showed. It also names the folders to read again
(`changed`).

## One run at a time

Every changing run, and every change of the settings, holds one lock. A second
one is refused (`RunInProgress`) with what is running and since when.

- The lock is a file lock of the system, not a file that exists. It works
  across processes, and a crash cannot leave it behind.
- It is taken before planning again, so nothing of ours changes between the
  check and the moves.
- Previews and the overview take no lock. An outdated preview is caught by its
  fingerprint.
- Asking whether a run goes on (`core.run_status`) never gets a run refused.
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
