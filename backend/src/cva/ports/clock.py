"""`Clock` port (CVA-SPEC §8.2, PLT-003, PLT-024)."""

from datetime import datetime
from typing import Protocol


class Clock(Protocol):
    """The current time, always timezone-aware UTC (SEC-46)."""

    def now(self) -> datetime:
        """The current time in UTC."""
        ...
