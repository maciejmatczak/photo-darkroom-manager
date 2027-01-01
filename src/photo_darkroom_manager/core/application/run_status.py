"""Run status: whether a changing run is going on, before starting one.

A query. It sees the runs of every process that shares the data folder, the
command line's too.

Promises: nothing is created or changed, and a run is never refused because
someone asked. The answer is of that moment: a run can start right after
"no", and is then refused by the lock as usual. A run that is just starting
or ending can read as none.
"""

from __future__ import annotations

from photo_darkroom_manager.core.domain.runs import RunGoingOn, run_going_on
from photo_darkroom_manager.core.filesystem.run_lock import RunLock

__all__ = ["RunStatus"]


class RunStatus:
    """Answers for the runs that share one run lock.

    Args:
        run_lock: The lock every changing run holds.
    """

    def __init__(self, run_lock: RunLock) -> None:
        self.run_lock = run_lock

    def going_on(self) -> RunGoingOn | None:
        """The run under way, or ``None``."""
        return run_going_on(self.run_lock)
