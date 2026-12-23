"""The audit log, its anchors and the head of its hash chain (DB-010, ADR-0014).

The grants and the append-only triggers are in the migration.
"""

import datetime as dt
import uuid
from typing import Any

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import INET
from sqlalchemy.orm import Mapped, mapped_column

from cva.adapters.database.base import JSON, Base, check, is_hash, link, one_of


class AuditLog(Base):
    __tablename__ = "audit_log"
    __table_args__ = (
        one_of("category", ("change", "security", "access")),
        check("seq", "seq >= 1"),
        check("hashes", is_hash("prev_hash", "row_hash")),
    )

    seq: Mapped[int] = mapped_column(sa.BigInteger, unique=True)
    category: Mapped[str]
    actor_id: Mapped[uuid.UUID | None] = link("user")
    action: Mapped[str]
    entity: Mapped[str | None]
    entity_id: Mapped[str | None]
    before: Mapped[Any | None] = mapped_column(JSON)
    after: Mapped[Any | None] = mapped_column(JSON)
    ip: Mapped[str | None] = mapped_column(INET)
    request_id: Mapped[str | None]
    occurred_at: Mapped[dt.datetime]
    prev_hash: Mapped[str]
    row_hash: Mapped[str]


class AuditAnchor(Base):
    __tablename__ = "audit_anchor"
    __table_args__ = (check("head_hash", is_hash("head_hash")),)

    seq_upto: Mapped[int] = mapped_column(sa.BigInteger)
    head_hash: Mapped[str]
    written_at: Mapped[dt.datetime]
    export_object_key: Mapped[str]


class AuditChainHead(Base):
    __tablename__ = "audit_chain_head"
    __table_args__ = (
        check("head_hash", is_hash("head_hash")),
        sa.Index("uq_audit_chain_head_one_row", sa.text("(true)"), unique=True),
    )

    head_seq: Mapped[int] = mapped_column(sa.BigInteger)
    head_hash: Mapped[str]
