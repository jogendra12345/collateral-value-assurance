"""`KeyProvider` port (CVA-SPEC §8.2, PLT-003)."""

from typing import Protocol


class KeyProvider(Protocol):
    """Encryption keys for stored objects and designated columns (SEC-25, ADR-0015).

    No methods yet: they are added by the first change that uses this port.
    """
