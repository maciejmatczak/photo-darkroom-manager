"""The refusal: the core said no before changing anything.

Promises: whatever raises a ``Refusal`` has changed nothing on disk; its
message says why, in words a user can read. Clients may catch ``Refusal``
to show any refusal the same way. Errors of outside programs and of the
OS are not refusals.
"""

from __future__ import annotations

__all__ = ["Refusal"]


class Refusal(Exception):
    """The core refused before changing anything; the message says why."""
