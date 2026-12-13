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
| F2 | The archive pre-check needs "what is publishable", which R8 forbids importing from publish | High | Valid | Open |
| F3 | Whether to confirm sits in the clients | Medium-high | Valid | Open |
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
