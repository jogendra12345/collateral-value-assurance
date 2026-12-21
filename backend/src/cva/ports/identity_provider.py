"""`IdentityProvider` port (CVA-SPEC §8.2, PLT-003)."""

from typing import Protocol


class IdentityProvider(Protocol):
    """User sign-in and identity (SEC-10, ADR-0013).

    No methods yet: they are added by the first change that uses this port.
    """
