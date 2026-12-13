"""The driven adapters: each port, implemented with one technology.

Owns how the core's ports are kept on this machine: files moved by the
app itself (``builtin_transfer``), run logs as files (``file_run_log``),
programs started through the OS (``os_external_apps``) and the settings
in a YAML file (``yaml_settings_store``). Each adapter turns its own
failures into what its port declares; nothing above catches an adapter's
exception. Only the composition root picks an adapter.

May import: ``core.ports``, ``core.domain``, ``core.filesystem`` and outside
libraries; never the application, the composition root or another
adapter. Each module is imported by its own name; this package exports
nothing.
"""
