"""`MarketDataSource` port (CVA-SPEC §8.2, PLT-003)."""

from typing import Protocol


class MarketDataSource(Protocol):
    """Market transaction data: the MoJ weekly bulletin (MX-1, CVA-SPEC §10.3).

    No methods yet: they are added by the first change that uses this port.
    """
