# New batch

Starting a batch, or adding devices to one. Module:
`application/starting_batch.py`.

## Steps

1. The user gives a date, maybe a title, and one device or more. Or they choose
   a batch that exists, and the devices to add. With no device named, it is the
   main device; an empty choice of devices is none, and refused.
2. Build [the batch's name](../knowledge.md#batch) and its place, `YEAR/BATCH`.
3. Refuse a name that cannot be a folder's, no device at all, a file where a
   folder must go, and a place that a link leads out of the darkroom.
4. Show which folders are missing, and which devices are new.
5. Create what is missing. Each new device's folder gets a `PUBLISH`.

## Choices, and why

- **Starting and adding are one request.** Both make the folders that are
  missing. Asking for what is there already changes nothing.
- **A new device needs a yes**, as it may be a typing mistake. A new year folder
  is routine.
- **So does a device for a batch that exists.** The user may have taken the name
  for a free one.
- **A new device joins the settings when they name any**, or its folder would be
  a project folder. The use case knows no settings, so it only reports this
  (`joins_settings`). The client then calls `SettingUp.add_devices`.
- **While the settings name no device, none is stored.** The first name in the
  list would turn all other devices' folders into project folders.
- **A device name that differs only in letter case is the existing device.**
  `phone` means `Phone`.
- **One step**, so there is no progress, no stop and no run log.
