# Product

## Problem

Photos and videos from several devices go through three places: the darkroom,
the showroom and the archive. Moving them by hand is:

- **slow:** each place has its own folder layout
- **risky:** a file gets overwritten, or a move dies halfway over the network
  and nobody knows what moved
- **opaque:** nothing shows what is untidy, waits to be published or is left to
  archive

## Users

One photographer at a PC, often with the showroom and archive on a network
drive. They use the window or the command line. The command line also serves
scripts and agents, so it never waits for input and can answer in JSON.

## Use cases

They are listed in [the overview](README.md#use-cases). Following and stopping
a run are part of tidy, publish and archive, not goals of their own.

Every use case that moves files shows first what will happen, does exactly
that, can be stopped, and reports what moved, what did not, and why.

## Assumptions

- One user, one darkroom, one showroom, one archive.
- Files only leave the darkroom; they never come back.
- A batch is one event. Each device's part of it is worked on and finished on
  its own.
- There is no undo. Safety comes from previews and from refusing clashes.
- Nothing is stored beside the photos. The folders are the only truth, so the
  user can change them with any program.

## Not its job

- Culling and editing: other programs do them, and the app starts those.
- Cataloguing, showing photos as thumbnails, and backups.
- Deciding what stage a batch is in. The app shows counts from the disk and
  imposes no workflow.
- Migrating a darkroom from an older layout.
- Any particular drive or photo program. Starting one stays a command with
  placeholders.

Moving new files into a batch is done by hand today; see
[todo.md](../todo.md).
