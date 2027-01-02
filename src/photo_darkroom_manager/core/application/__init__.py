"""The application: one service per use case, the policy of each activity.

Owns what a user can ask the core to do, and how each request goes:
``tidying``, ``publishing``, ``archiving``, ``renaming`` and
``starting_batch`` change the darkroom; ``overview``, ``opening`` and
``showroom_and_archive`` change nothing on disk; ``known_darkroom`` keeps what
was read; ``setting_up`` reads, checks and stores the
settings. A use case that changes the darkroom offers ``plan``, which takes a
change and gives a ``Planned``: the preview, with its fingerprint and whether
to ask the user first, and the function that carries out exactly that plan.
Its own preview and report types live in its module. ``jobs`` runs them: one
at a time, each on a thread of its own, followed and stopped there. Use cases
know nothing of turns, threads or the agreed fingerprint.

May import: ``core.ports``, ``core.domain``, ``core.filesystem`` and the
standard library; never an adapter (they are injected through each
service's constructor, typed by their port), and never another use case:
what two use cases share goes down into the domain or the filesystem.
Each module is imported by its own name; this package exports nothing.
"""
