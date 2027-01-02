# Rename

Changing a batch's date or title, for all its devices at once. Module:
`application/renaming.py`.

## Steps

1. The user gives a new date, a new title, or asks to drop the title, which a
   blank title does. What is not given stays.
2. Build the new name, and its place in the year folder of its date.
3. Refuse a name that is not valid, or that another folder or file has.
4. Show the old and the new path.
5. Rename the folder, creating the year folder if needed.

## Choices, and why

- **One rename covers every device**, as the batch's folder holds the name. This
  is a main reason for [the layout](../knowledge.md#darkroom-layout).
- **It changes the darkroom only.** An album or archive folder keeps its name.
  Following there is an
  [open question](../change-scenarios.md#3-a-rename-follows).
- **A taken name is a refusal, not a clash.** Batches are never merged by a
  rename.
- **Changing only the letter case is allowed.** Not every system can do that in
  one step; `filesystem/folders.py` hides it.
- **A folder rename is not a file transfer.** No data moves, it is one step,
  and rclone would add nothing. So it does not go through the transfer's port
  and has no run log.
- **A year folder left empty stays.** Removing it can be added as one more
  step.
