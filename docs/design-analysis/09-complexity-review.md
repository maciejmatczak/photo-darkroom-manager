# Phase 9: Complexity review

The design is pen-tested with Ousterhout's three symptoms of complexity:
change amplification, cognitive load and unknown unknowns. Failures go
back to the phase that owns them; each decision is recorded here and in
that phase's document.

## 9a. The fresh review

To avoid the anchoring noted in the [README](README.md)'s lessons, the
pen test was run by a reviewer in a fresh context that read only these
design documents and the review method: no code, no history.

**Scenarios:** the eight change scenarios of Phase 5, plus a new use case,
a crash mid-run, two runs at once, a CLI preview and run in two
processes, onboarding, and a bug hunt.

| # | Scenario | Verdict |
|---|---|---|
| 1 | Albums | Watch |
| 2 | Tidy tweak | Pass |
| 3 | Archive pre-check | Fail (F2) |
| 4 | Rename follows | Fail (F5) |
| 5 | Batch name gains a time | Watch |
| 6 | Devices from config | Watch |
| 7 | rclone | Watch |
| 8 | Add or drop a preview | Fail (F3) |
| 9 | New use case | Watch |
| 10 | Crash during an archive move | Fail (F4) |
| 11 | Two runs at once (GUI) | Fail (F7) |
| 12 | CLI preview, then run, in two processes | Fail (F1) |
| 13 | Onboarding: add a field to a clash | Watch |
| 14 | Bug hunt: a same-name check missed | Watch |

**Findings**, with the author's verdict:

| # | Finding | Severity | Verdict | Status |
|---|---|---|---|---|
| F1 | The CLI's preview round trip between two processes is undefined | High | Valid | Fixed (9b) |
| F2 | The archive pre-check needs "what is publishable", which R8 forbids importing from publish | High | Valid | Fixed (9c) |
| F3 | Whether to confirm sits in the clients | Medium-high | Valid | Fixed (9d) |
| F4 | A crash between swap-in and removing the source leaves the file in both places; temp files unpromised | Medium | Valid | Fixed (9e) |
| F5 | Rename following into the archive contradicts "the archive only grows"; the showroom rename is a merge | Medium | Valid | Fixed (9f) |
| F6 | The cleanup on the transfer port is justified by rclone, which adds nothing for a local folder | Medium-low | Partly | Decided (9i): kept on the port |
| F7 | Two runs at once has no owner once the job slot goes | Medium | Valid | Fixed (9g) |
| F8 | Availability is combined in the clients; an offline NAS blocks darkroom-only use cases | Medium | Valid | Fixed (9h) |
| F9 | About 13 types have no file; the front door's exports are incomplete | Medium | Valid | Fixed (9j) |
| F10 | Patterns not justified by a stated requirement (settings and run log ports, rclone before adoption) | Low-medium | Partly | Decided (9i) |
| F11 | A new setting touches four or five files | Low | Valid | Fixed (9j) |
| F12 | Small contradictions between the documents | Low | Valid | Fixed (9j) |

The reviewer also listed what holds: one tidy recipe for the mark and the
run; a core with no state between calls; typed previews and reports in
the user's words; folder-level contracts with `exhaustive`; decisions
designed twice, and a migration gated by contract tests.

## 9b. F1: the preview's round trip between two processes

A CLI previews in one process and runs in another. Nothing survives
between them except what the user carries on the command line: the path,
the fingerprint and the choice.

```
$ dr tidy Phone/2024/2024-05-01-Trip
  Photos to tidy: 214   Videos: 12   Clashes: 2   Left alone: 1
  To run it:  dr tidy Phone/2024/2024-05-01-Trip --confirm 3fa9c2b1e04d

$ dr tidy Phone/2024/2024-05-01-Trip --confirm 3fa9c2b1e04d --skip-clashes
```

**`run` takes the request and the fingerprint, not a preview:**

```python
class Tidying:                                  # application service
    def prepare(self, path: DarkroomPath) -> TidyPreview: ...
    def run(self, path: DarkroomPath, agreed: Fingerprint,
            choice: StopOrSkip, watch: RunWatch) -> TidyReport:
        plan = self.recipe.plan(path)
        if fingerprint(plan) != agreed:
            raise PlanChanged(path)
        ...
```

