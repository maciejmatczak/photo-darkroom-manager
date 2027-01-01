"""The ports: what the core asks of the outside world, by role.

Owns the interfaces the use cases call and the adapters implement: moving
files into place (``file_transfer``), each run's own record (``run_log``),
starting other programs (``external_apps``) and keeping the settings
(``settings_store``). A port is a ``typing.Protocol``; the values and
errors in its signatures live with it. Each port's promises are written in
its module, and every adapter keeps them.

May import: ``core.domain``, for the types in the signatures, and the
standard library; never an adapter, the application or the filesystem.
Each module is imported by its own name; this package exports nothing.
"""
