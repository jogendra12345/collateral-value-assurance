"""`Clock` port (CVA-SPEC §8.2, PLT-003)."""

from typing import Protocol


class Clock(Protocol):
    """The current time. The UTC rule (SEC-46) comes with F2.

    No methods yet: they are added by the first change that uses this port.
    """
