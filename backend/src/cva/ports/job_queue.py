"""`JobQueue` port (CVA-SPEC §8.2, PLT-003)."""

from typing import Protocol


class JobQueue(Protocol):
    """Long-running work handed to `worker` (CVA-SPEC §8.4, ADR-0004).

    No methods yet: they are added by the first change that uses this port.
    """
