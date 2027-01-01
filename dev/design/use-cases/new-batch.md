# New batch

Starting a batch for a device. Module: `application/starting_batch.py`.

## Steps

1. The user gives a device, a date and maybe a title.
2. Build [the batch's name](../knowledge.md#batch) and its place,
   `DEVICE/YEAR/BATCH`.
3. Refuse a name that cannot be a folder's, a name already taken in that year,
   and a place that a link leads out of the darkroom.
4. Show the path, and whether the device is new.
5. Create the folders, `PUBLISH` included.

## Choices, and why

- **Only a new device needs a yes.** It is a folder at the top of the darkroom
  that every list shows from then on, so a typing mistake is worth one
  question. A new year folder is routine.
- **A device name that differs only in letter case is the existing device.**
  `phone` means `Phone`; for a batch's name the same likeness is a refusal.
- **One step**, so there is no progress, no stop and no run log.
