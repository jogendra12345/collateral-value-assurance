"""`AVScanner` port (CVA-SPEC §8.2, PLT-003)."""

from typing import Protocol


class AVScanner(Protocol):
    """Antivirus scan of uploads before processing (SEC-31, ADR-0016).

    No methods yet: they are added by the first change that uses this port.
    """
