"""`AuditSink` port (CVA-SPEC §8.2, PLT-003, PLT-026)."""

from typing import Protocol

from cva.domain.audit import AuditEvent


class AuditSink(Protocol):
    """Destination for audit log entries (CVA-SPEC §17.5, ADR-0014)."""

    def record(self, event: AuditEvent) -> None:
        """Record one audit event."""
        ...
