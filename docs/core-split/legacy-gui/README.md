# Legacy GUI (reference only)

The NiceGUI app as it was before the core split, parked here for reference
until the new GUI is built.

- Not source code: excluded from the package, ruff, ty and pytest. It is not
  kept working and will drift from the core; that is expected.
- `gui/` was `src/photo_darkroom_manager/gui/`; `tests/test_gui.py` was
  `tests/test_gui.py`. Imports still name the old modules
  (`manager.DarkroomManager`, `settings.Settings`).
- To run the original app, install the tag `last-old-gui`; see "The old
  graphical app" in the [README](../../../README.md).
- The new GUI is a thin frontend over `core`, with this as the reference for
  its look and behaviour.
