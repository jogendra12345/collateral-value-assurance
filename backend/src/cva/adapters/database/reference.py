"""Places and valuers (DB-006)."""

import datetime as dt
import uuid

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column

from cva.adapters.database.base import Base, Versioned, link


class Municipality(Versioned, Base):
    __tablename__ = "municipality"

    name: Mapped[str] = mapped_column(unique=True)


class District(Versioned, Base):
    __tablename__ = "district"
    __table_args__ = (sa.UniqueConstraint("municipality_id", "name"),)

    name: Mapped[str]
    municipality_id: Mapped[uuid.UUID] = link("municipality", index=False)


class ValuerFirm(Versioned, Base):
    __tablename__ = "valuer_firm"

    code: Mapped[str] = mapped_column(unique=True)
    name: Mapped[str]
    on_panel: Mapped[bool]
    panel_expiry_date: Mapped[dt.date]
    rics_regulated: Mapped[bool]
    source_ref: Mapped[str] = mapped_column(unique=True)
    ingestion_run_id: Mapped[uuid.UUID] = link("ingestion_run")


class Valuer(Versioned, Base):
    __tablename__ = "valuer"

    firm_id: Mapped[uuid.UUID] = link("valuer_firm")
    name: Mapped[str]
    registration_no: Mapped[str] = mapped_column(unique=True)
    registration_expiry: Mapped[dt.date]
    ingestion_run_id: Mapped[uuid.UUID] = link("ingestion_run")