```python
preview = core.tidying.prepare(path)                       # GUI
report = core.tidying.run(path, preview.fingerprint, choice, watch)

report = core.tidying.run(args.path, Fingerprint(args.confirm),
                          args.choice, ConsoleWatch())     # CLI, 2nd run
```

| Option | Verdict |
|---|---|
| `run` takes the request and the fingerprint | Chosen: exactly what can cross a process boundary, so both clients use one call |
| Keep `run(preview)`; the CLI rebuilds a preview from the path and fingerprint | Rejected: a preview with invented counts is an object that lies |
| Save the preview to a file between the commands | Rejected: state on disk that goes stale and needs cleaning, to carry a 12-character token |

Decided:

- **Every command use case has a fingerprint**, rename and new batch too
  (7g said a fingerprint only stands in for a plan too large to send;
  across processes even two paths must be sent, and the fingerprint is the
  cheapest form). It also catches `new_device` flipping between the two
  commands. `run` takes what was asked plus the fingerprint:
  `renaming.run(path, change, agreed)`,
  `starting_batch.run(device, date, title, agreed)`.
- **The use case still owns the preview**: a fingerprint comes only from
  `prepare`; a made-up one fails with `PlanChanged`. The check moves from
  a type to a value.
- **`Fingerprint`** is a small value type, short enough to type (12 hex
  characters), exported from the front door.
- The reviewer's reasoning had one gap: re-preparing in the second process
  "proves nothing" only if nothing is carried over; the user carries the
  fingerprint, which proves the plan now is the plan agreed.
- Changed: 7a (shape and its reasons), 7c, 7d, 7e, 7f (`run`), 7g and 7h
  (fingerprint added), 7i (caller), "Phase 7 at a glance".

## 9c. F2: the archive pre-check and publish's rule

"Unpublished files in `PUBLISH`" are the files directly in the batch's
`PUBLISH` whose names are not yet in the showroom, ignoring letter case:
exactly publish's `new` group. What two use cases share is not only "what
is publishable" but the whole publish plan of a batch.

**Publish gets a recipe, as tidy has one:** a domain service builds the
plan; the use case turns it into a preview.

```python
class PublishRecipe:                     # domain service
    def plan(self, batch: Batch) -> PublishPlan: ...
        # files directly in PUBLISH, compared with the showroom by the
        # shared same-name rule: new, clashes, left alone


class Publishing:                        # application service
    def prepare(self, path: DarkroomPath) -> PublishPreview:
        batch = self.darkroom.batch_at(path)
        return PublishPreview.of(self.recipe.plan(batch))


class Archiving:                         # application service, scenario 3
    def _plan(self, path: DarkroomPath) -> ArchivePlan:
        folder = self.darkroom.folder_at(path)
        unpublished = self.publish_recipe.plan(folder.batch).new
        ...                              # a warning group on the preview
```

| Option | Verdict |
|---|---|
| A domain `PublishRecipe` building `PublishPlan` | Chosen: one place for the rule; both use cases ask it |
| `Darkroom.publishable(batch)` returns files; each use case compares with the showroom | Rejected: the comparison twice, and the warning drifts from publish |
| The client calls publish's `prepare` and shows its `new` beside the archive preview | Rejected: two use cases combined in the client (as F3, F8) |

Decided:

- **`PublishPlan` and `PublishClash` move to `domain/publish_recipe.py`**,
  beside `TidyPlan` and `TidyClash`: a type lives with whoever builds it
  (8b). This also settles scenario 13: both recipes' clashes now sit in
  the domain.
- **This partly undoes 7e's correction.** "What is publishable" still
  belongs to publish (the same owner); it lives one layer down because a
  second use case needs it (R8). The knowledge inventory gains archive as
  a reader.
- **Scenario 3 re-scored**: adding the pre-check touches `Archiving` (the
  warning group), one line in `compose`, and the clients' display, which
  any design needs for a new warning. About five places become two plus
  the display.
- When built, the pre-check applies only when the archived folder contains
  the batch's `PUBLISH` (the batch itself, or `PUBLISH`). `Archiving` then
  depends on the showroom through the recipe: downward, never sideways.
- Changed: 7b, 7e, 7f, "Phase 7 at a glance"; 8a, 8b, 8e; the knowledge
  inventory.

