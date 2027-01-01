# Open, cull and edit

Handing a folder to another program. Nothing is read back and nothing changes,
so there is no preview and no report. Module: `application/opening.py`.

## What can be opened

| What | In |
| --- | --- |
| Any folder of the darkroom, a batch's album, the place in the archive of a batch or a folder in it | The file manager |
| A device's folder or a folder in it, `PUBLISH` excepted | The cull app or the edit app, from the user's command |
| One side of a publish clash | The system's viewer |

## Steps for cull and edit

1. Fill the folder, and the first image if the command asks for it, into
   [the command](../knowledge.md#settings-and-programs).
2. Refuse, saying why, when no command is set, it is broken, or no image is
   found.
3. Start the program. If it does not start, or ends with an error at once, say
   so.

## Choices, and why

- **The first image is a guess**, looked up only when the command uses it. Some
  programs open a folder only through a file in it.
- **The core fills in the command; the port only starts it.** Which
  placeholders exist is our rule, how a program starts is the system's.
- **Quotes are the user's to write** around a placeholder whose value may hold
  spaces.
- **Only photos and videos are opened as files.** The system would run a program
  or script it is asked to open, so any other file is only shown in its folder.
- **A file is asked for by its device's folder and name**, never by a full path,
  and must be in the folder's listing. So a request can reach nothing else.
- **No folder is made in order to show it.** A missing album is a refusal.
