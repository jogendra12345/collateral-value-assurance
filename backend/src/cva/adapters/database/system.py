"""Jobs, configuration versions and LLM calls (DB-011)."""

import uuid
from typing import Any

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column

from cva.adapters.database.base import JSON, Base, check, link


class Job(Base):
    __tablename__ = "job"
    __table_args__ = (
        check("progress_pct", "progress_pct BETWEEN 0 AND 100"),
        check("attempts", "attempts >= 0"),
    )

    type: Mapped[str]
    idempotency_key: Mapped[str] = mapped_column(unique=True)
    # Not a foreign key: jobs work on records of different kinds.
    entity_id: Mapped[uuid.UUID | None]
    status: Mapped[str]
    attempts: Mapped[int]
    progress_pct: Mapped[int]
    error: Mapped[str | None]
    dead_lettered: Mapped[bool]


class ConfigVersion(Base):
    """`version` is the configuration's own version number, not a lock."""

    __tablename__ = "config_version"
    __table_args__ = (
        sa.UniqueConstraint("name", "version"),
        sa.Index(
            "uq_config_version_active",
            "name",
            unique=True,
            postgresql_where=sa.text("active"),
        ),
    )

    name: Mapped[str]
    version: Mapped[int]
    content: Mapped[Any] = mapped_column(JSON, nullable=False)
    changed_by: Mapped[uuid.UUID | None] = link("user")
    reason: Mapped[str]
    active: Mapped[bool]


class LlmCall(Base):
    __tablename__ = "llm_call"
    __table_args__ = (
        check("counts", "latency_ms >= 0 AND tokens_in >= 0 AND tokens_out >= 0"),
    )

    prompt_id: Mapped[str]
    prompt_version: Mapped[int]
    input_hash: Mapped[str]
    provider: Mapped[str]
    model: Mapped[str]
    latency_ms: Mapped[int]
    tokens_in: Mapped[int | None]
    tokens_out: Mapped[int | None]
    response: Mapped[Any | None] = mapped_column(JSON)
