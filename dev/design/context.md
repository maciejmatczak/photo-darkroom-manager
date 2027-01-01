# Context

What is around the core, what we read and change there, and what we promise.
How each is reached in code is in
[architecture.md](architecture.md#ports-and-the-filesystem).

## The three areas

They are folders, but each has its own role, layout and promise, so they are
never treated as one.

| Area | We read | We change | We promise |
| --- | --- | --- | --- |
| Darkroom | Everything: folders, files, counts | Create, rename, move within and out | It may change at any time, by anyone; we look again before acting |
| Showroom | Whether an album or a file is there | Add files; replace one only when the user chooses | Files appear complete or not at all |
| Archive | Whether a folder or a file is there | Add files | Never loses or replaces a file |

The showroom and archive may be on a network drive that is off. Only the use
cases that need one are refused then. Nothing else may touch them: one look at
a network folder that is off can take most of a minute.

## Other systems

| System | What we ask of it | What we count on |
| --- | --- | --- |
| The user, through the window or the command line | Requests, choices, a stop | Always sees the state, the preview, the progress and the result |
| The cull app, the edit app, the file manager | To start, on a folder or file | Nothing is read back |
| The settings file | To keep the settings | It belongs to the app, but may be written by hand |
| The run log | To keep a record of each run that moves files | Survives a crash; nobody but the user reads it |

## Programs we never talk to

They share the folders, so they shape what we promise.

| Program | What it means for us |
| --- | --- |
| A photo catalogue that reads the showroom | No half-written file, and no temporary file it could index. It may treat a moved file as a new one |
| A backup of the showroom and archive | Only complete files, in their right place |
| A sync program, or the user in the file manager | The darkroom changes under us; the plan is checked again just before it runs |

We do not watch the disk. Looking again before acting is enough, and a watcher
would be one more thing that can be wrong.
