# Knowledge

Every rule the core holds, and the one module that owns it. To change a rule,
change that module; if a second module has to change too, the rule has leaked.

Modules are in `src/photo_darkroom_manager/core/`. The kind says how a rule may
change:

- **Rule:** true by how the darkroom works. Changing it changes the product.
- **Policy:** a choice that could well be different; expect it to change.
- **Format:** how something is written and read back.

## Darkroom layout

Owner: `domain/darkroom.py`

| Knowledge | Kind |
| --- | --- |
| The layout is `YEAR/BATCH/DEVICE` | Rule |
| A folder's kind follows from its position and its name. Anything that breaks the layout is unrecognised, never guessed | Rule |
| `PUBLISH`, `PHOTOS` and `VIDEOS` count in any letter case, and an existing one is used as it is spelled | Rule |
| `PUBLISH` counts only directly in a device's folder; `PHOTOS` and `VIDEOS` also in its subfolders | Rule |
| One of these three directly in a batch is unrecognised: it belongs in a device's folder | Rule |
| A batch sits in the year folder of its date; under another year it is not a batch | Rule |
| A folder in a batch is a device's when the settings name that device. Any other is a project folder | Policy |
| While the settings name no device, every folder in a batch is a device's | Policy |
| A device may not be called `PUBLISH`, `PHOTOS` or `VIDEOS` | Rule |
| A new device's folder gets a `PUBLISH` folder | Policy |
| A path is refused when it leads out of the darkroom; creating a batch also follows links to check it | Rule |

