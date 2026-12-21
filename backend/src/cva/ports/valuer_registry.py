"""`ValuerRegistry` port (CVA-SPEC §8.2, PLT-003)."""

from typing import Protocol


class ValuerRegistry(Protocol):
    """The valuer panel register: firm panel status and expiry, valuer registration
    and expiry (MX-5, CVA-SPEC §10.3).

    No methods yet: they are added by the first change that uses this port.
    """
