"""Users and sessions (DB-005)."""

import datetime as dt
import uuid

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import INET
from sqlalchemy.orm import Mapped, mapped_column

from cva.adapters.database.base import Base, Versioned, check, link, one_of

ROLES = ("REVIEWER", "HEAD_VALUATION", "AUDITOR", "CREDIT_RISK", "ADMIN")


class User(Versioned, Base):
    __tablename__ = "user"
    __table_args__ = (
        one_of("role", ROLES),
        check("failed_logins", "failed_logins >= 0"),
        sa.Index("uq_user_username", sa.text("lower(username)"), unique=True),
        sa.Index("uq_user_email", sa.text("lower(email)"), unique=True),
    )

    username: Mapped[str]
    email: Mapped[str]
    name: Mapped[str]
    role: Mapped[str]
    password_hash: Mapped[str]
    mfa_secret: Mapped[bytes | None]  # encrypted by the application (SEC-25)
    status: Mapped[str]
    failed_logins: Mapped[int]
    locked_until: Mapped[dt.datetime | None]
    last_login_at: Mapped[dt.datetime | None]


class Session(Base):
    __tablename__ = "session"

    user_id: Mapped[uuid.UUID] = link("user")
    token_hash: Mapped[str] = mapped_column(unique=True)
    csrf_token_hash: Mapped[str]
    last_seen_at: Mapped[dt.datetime]
    expires_at: Mapped[dt.datetime]
    ip: Mapped[str | None] = mapped_column(INET)
    user_agent: Mapped[str | None]
