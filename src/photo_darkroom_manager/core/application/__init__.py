"""The application: one service per use case, the policy of each activity.

Owns what a user can ask the core to do, and how each request goes:
``tidying``, ``publishing``, ``archiving``, ``renaming`` and
``starting_batch`` change the darkroom; ``overview`` and ``opening``
change nothing on disk; ``setting_up`` reads, checks and stores the
settings. A use case that changes the darkroom offers ``prepare`` (a
preview with its fingerprint, and whether to ask the user first) and
``run`` (the request and the agreed fingerprint, under the run lock); its
own preview and report types live in its module.

May import: ``core.ports``, ``core.domain``, ``core.filesystem`` and the
standard library; never an adapter (they are injected through each
service's constructor, typed by their port), and never another use case:
what two use cases share goes down into the domain or the filesystem.
Each module is imported by its own name; this package exports nothing.
"""
