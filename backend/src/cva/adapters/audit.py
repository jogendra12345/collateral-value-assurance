"""`AuditSink` adapter writing to the JSON logs until F4 (PLT-026, ADR-0019).

The IP address is personal data (coding-standards §4): it is not written here and
is stored only in `audit_log` from F4.
"""

import logging

from cva.domain.audit import AuditEvent


class LogAuditSink:
    """Writes each audit event as one `INFO` line on the `cva.audit` logger."""

    def __init__(self) -> None:
        self._logger = logging.getLogger("cva.audit")

    def record(self, event: AuditEvent) -> None:
        self._logger.info(
            "audit",
            extra={
                "request_id": event.request_id,
                "category": event.category.value,
                "action": event.action,
                "occurred_at": event.occurred_at.isoformat(),
                "actor_id": None if event.actor_id is None else str(event.actor_id),
                "entity": event.entity,
                "entity_id": event.entity_id,
            },
        )
