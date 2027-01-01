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
| The layout is `DEVICE/YEAR/BATCH` | Rule |
| A folder's kind follows from its position and its name. Anything that breaks the layout is unrecognised, never guessed | Rule |
| `PUBLISH`, `PHOTOS` and `VIDEOS` count in any letter case, and an existing one is used as it is spelled | Rule |
| `PUBLISH` counts only directly in a batch; `PHOTOS` and `VIDEOS` also in its subfolders | Rule |
| A batch sits in the year folder of its date; under another year it is not a batch | Rule |
| The devices are the folders at the top of the darkroom | Policy |
| A device may not be called `PUBLISH`, `PHOTOS` or `VIDEOS` | Rule |
| A new batch gets a `PUBLISH` folder | Policy |
| A path is refused when it leads out of the darkroom; creating a batch also follows links to check it | Rule |

A folder is named to the core by its path inside the darkroom
(`domain/darkroom_path.py`). The same id works in the window, on the command
line and in a second process. Full paths are for the disk only.

## Batch

Owner: `domain/batch.py`

| Knowledge | Kind |
| --- | --- |
| A batch is a device, a date and an optional title | Rule |
| Its name is `YYYY-MM[-DD][ title]`, built and read back in one place | Format |
| A title holds letters of any language, digits, spaces, hyphens and underscores | Policy |
| A typed title is stored in composed Unicode form, so one title always makes one name | Rule |
| Renaming never changes the device | Rule |

## Showroom and archive layout

| Knowledge | Kind | Owner |
| --- | --- | --- |
| A batch is published to the album `YEAR/ALBUM`, named after the batch | Policy | `domain/showroom.py` |
| Batches of several devices with one name share one album, with no folder per device | Rule | `domain/showroom.py` |
| A batch is archived at `YEAR/BATCH/DEVICE`, and everything in it keeps its folders | Rule | `domain/archive.py` |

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
| The files directly in `PUBLISH` are published; folders in it are left alone | Policy |
| Two files in `PUBLISH` whose names are the same are both left alone | Rule |
| A showroom file with the same name and the same content is already published; with other content it is a clash | Rule |

## The folder tree

Owner: `domain/folder_view.py`

| Knowledge | Kind |
| --- | --- |
| What each kind of folder allows (open, tidy, rename, ...) depends on its kind only, never on its state | Rule |
| How counts add up the tree; `PUBLISH` adds nothing above itself | Rule |
| An unrecognised folder can only be opened, and has no counts | Policy |

Kind, not state: a rule such as "nothing to publish" would need the disk
watched to stay true.

## Changing files

These are explained in [changing-files.md](changing-files.md).

| Knowledge | Kind | Owner |
| --- | --- | --- |
| Whether the user is asked first | Policy | Each use case, in its preview |
| The plan agreed to is the plan carried out | Rule | `domain/fingerprint.py`, each use case |
| Which answers to a clash there are | Policy | `domain/runs.py`, chosen by each use case |
| Changing runs never overlap | Rule | `domain/runs.py` |
| A file is never half-written, lost or silently overwritten | Rule | `ports/file_transfer.py`, kept by every adapter |
| How a file gets to another drive | Technique | `adapters/builtin_transfer.py` |
| Every file a run touches is recorded | Rule | `ports/run_log.py`, written by use case and transfer |

## Settings and programs

| Knowledge | Kind | Owner |
| --- | --- | --- |
| The three areas are required; the cull and edit commands are not | Rule | `domain/settings.py` |
| No area is inside another or the same folder as another | Rule | `domain/settings.py` |
| The darkroom must be there to start; the showroom and archive only when needed | Rule | `domain/settings.py` |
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
