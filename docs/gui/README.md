# The GUI

The desktop window over the core. It replaced the old NiceGUI app, whose last
version is tagged `last-old-gui`. What the core offers it is in
[architecture.md](../architecture.md).

| Document | Holds |
| --- | --- |
| This page | What version one must do |
| [roadmap.md](roadmap.md) | The steps, in order |
| [screens.md](screens.md) | The screens and how they behave, with a [mockup](mockup.html) |
| [stack.md](stack.md) | What the GUI is built with, and what a trial showed |
| [structure.md](structure.md) | The parts of the GUI and their responsibilities |

Each design decision gets its own document here once it is agreed.

## Version one

**Goal:** take a shoot from "new batch" to "archived" without a terminal.

It must:

- show the darkroom, with counts and what needs attention
- create, rename, tidy, publish and archive
- show a preview before a change, with its clashes as a list
- show progress, and stop a run
- open a folder in the file manager, the cull app and the edit app
- open a batch's folder in the showroom and in the archive
- edit the settings, with the reason next to each bad value

The core already does almost all of this; [screens.md](screens.md) lists the
small things it must add. The rest is frontend work. If a screen seems to need
a new darkroom rule, the rule belongs in the core.

## Not in version one

- **Out of scope:** thumbnails. The cull app shows the photos.
- **Later:** the drop-off folder (sorting new files into batches). The core
  knows nothing about it, so it needs its own design.
- **Later:** albums and rclone, see [TODO.md](../../TODO.md).
