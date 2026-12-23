"""Audit events (SEC-22, ADR-0014, PLT-026)."""

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from uuid import UUID

from cva.domain.time import as_utc


class AuditCategory(StrEnum):
    """The three audit categories of SEC-22."""

    CHANGE = "change"
    SECURITY = "security"
    ACCESS = "access"


@dataclass(frozen=True, kw_only=True, slots=True)
class AuditEvent:
    """One audit entry: the `audit_log` columns (§9) that F2 needs.

    There is no free-form payload, so a password or token has no field to go in;
    `before` and `after` come with F4, with SEC-47's redaction.
    """

    category: AuditCategory
    action: str
    occurred_at: datetime
    request_id: str | None = None
    actor_id: UUID | None = None
    entity: str | None = None
    entity_id: str | None = None
    ip: str | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "occurred_at", as_utc(self.occurred_at))