## 9d. F3: who decides whether the user is asked

Phase 5 already decided it: "which use cases show what will happen and
wait for the user" is a policy owned by each use case. 7h's caller code
had put it in the clients, with the GUI and the CLI disagreeing.

**The preview says it; clients follow it.**

```python
@dataclass(frozen=True)
class NewBatchPreview:
    path: DarkroomPath
    new_device: bool
    batch: Batch
    fingerprint: Fingerprint
    needs_confirmation: bool             # set by the use case: new_device
```

```python
preview = core.starting_batch.prepare(device, date, title)          # GUI
if preview.needs_confirmation and not dialog.confirm(preview):
    return
report = core.starting_batch.run(device, date, title, preview.fingerprint)
```

```python
preview = core.starting_batch.prepare(args.device, args.date, args.title)
if preview.needs_confirmation and not args.confirm:                 # CLI
    print(render(preview))
    print(f"To run it: ... --confirm {preview.fingerprint}")        # F1
    return
report = core.starting_batch.run(..., args.confirm or preview.fingerprint)
```

| Option | Verdict |
|---|---|
| The preview says `needs_confirmation`; clients always follow it | Chosen: the policy stays in the use case; adding or dropping a confirmation changes one value (scenario 8: one module) |
| A use case without confirmation offers one call instead of two | Rejected: the interface changes shape, so both clients change |
| Clients keep a table of which commands to confirm | Rejected: the leak itself, which today's CLI has (Phase 5) |

The policy, in one place:

| Use case | Asks first when |
|---|---|
| Tidy, publish, archive | There is anything to move |
| Rename | The name changes |
| New batch | A new device would be created |

Decided:

- **The shape is always two calls**, even when no question is asked: the
  client calls `prepare`, then `run` at once. Dropping a confirmation is
  `needs_confirmation = False`, not a different method (7a refined).
- **"Nothing to do" needs no client logic.** `needs_confirmation` is false
  and `run` does nothing, returning a report that says so ("already tidy",
  "nothing to change"): the empty case is defined out of existence.
  Rename's `unchanged` stays as data for display; no client branches on
  it.
- **The user may say yes in advance; a client may not.** A `--yes` flag is
  the user's decision. The front door's docstring states the rule (8c).
- Changed: 7a, every preview in 7c to 7h, the callers in 7g and 7h, 7h's
  decided bullet, 8c.

## 9e. F4: a crash in the middle of a move

The file transfer moves a file in four steps; a crash can land between
any two.

| Crash after | What is on disk | Before this fix | Needed |
|---|---|---|---|
| 1. Copy to a temp file | A partial temp at the target | Unpromised: Immich could index it | A temp name nothing indexes, and cleanup |
| 2. Check | A complete temp | The same | The same |
| 3. Swap in (atomic rename) | The file at the target and the source, identical | The next run sees a clash; archive can only stop or skip, so the file is stuck | Finish the move |
| 4. Remove the source | Done | | |

Tidy is safe already: it moves within one drive, one atomic rename. The
risk is publish and archive, which copy to the NAS.

Decided:

- **An identical target is a finished move.** When the target exists with
  the same content as the source, an earlier run was interrupted after the
  swap-in; finishing it means removing the source. A promise of the
  `FileTransfer` port, kept by both adapters (`rclone move --checksum`
  already deletes the source of an identical target):

  ```python
  """FileTransfer done by the app itself: copy, check, swap in, remove.

  Promises: a file never appears half-written at its target; an identical
  target means an interrupted move, finished by removing the source; any
  other target taken since the preview is a Failure, never an overwrite
  (unless Move.replace); stops only between files.
  """                                      # adapters/builtin_transfer.py
  ```

- **The plan sees it first, so the preview tells the user.** For a name
  that matches at the target, `PublishRecipe` and `Archiving._plan` compare
  content too (`filesystem.same_content(a, b)`: size, then a hash).
  Identical files form an "already there" group, no longer clashes:

  | Need | Kind | Detail |
  |---|---|---|
  | Already there: an earlier run was interrupted | Normal | A count; the run removes these darkroom copies |

  "Already there" is honest here because the content was compared; 7e
  rejected "already published" when it rested on a name alone. Only files
  whose names match are read, so a big archive costs a few reads.
