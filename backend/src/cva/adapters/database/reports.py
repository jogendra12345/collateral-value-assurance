"""Uploaded reports, what was read from them and the findings (DB-009)."""

import datetime as dt
import uuid
from typing import Any

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column

from cva.adapters.database.base import (
    AREA_BASES,
    JSON,
    PROPERTY_TYPES,
    Area,
    Base,
    Money,
    Versioned,
    check,
    link,
    not_nan,
    one_of,
)


class Report(Versioned, Base):
    __tablename__ = "report"
    __table_args__ = (
        sa.UniqueConstraint("valuation_id"),
        check("size_bytes", "size_bytes > 0"),
    )

    ref: Mapped[str] = mapped_column(unique=True)
    # Null when no property in the portfolio matched (FR-1-10).
    valuation_id: Mapped[uuid.UUID | None] = link("valuation", index=False)
    object_key: Mapped[str] = mapped_column(unique=True)
    sha256: Mapped[str]
    original_filename_sanitised: Mapped[str]
    size_bytes: Mapped[int] = mapped_column(sa.BigInteger)
    page_count: Mapped[int | None]
    av_status: Mapped[str]
    processing_status: Mapped[str]
    pipeline_version: Mapped[str | None]
    uploaded_by: Mapped[uuid.UUID] = link("user")


class ReportPage(Base):
    __tablename__ = "report_page"
    __table_args__ = (
        sa.UniqueConstraint("report_id", "page_no"),
        check("page_no", "page_no >= 1"),
    )

    report_id: Mapped[uuid.UUID] = link("report", index=False)
    page_no: Mapped[int]
    text: Mapped[str]
    is_ocr: Mapped[bool]
    image_object_key: Mapped[str]
    words: Mapped[Any] = mapped_column(JSON, nullable=False)


class ExtractedField(Base):
    __tablename__ = "extracted_field"
    __table_args__ = (
        sa.UniqueConstraint("report_id", "field_key"),
        one_of("status", ("found", "not_found")),
        check(
            "citation",
            "status <> 'found' OR (page_no IS NOT NULL AND quote IS NOT NULL)",
        ),
    )

    report_id: Mapped[uuid.UUID] = link("report", index=False)
    field_key: Mapped[str]
    value_raw: Mapped[str | None]
    value_normalised: Mapped[Any | None] = mapped_column(JSON)
    page_no: Mapped[int | None]
    quote: Mapped[str | None]
    citation_verified: Mapped[bool]
    status: Mapped[str]


class Comparable(Versioned, Base):
    __tablename__ = "comparable"
    __table_args__ = (
        sa.UniqueConstraint("report_id", "position"),
        check("position", "position >= 1"),
        not_nan("area_sqm", "price", "rate_sqm", "adjusted_rate_sqm"),
        check(
            "citation",
            "NOT citation_verified OR (page_no IS NOT NULL AND quote IS NOT NULL)",
        ),
        one_of("property_type", PROPERTY_TYPES),
        one_of("area_basis", AREA_BASES),
    )

    report_id: Mapped[uuid.UUID] = link("report", index=False)
    position: Mapped[int]
    page_no: Mapped[int | None]
    quote: Mapped[str | None]
    citation_verified: Mapped[bool]
    source_reference: Mapped[str | None]
    district_id: Mapped[uuid.UUID | None] = link("district")
    property_type: Mapped[str | None]
    date: Mapped[dt.date | None]
    area_sqm: Mapped[Area | None]
    area_basis: Mapped[str | None]
    price: Mapped[Money | None]
    rate_sqm: Mapped[Money | None]
    adjustments: Mapped[Any | None] = mapped_column(JSON)
    adjusted_rate_sqm: Mapped[Money | None]
    matched_transaction_id: Mapped[uuid.UUID | None] = link("market_transaction")
    match_status: Mapped[str | None]


class Finding(Versioned, Base):
    """One shape for the rules of both features (§12.10)."""

    __tablename__ = "finding"
    __table_args__ = (
        one_of("severity", ("red", "amber", "info")),
        one_of("reviewer_status", ("open",)),
    )

    report_id: Mapped[uuid.UUID] = link("report")
    rule_id: Mapped[str]
    ruleset_version: Mapped[str]
    severity: Mapped[str]
    title: Mapped[str]
    short_title: Mapped[str]
    explanation: Mapped[str]
    page_no: Mapped[int | None]
    quote: Mapped[str | None]
    evidence: Mapped[Any | None] = mapped_column(JSON)
    reviewer_status: Mapped[str]
    reviewer_reason: Mapped[str | None]
    reviewed_by: Mapped[uuid.UUID | None] = link("user")
    reviewed_at: Mapped[dt.datetime | None]