**Why the event is on top.** A photo has an event and a device, and folders can
put only one first. The event is what gets named and renamed: with devices on
top, one event would be a batch to create and rename for each device. The price
is that other devices are in the way of the main camera's work. The app's
[device filter](gui/screens.md#one-device-alone) solves that.

**Any other way to see things is a view in the app.** If a view is missing, add
it there; don't move the folders.

**A project folder** belongs to another program, like a video project. It is
shown, counted as one, and archived with its batch. Nothing in it is tidied,
published, culled or edited.

A folder is named to the core by its path inside the darkroom
(`domain/darkroom_path.py`). The same id works in the window, on the command
line and in a second process. Full paths are for the disk only.

## Batch

Owner: `domain/batch.py`

| Knowledge | Kind |
| --- | --- |
| A batch is one event, for all devices: a date and an optional title | Rule |
| Its name is `YYYY-MM[-DD][ title]`, built and read back in one place | Format |
| A rename with a blank title removes the title | Policy |
| A title holds letters of any language, digits, spaces, hyphens and underscores | Policy |
| A typed title is stored in composed Unicode form, so one title always makes one name | Rule |
| A device's name must work as a folder's name on every system | Rule |

Files directly in a batch have no device (`domain/no_device.py`). They are
counted, shown and left to the user: no action moves them, as nobody can say
whose they are.

## The user's devices

Owner: `domain/device_names.py`

| Knowledge | Kind |
| --- | --- |
| They are one line of names with commas between them, each there once | Format |
| The first is the main device | Policy |
| A new batch with no device named is for the main device (`application/starting_batch.py`) | Policy |
| A list with a wrong name in it is refused, never partly used | Rule |

Guessing what a wrong list means would turn a device's folder into a project
folder, or the other way round, and then the wrong things would move.

## Showroom and archive layout

| Knowledge | Kind | Owner |
| --- | --- | --- |
| A batch is published to the album `YEAR/ALBUM`, named after the batch | Policy | `domain/showroom.py` |
| A batch's devices share its album, with no folder per device | Rule | `domain/showroom.py` |
| What else a device's or project folder's batch holds, said with a plan | Rule | `domain/darkroom.py` |
| A batch is archived at `YEAR/BATCH`, and the folders in it stay as they are | Rule | `domain/archive.py` |

An album has no device folders so that it can be looked at as one folder. The
price is that two devices can want the same file name; that is a clash for the
user to settle. The archive keeps devices apart, so this cannot happen there.

## Photos and other files

Owner: `domain/media.py`

What a photo, a video, a sidecar and any other file is, is written for users in
[the idea](../../docs/idea.md#what-a-photo-is), and that text is the
definition. The extension lists are in the module.

All image formats are equal because a raw file and its JPEG are one picture to
the photographer. Counting files instead would show two.

## Tidiness

Owner: `domain/tidy_recipe.py`

| Knowledge | Kind |
| --- | --- |
| Only what is in a device's folder is tidied | Rule |
| A photo belongs in `PHOTOS` and a video in `VIDEOS`, in the folder it is in | Policy |
| In the wrong one of the two, it goes to the sibling | Policy |
| Every subfolder gets `PHOTOS` and `VIDEOS` of its own, also one inside a bucket | Policy |
| `PUBLISH` is never tidied | Rule |
| A photo or video moves whole, with its sidecars, or not at all | Rule |

One recipe answers both "how much is untidy?" and "what will move?", so the
count and the run never disagree. It is the part tweaked most often; nothing
else may know its rules.

## What is published

Owner: `domain/publish_recipe.py`

| Knowledge | Kind |
| --- | --- |
| The files directly in a device's `PUBLISH` are published; folders in it are left alone | Policy |
| Files that go to the album in one run and have the same name are all left alone, also when they are from two devices | Rule |
| A showroom file with the same name and the same content is already published; with other content it is a clash | Rule |

## The folder tree

Owner: `domain/folder_view.py`

| Knowledge | Kind |
| --- | --- |
| What each kind of folder allows (open, tidy, rename, ...) depends on its kind only, never on its state | Rule |
| How counts add up the tree; `PUBLISH` adds nothing above itself | Rule |
| The files waiting to be published are those directly in a `PUBLISH`, added up the tree | Rule |
| An unrecognised folder can only be opened, and has no counts | Policy |
| A project folder can only be opened and archived. It is one entry, with the counts of all it holds | Policy |
| Cull and edit are for a device's folder and below, not for a batch: a program opens one folder of photos | Policy |

Kind, not state: a rule such as "nothing to publish" would need the disk
watched to stay true.

## One device's view

Owner: `domain/device_view.py`

| Knowledge | Kind |
| --- | --- |
| A batch and the device's folder in it are one entry: that folder, carrying the batch | Policy |
| Nothing of another device and no project folder is in it; sums are of what is | Rule |
| A batch without the device is hidden; a folder that is not recognised stays, as it may be anyone's | Policy |
| A batch never read stays, as it may have the device, without tidy, publish and archive | Rule |
| A device nobody has sees an empty tree with every batch hidden; that is no refusal | Policy |
| The devices to choose from are the user's, then any other found in a batch | Policy |

## What cannot be read

| Knowledge | Kind | Owner |
| --- | --- | --- |
| A folder that cannot be listed is unknown, never empty; one that is gone is gone | Rule | `application/overview.py` |
| A project folder is unknown when anything in it is | Policy | `application/overview.py` |
| A file that cannot be looked at is counted by its name | Policy | `application/overview.py` |
| Sums are of what is known, and name what is not | Rule | `domain/folder_view.py` |
| What was known of a folder stays, marked, while it cannot be read | Rule | `domain/folder_view.py` |
| A darkroom that is away or cannot be read fails the reading, and all known stays | Rule | `application/overview.py` |
| A plan that needs something unreadable is refused | Rule | `domain/unreadable.py` |
| Tidy instead leaves an unreadable folder alone, and what would go into it | Policy | `domain/tidy_recipe.py` |

## The known darkroom

Owner: `application/known_darkroom.py`

| Knowledge | Kind |
| --- | --- |
| The tree is read once, then only what a job changed, or what is asked for | Policy |
| Whoever asks gets what is known at once; reading and jobs never wait for each other | Rule |
| Nothing older ever replaces something newer in it | Rule |
| Which batches are looked for in the showroom and archive, and when | Policy |
| An answer found under other settings, or for a batch renamed since, is never shown | Rule |

## Changing files

These are explained in [changing-files.md](changing-files.md).

| Knowledge | Kind | Owner |
| --- | --- | --- |
| Whether the user is asked first | Policy | Each use case, in its preview |
| The plan agreed to is the plan carried out | Rule | `domain/fingerprint.py`; each use case says what goes in, `application/jobs.py` compares |
| Which answers to a clash there are, and which change takes which | Policy | `domain/runs.py`, `domain/changes.py` |
| Changing runs never overlap | Rule | `domain/runs.py`, held by `application/jobs.py` |
| A run's order, progress, stop and last results | Rule | `application/jobs.py` |
| Which changes move files one by one, so closing asks first | Policy | `domain/changes.py` |
| How a run ended; stopped wins over failed | Policy | `domain/runs.py` |
| A file is never half-written, lost or silently overwritten | Rule | `ports/file_transfer.py`, kept by every adapter |
| How a file gets to another drive | Technique | `adapters/builtin_transfer.py` |
| Every file a run touches is recorded | Rule | `ports/run_log.py`, written by use case and transfer |

## Settings and programs

| Knowledge | Kind | Owner |
| --- | --- | --- |
| The three areas are required; the devices and the cull and edit commands are not | Rule | `domain/settings.py` |
| No area is inside another or the same folder as another | Rule | `domain/settings.py` |
| The darkroom must be there to start; the showroom and archive only when needed | Rule | `domain/settings.py` |
| A new device joins `devices` only when they name any | Policy | `domain/settings.py` |
| The settings that hold are the ones stored now | Rule | `compose/services.py` |
| Cull and edit are off until their command is set | Rule | `application/overview.py` for what is offered, `application/opening.py` as a guard |
| A command's tokens are `{folder}` and `{first_image_in_folder}` | Format | `domain/command_template.py` |
| The first image is the first by name in the folder, else in its `PHOTOS` | Policy | `application/opening.py` |
| Where settings, logs and data are kept | Policy | `compose/app_folders.py` |

## Facts about operating systems

Nobody decides these; we have to respect them. They know folders and files, not
batches.

| Knowledge | Owner |
| --- | --- |
| Which names can be created on Windows, Linux and macOS alike | `filesystem/names.py` |
| Two names are the same when they differ only in letter case or Unicode form | `filesystem/names.py` |
| Creating and renaming folders, also when only the letter case changes | `filesystem/folders.py` |
| Whether two files hold the same content | `filesystem/content.py` |
| A lock that the system releases when its process dies | `filesystem/run_lock.py` |
| How to start a program, and show a folder or file | `adapters/os_external_apps.py` |

The same-name rule is the strictest one on every system, also where the system
itself would allow both names. A darkroom can then move between systems and
land on any network drive.