- **Temp files are hidden, unindexable, and cleaned by their owner.** The
  name is `.IMG_1.jpg.partial-<run id>`: a leading dot and no image
  extension, so Immich and the backups skip it, and it never carries the
  target's name. It sits in the target folder, because a rename is atomic
  only within one drive. Before writing into a folder, the transfer
  removes leftover `.partial-*` files there and records each in the run
  log; safe because runs do not overlap (F7).
- **Declined: a "repair" command, or flagging "the last run was
  interrupted".** With the two rules above the next ordinary run repairs
  everything; there is nothing for the user to do.
- The move is now idempotent: running it again after any crash gives the
  right result, with no journal and no recovery path.
- Changed: 7d, 7e, 7f; 8a, 8b, 8f; the knowledge inventory (two rules).

## 9f. F5: rename following into the showroom and archive

A future feature (scenario 4), but 7g claimed it would touch only
`Renaming`. Three things contradicted that: the archive's promise ("it
only grows"), the showroom's shared batch folders (a rename can be a
merge), and the NAS going offline partway.

**The archive's promise, restated as the guarantee it protects.** The
archive holds source material and is backed up: what matters is that it
never loses a file and never overwrites one. A rename does neither.

| Option | Verdict |
|---|---|
| The archive is reorganised by moves, never by replacing | Chosen (the user's decision) |
| The archive keeps the old name | Rejected: breaks "a batch's name is shared across areas"; a batch could no longer be found there by its current name |
| Each rename asks which areas follow | Rejected: a question with no good default, on every rename |

The Phase 2 promise becomes: never loses or replaces a file; may be
reorganised by moving.

Decided, for when the feature is built:

- **In each area, a folder rename when possible, a merge when not.** The
  showroom's layout is `YEAR/BATCH/DEVICE`, so renaming device A's batch
  moves only `YEAR/OLD/A` to `YEAR/NEW/A`; other devices stay under `OLD`.
  If the new folder does not exist: one atomic rename (`folders`). If it
  does: a per-file transfer into it, with clashes and stop or skip, never
  replace, as archive already merges.
- **The other areas first, the darkroom last.** The darkroom name is the
  batch's id. If the NAS fails partway, the batch keeps its old name, and
  running the rename again finishes it: files already moved are identical
  at their targets, so they are "already there" (9e). No journal, no undo.
- **Unreachable areas are checked first**: with the NAS offline, the
  rename refuses before starting rather than failing halfway (with F8's
  split between configured and reachable).
- **The run log earns its place**, as 7g expected: a run across areas can
  stop partway.
- **Scenario 4 re-scored**: `Renaming` (the plan across areas, the order,
  the run log) and the clients' display of the new groups. Everything else
  exists: `path_for` in each area, the file transfer, `folders.rename`,
  `same_content`.
- Changed: Phase 2 (the archive's promise), 7g, the knowledge inventory.

## 9g. F7: two runs at once

Once the job slot goes (8g), nothing stops changing runs from
overlapping:

| Overlap | Harm |
|---|---|
| Archive and tidy on the same batch, in two GUI threads | Two plans honoured against a disk the other is changing |
| `dr archive` in one terminal, `dr tidy` in another | The same across two processes; an in-process guard cannot see it |
| The temp cleanup (9e) during another run | It deletes the other run's half-copied temp, and that file fails |
| Settings saved mid-run | Already safe: the running core keeps its own settings (7k) |

| Option | Verdict |
|---|---|
| The client serialises runs | Rejected: two terminals are two clients, neither aware of the other |
| A lock inside `Core`, in memory | Rejected: misses a second process; a settings rebuild makes a new `Core` with a new lock |
| A lock file held by each changing `run`, across processes | Chosen |

```python
class Archiving:                                # every command use case
    def run(self, path, agreed, choice, watch) -> ArchiveReport:
        with self.run_lock.held("archive"):     # RunInProgress if taken
            plan = self._plan(path)             # plan and check under it
            if fingerprint(plan) != agreed:
                raise PlanChanged(path)
            ...
```

Decided:

- **An OS file lock** (`msvcrt.locking` on Windows, `fcntl` on POSIX), not
  a "lock file exists" check: the OS releases it when the process dies, so
  a crash never leaves a stale lock, and the next run still repairs
  everything (9e).
- **`filesystem/run_lock`, no port**: an OS fact with nothing to swap;
  tests use real temporary folders. `compose` builds one
  `RunLock(app data dir)` and gives it to the five command use cases.
- **Taken first, before planning again**: the fingerprint check happens
  under the lock, so nothing changes between the check and the moves.
- **Only changing runs lock.** `prepare` and `Overview` do not; a preview
  made during a run may be out of date, and the fingerprint catches it.
- **The refusal says who holds it**: `RunInProgress(action, since)`. The
  GUI still disables its buttons during a run: a nicety, not the
  guarantee.

## 9h. F8: availability, and an offline NAS

**One availability query.** Clients combined `kind.allows(...)` with
`culling_enabled` themselves; a third condition would change both
frontends. The service that answers "what does the user see" answers this
too:

```python
class Overview:                                 # application service
    def actions(self, folder: FolderView) -> frozenset[Action]: ...
        # what the kind allows, minus what is not configured

for action in core.overview.actions(folder):    # GUI menu, CLI help
    menu.add(action)
```

**Configured, split from reachable.** An offline NAS made the whole app
"not ready", tidy, rename and new batch included, which touch only the
darkroom.

| Question | Checked | Effect |
|---|---|---|
| Configured: set, and no areas overlap | At set up (`SettingUp.check`) | Required for "ready" (walkthrough 1) |
| The darkroom is reachable | At set up and at build | Required: it is the working area |
| The showroom or archive is reachable | At `prepare`, by the use case that needs it | `AreaUnreachable(area)`, refusing that use case only |

Decided:

- **Reachability is not checked when menus are drawn**: a `stat` on an
  offline SMB share can hang for seconds. `actions()` stays cheap (the
  kind and the settings); an offline NAS shows as a clear refusal when the
  user asks to publish or archive. Rename-follow (9f) uses the same check
  before it starts.
- `culling_enabled` and `editing_enabled` stay inside `Opening`; clients
  ask `Overview.actions` instead.
- Changed: 7a, 7i, 7j, 7k, "Phase 7 at a glance"; walkthrough 1; 8a, 8b,
  8c, 8e; the knowledge inventory.

## 9i. F6 and F10: which patterns earn their place

The "Justified by" column parked in Phase 6, applied to the finished
design. rclone is the next feature after the redesign, which is a real
requirement, not speculation.

| Pattern | Justified by | Verdict |
|---|---|---|
| `FileTransfer` port | Testing failures (a crash mid-run, a target taken since the preview, cancelling), hard to stage with real folders and easy with a fake; rclone, next | Keep |
| `ExternalApps` port | Tests never start real programs; differences between operating systems | Keep |
| `SettingsStore` port | Hides the file's format and location; a plain module would too, and tests could use a temporary file | Exercise only: kept for consistency (without it `SettingUp` would import an adapter, breaking R5) |
| `RunLog` port | Hides where logs go and how the isolated logger is built; a temporary folder works in tests | Exercise only, as above |
| `TransferKind` in `Settings` | rclone, the next feature | Keep |
| `RcloneTransfer` | rclone, the next feature | Built right after the redesign (M8) |
| Seven role folders, six contracts | The redesign's goal: a core independent of the GUI, enforced, not just stated | Keep: no runtime cost |
| `DarkroomPath`, `Fingerprint`, `filesystem/` | Relative vs full paths (7b); the round trip between processes (9b); the medium below the domain (Phase 6) | Keep |

Decided:

- **F6: `remove_empty_folders` stays on the port.** With rclone as the
  transfer, archive's cleanup is part of the move (`--delete-empty-src-dirs`,
  or `rclone rmdirs` for the separate method). Tidy and publish never prune:
  only archive calls the cleanup. 7g's rule gains one sentence: removing the
  folders a transfer emptied is part of that transfer.
- **The port's promises become a contract test suite**, one set of tests
  that every `FileTransfer` adapter must pass (an identical target finishes
  the move; a taken target is a failure, not an overwrite; cancelling leaves
  nothing half-written; ...). `BuiltinTransfer` passes it in M3; the rclone
  adapter is done when it passes too.
- **No spike now.** Whether rclone keeps every promise (Phase 6, still
  open) is answered by the contract suite when the adapter is built. The
  port already takes the whole list of moves, which suits one rclone call
  with `--files-from`. Known risk: if rclone cannot keep a promise, the
  port's promise or the adapter's plan changes then.
- **The rclone adapter comes after M6**: the redesign stays a pure
  refactor, checked by the `contract` tests; rclone is the first feature on
  the new core. It lives in `adapters/rclone_transfer.py`, with its small
  process wrapper inside (8c).
- **"Exercise only" is a label, not a removal**: the parked column's
  purpose was to know which patterns carry weight. Two ports do not, and
  are kept knowingly.

## 9j. F9, F11, F12: the cleanup pass

No decision changes here; each fix makes the documents agree with what was
decided.

**F9: a home for every type.** One new domain file, `domain/runs.py`,
holds the vocabulary several use cases share (R8 puts it below them): the
choices `StopOrSkip` and `StopSkipOrReplace`, `Failure`, `LeftAlone`,
`PlanChanged`. Every other type joins a file that exists:

| Type | Home |
|---|---|
| `BatchFolder`, `NotABatch`, `NameTaken` | `domain/darkroom` |
| `DarkroomPath` | `domain/darkroom_path` *(corrected in 8h)* |
| `BatchDate`, `NameChange`, `InvalidName` | `domain/batch`; `darkroom` re-exports `InvalidName` *(corrected in 8h)* |
| `Counts`, `FolderKind`, `Action` | `domain/folder_view` |
| `TemplateBroken` | `domain/command_template` |
| `TransferKind`, `AreasOverlap`, `AreaUnreachable`, `NotReady` | `domain/settings` |
| `TransferResult`, `TransferFailure` (8h), `RunWatch` | `ports/file_transfer` |
| `RunLogger` | `ports/run_log` |
| `AppFailed` | `ports/external_apps` |
| `RunInProgress` | `domain/runs`; `filesystem/run_lock` raises `LockHeld` *(corrected in 8h)* |
| `Refusal`, the base of every refusal | `domain/refusal` *(8h)* |
| `NotConfigured`, `NoImageFound` | `application/opening` |
| `Setting`, `NOT_SET_UP`, `SetupState` | `application/setting_up` |

The front door's export list is made complete (8c).

**F11: a new setting touches fewer files.** `YamlSettingsStore` reads and
writes `Settings` field by field, so a plain new field needs no adapter
change. A new setting touches `Settings`, its check if it has a rule, and
the one line in `compose` that passes it on: two or three places, not four
or five.

**F12: the small contradictions.**

| # | Contradiction | Fix |
|---|---|---|
| 1 | The `tidy_recipe` docstring: "never touches the disk", but it reads it | "never changes the disk" (8f) |
| 2 | 8f puts a new folder kind in `folder_view` only; recognition lives in `darkroom` | The row names both (8f) |
| 3 | 8a's options table still says "two layers contracts, one forbidden" | A note: six contracts since 8d |
| 4 | `build_core` accepts settings nobody checked | The rules (overlap, a reachable darkroom) move to `Settings.problems()` in the domain; `SettingUp` uses it, and `build_core` refuses with `NotReady` (7k, 8e) |
| 5 | Clashes and `LeftAlone` hold full `Path`s; 7b says darkroom paths reaching clients are `DarkroomPath` | Darkroom-side paths in previews and reports become `DarkroomPath`; showroom and archive paths stay full (7b). Plans keep full paths for the transfer; `darkroom.id_of(path)` turns them back for reports. `PublishClash.replacing(darkroom)` builds its full-path `Move` (7e, 7f) |
| 6 | Whether `ArchivePlan.moves` excludes clashing and blocked files | Stated: it does, as publish's `new` (7f) |
| 7 | Overview needs "is this folder untidy?"; the list had no such call | `TidyRecipe.is_untidy(path)`, the same recipe as the run (walkthrough 2) |

`Darkroom` was noted as close to a "god" service: its eight methods all
answer questions about the darkroom's layout, one piece of knowledge. It
is deep, not scattered; if it grows, it becomes a `domain/darkroom/`
package (8b).

With this pass every finding is settled, and Phase 9 is done.
