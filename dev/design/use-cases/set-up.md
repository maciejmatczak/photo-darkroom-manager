# Set up

Telling the app where the three areas are, which devices the user has and which
programs to start. Module: `application/setting_up.py`; the rules are in
`domain/settings.py`.

## Steps

1. Read the settings. None means "not set up yet": a first run, not a problem.
2. Say what is wrong with each setting, all at once. One bad value never hides
   the others.
3. The user changes a value; it is checked as it is typed.
4. Store the settings.

## What counts as wrong

| Setting | Problem: the app cannot run | Warning: it can |
| --- | --- | --- |
| Darkroom | Missing, not a full path, not a folder, overlaps another area | |
| Showroom, archive | Missing, not a full path, overlaps another area | Not there now |
| Devices | A name that cannot be a folder's, or is there twice | |
| Cull and edit command | | Cannot be read as a command; that button will refuse |
| Transfer | One this version cannot do | |

## Choices, and why

- **Wrong devices stop the app**, as they decide
  [what is worked on](../knowledge.md#the-users-devices). None at all is fine.
- **An unreachable showroom or archive is no problem here.** A network drive
  that is off must not stop anyone from setting up, or from working in the
  darkroom. Publish and archive check it when they need it.
- **Checking never touches the showroom or archive**, as that can take most of
  a minute. Looking whether they are there is a question of its own (`look`),
  which a client asks on the side.
- **Areas are compared by their paths**, and links are followed only from the
  darkroom. A link from an area into the darkroom is found by `look`, and again
  before publishing and archiving. Another name for the same drive, such as
  `\\localhost\C$`, is not recognised.
- **Saving takes the run lock**, so settings never change under another run.
  Only a [new batch](new-batch.md) adds to them, in its own turn.
- **The file is replaced in one step**: it is the old one or the new one. A
  file that could not be read is copied aside first. Keys the app does not know
  are kept.
- **Stored settings hold from the next time they are needed**, whether saved
  here, edited by hand or set by another program. The services are then built
  anew and [the known darkroom](overview.md#choices-and-why) is forgotten, so
  nothing learned about an old darkroom survives. Nobody has to say that the
  settings changed, so nobody can forget to.
- **A service handed out keeps its settings.** Services reading shared,
  changing settings could see two darkrooms in one run.
- **Set up needs no settings**, so it works before there are any.
- **The log level is not a setting.** It belongs to the client.
