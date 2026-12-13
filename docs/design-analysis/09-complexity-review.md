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
| F4 | A crash between swap-in and removing the source leaves the file in both places; temp files unpromised | Medium | Valid | Open |
| F5 | Rename following into the archive contradicts "the archive only grows"; the showroom rename is a merge | Medium | Valid | Open |
| F6 | The cleanup on the transfer port is justified by rclone, which adds nothing for a local folder | Medium-low | Partly | Open |
| F7 | Two runs at once has no owner once the job slot goes | Medium | Valid | Open |
| F8 | Availability is combined in the clients; an offline NAS blocks darkroom-only use cases | Medium | Valid | Open |
| F9 | About 13 types have no file; the front door's exports are incomplete | Medium | Valid | Open |
| F10 | Patterns not justified by a stated requirement (settings and run log ports, rclone before adoption) | Low-medium | Partly | Open |
| F11 | A new setting touches four or five files | Low | Valid | Open |
| F12 | Small contradictions between the documents | Low | Valid | Open |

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
