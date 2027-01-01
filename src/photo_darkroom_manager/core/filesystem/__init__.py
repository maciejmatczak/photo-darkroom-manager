"""The filesystem layer: facts about the OS the darkroom is made of.

Owns what every folder organisation above needs from the operating system:
safe folder names and when two names are the same (``names``), creating and
renaming folders (``folders``), whether two files hold the same bytes
(``content``), and one changing run at a time across processes
(``run_lock``). It holds no domain knowledge: it knows folders and files,
not batches, devices or areas.

May import: the standard library only, never the rest of the package.
"""
