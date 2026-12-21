"""`CollateralSystem` port (CVA-SPEC §8.2, PLT-003)."""

from typing import Protocol


class CollateralSystem(Protocol):
    """The bank collateral system, read only in this version (write endpoints come
    later): properties, loans, valuations, borrower groups (MX-4, CVA-SPEC §10.3).

    No methods yet: they are added by the first change that uses this port.
    """
