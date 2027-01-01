"""The domain: what a darkroom, a batch and each area mean, and their rules.

Owns the knowledge the use cases share: where a batch lives in each area
(``darkroom``, ``showroom``, ``archive``), a batch's name (``batch``),
what a photo, a video and a sidecar are (``media``), the two recipes that plan
work (``tidy_recipe``, ``publish_recipe``), the folder tree a client shows
(``folder_view``), command templates (``command_template``), the user's
devices (``device_names``), the settings
and their rules (``settings``), how a folder is named across the core
(``darkroom_path``), the base of every refusal (``refusal``), and the
vocabulary of every run (``move``, ``fingerprint``, ``runs``). It reads
the disk where a rule needs to look, and never changes the user's files.

May import: ``core.filesystem`` and the standard library, nothing else.
Each module is imported by its own name; this package exports nothing.
"""
