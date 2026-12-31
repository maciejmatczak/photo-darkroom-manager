# Test fixtures

A small darkroom, showroom and archive on disk. Tests copy them to a temporary
folder first (the `photo_setup` fixture in `tests/conftest.py`), so nothing
here changes. `create_test_data_fixtures.py` writes them again if they are
lost.

```text
darkroom/DEVICE/YEAR/BATCH/
showroom/YEAR/BATCH/DEVICE/
archive/YEAR/BATCH/DEVICE/
```

The only device is `Camera`. Files are empty, except one in the archive that
must differ from its namesake in the darkroom. A `.gitkeep` holds a folder Git
would drop; tests remove them.

## Batches in `darkroom/Camera/2026/`

Some folder names say "will fail" or "overwrite": they are older than the
present rules. The table says what happens now.

| Batch | What the core does |
| --- | --- |
| `2026-03 publish basic success` | Publishes 3 files |
| `2026-03 publish will overwrite conflicts` | The showroom has the same file already: publishing only removes ours |
| `2026-03 publish will fail missing publish dir` | Nothing to publish |
| `2026-03 publish will fail empty publish dir` | Nothing to publish |
| `2026-03 publish will fail publish has subdir` | Publishes the file, leaves the folder `nested/` alone |
| `2026-03 tidy basic moves jpg and xmp` | Moves 3 files to `PHOTOS/`, a sidecar with its photo |
| `2026-03 archive basic success` | Archives 4 files, subfolders included |
| `2026-03 archive will fail on conflict` | One clash: the archive has other content under that name |
