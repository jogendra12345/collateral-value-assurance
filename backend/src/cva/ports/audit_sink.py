"""`AuditSink` port (CVA-SPEC §8.2, PLT-003)."""

from typing import Protocol


class AuditSink(Protocol):
    """Destination for audit log entries (CVA-SPEC §17.5, ADR-0014).

    No methods yet: they are added by the first change that uses this port.
    """
