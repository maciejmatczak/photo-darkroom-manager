# Design analysis

A design exercise on the darkroom manager's core, following the process of
the field guide "Designing by Knowledge and Roles" (Ousterhout, with ideas
from DDD and hexagonal architecture where they help). The goal is a more
maintainable core, and learning, whichever way it turns out.

**Finished in December 2026.** The core is built as designed here. These
documents keep the reasons; [architecture.md](../architecture.md) describes the
code as it is and wins where they differ. Old module names and "today" in them
mean the code before the redesign. Open work is in [TODO.md](../../TODO.md).

We went in small steps and recorded decisions once they were settled. Code
and today's implementation are not inputs to the early phases: they describe
how the app is built, and these phases ask what it must do.

## Files

| File | Phase | Holds |
|---|---|---|
| [01-brief.md](01-brief.md) | 1 | What the app does, in the user's words |
| [02-context.md](02-context.md) | 2 | External systems, and the tags used in walkthroughs |
| [03-walkthroughs.md](03-walkthroughs.md) | 3 | One walkthrough per use case, with what each revealed |
| [knowledge.md](knowledge.md) | 4 | Living inventory of knowledge, updated in every phase |
| [05-ownership.md](05-ownership.md) | 5 | Who decides each piece, the grouping, change scenarios |
| [06-external.md](06-external.md) | 6 | Outside systems and where the boundaries go |
| [07-interfaces.md](07-interfaces.md) | 7 | What each piece offers its callers |
| [08-structure.md](08-structure.md) | 8 | Where each piece lives, the rules between them |
| [09-complexity-review.md](09-complexity-review.md) | 9 | The pen test, its findings and their fixes |

From Phase 5 on, the phases follow the design-by-knowledge-and-roles skill,
which merges the guide's "sort" and "group" phases into one: 5 ownership,
6 external systems, 7 interfaces, 8 structure, 9 complexity review.

## Status

| Phase | State |
|---|---|
| 1. Product brief | Done |
| 2. System context | Done |
| 3. Use-case walkthroughs | Done |
| 4. Knowledge inventory | Done |
| 5. Ownership | Done |
| 6. External systems | Done; the rclone check comes with M8 |
| 7. Interfaces | Done (7a-7k, reviewed; see "Phase 7 at a glance") |
| 8. Structure | Done (8a-8g: layout, naming, rules, contracts, composition root, guidance, migration path) |
| 9. Complexity review | Done (9a-9j): every finding settled |
| Migration (8g) | Done: M1-M7 merged, six contracts on, corrections recorded (8h-8n). M8 (rclone) comes after the GUI, see [TODO.md](../../TODO.md) |

## Working rules

- Use cases hold for any client (a stateless CLI or a long-running GUI).
  What follows from one client's lifetime is a design question for later.
- Decisions marked "easy to change" are change scenarios for Phase 5: the
  design is tested on how few modules each one touches.
- Use the domain's words. Design words (action, service, port) wait for the
  phases that decide them.

## Ideas parked along the way

What became of each; the open ones are in [TODO.md](../../TODO.md).

- **rclone for heavy file moves** (Phase 6): hand tidy, publish and archive
  moves to rclone as a subprocess, keeping them auditable without the app
  owning the movement. If adopted, rclone is a new external system: we hand
  it moves and read back a report. *Phase 6: moves get a port with an
  rclone adapter; adoption waits on whether rclone keeps the promises.*
  *Phase 9: rclone is the next feature after the redesign (M8), checked by
  the transfer contract suite.*
  *After M7 (the user's decision): postponed. The built-in transfer does
  the job, so the redesign merges back without M8, then the GUI is built;
  rclone comes after the app is usable.*
- **Settings vs runtime values seeded from settings** (Phase 7): depends on
  the client's lifetime, for example the log level. *Phase 7k: the log
  level belongs to the client, not to the core's settings.*
- **The "name after the domain" rule in AGENTS.md** (Phase 8): written
  before this analysis; check that its wording fits the architecture
  settled here. *Phase 8f: AGENTS.md is rewritten from
  `docs/architecture.md` at the end of the migration, with the naming of
  7a and 8b.*
- **Folders by role** (Phase 8): lay out `core` by architecture role
  (`domain`, `application`, `ports`, `infrastructure`, adapters, a
  composition root) so one `lint-imports` layers contract enforces it.
  Every folder must hold something real. *Phase 8a: adopted, inside a
  `core/` package with a narrow front door; `filesystem/` as the bottom
  layer.*
- **The insides of `cli/` and `gui/`** (when the frontends are rebuilt on
  the core): they follow their frameworks; Phase 8 stops at the core's
  front door.
- **The short `dr` command** (raised in Phase 9): it may not be the best
  name for the CLI's short alias. "Darkroom" itself stays: in this app it
  is the working area, with a strict definition, and the app keeps the
  name `photo-darkroom-manager` (darktable's editing view is also called
  "darkroom", which was considered and accepted).
- **A "Justified by" column** (Phases 6-8): each pattern names the cost it
  removes; anything kept only for practice is marked "exercise only".
  *Phase 9 (9i): applied; two ports are exercise only, kept knowingly.*

## Lessons learned

- **Code in the context anchors the design.** In Phase 7 the "new" publish
  interface matched today's implementation, which had been read earlier in
  the same session. When independent alternatives matter, design in a
  fresh context that holds only these docs; otherwise, keep an option only
  if its reasons hold against a real alternative.
- **A fresh reviewer finds what the authors cannot.** In Phase 9 a reviewer
  that read only these documents found twelve findings, six of them failed
  scenarios, mostly where a later checkpoint changed an assumption an
  earlier one still stated. It also made one reasoning error (F1), so each
  finding was weighed, not applied.
