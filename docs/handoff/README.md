# Handoff to another development computer

Development moves from Windows to Linux now that the GUI is built (step B7).
This is what a new computer and a new session need and would not find
elsewhere in the repository. Delete this folder once the move is done and its
rules have a better home.

## Read first

1. [AGENTS.md](../../AGENTS.md): the rules for every session.
2. [BIG_PICTURE.md](../../BIG_PICTURE.md): the darkroom, showroom and archive,
   and what a photo is.
3. [TODO.md](../../TODO.md): what is open, in order.
4. [docs/gui/](../gui/README.md): the GUI's design and its roadmap. The ticks
   there say how far it is.
5. [docs/architecture.md](../architecture.md), before changing the core.

## Setting up

Follow [DEV.md](../../DEV.md#one-time-setup). What differs on Linux:

- The click-through tests need an installed Chrome, Chromium or Edge; they find
  it themselves.
- The app's window has never run on Linux. pywebview needs GTK or Qt there,
  and neither is chosen yet (TODO.md). Until then, start the server alone and
  use a browser: `uv run python -m photo_darkroom_manager.server`.
- Tests that need Windows are skipped. GitHub runs them
  ([DEV.md](../../DEV.md#ci)); until it has, a change to files, locks, paths
  or the window is not proven for Windows, where the app is used.
- Checking an installed package
  ([DEV.md](../../DEV.md#checking-an-installed-package)) needs Windows too.
  Releases don't: GitHub builds them from a pushed tag.

## What does not come with Git

| Left behind | Needed? |
| --- | --- |
| `.dev/`: settings, logs and sample darkrooms of development runs | No. They hold made-up files; make new ones on throwaway folders |
| Branches and worktrees of finished sessions | No, once they are merged into `dev` |
| The conversations | No. Decisions are in `docs/`, working rules below |
| Claude's memories | They may not show up on another computer, so the rules are repeated below |

## How we work

Design and answers:

- Architecture before technology. One decision at a time, each with a
  recommendation and plain words.
- Small tables for comparisons, a drawn diagram only for a complex flow, never
  ASCII diagrams. Mockups and other visual work are shown as artifacts.
- Before proposing design alternatives, say whether the code was read: it
  pulls every idea towards what exists. Offer a fresh context without it.
- Names must be understood on their own, private ones too.

Building:

- One session coordinates: it designs, writes the brief, checks the result
  and merges. Each build step runs in a session of its own, on a cheaper
  model (Sonnet 5.6, medium effort), in its own worktree cut from the working
  branch. Its brief is complete, as it knows no conversation.
- That session commits on its own branch. The coordinator reviews, merges
  locally (fast-forward when possible) and runs all checks. No pull request
  for such a step.
- The coordinator tries to break each step in the real app before calling it
  done: stop it, kill it, lock a file, use thousands of files, and compare all
  file contents before and after. Twice this found what the tests did not.
- Commits and pushes wait for the user's approval.

Limits:

- Development never touches real photos, nor the user's real settings, logs or
  data ([DEV.md](../../DEV.md#development-runs-are-isolated)).
- Files are created only in the worktree and the session's scratch folder;
  anywhere else, ask first.
- The user's own drives and photo programs are a private setup and not part of
  the plan. Starting a program stays generic: a command with placeholders,
  with nothing in the code about any particular program.

## Before leaving the old computer

- [x] The GUI is merged into `dev`, and `dev` is pushed.
- [x] The first release, 0.2.0, is made.
- [ ] It is installed on Windows and used there.
- [ ] `git branch --no-merged dev` and `git stash list` show nothing to keep.
      `gui` and the branches of its steps are listed but can go: their commits
      became one when the pull request was merged.
- [ ] This page is still true: the section on Linux above all.

## First steps on the new one

- [ ] Check out `dev`, cut a branch from it for the work, and set up.
- [ ] Run all checks in AGENTS.md. They should pass before anything changes.
- [ ] Take the next item in TODO.md: running on Windows and Linux alike. Its
      first step, tests on GitHub's Windows, comes before any other work.
