"""Borrower groups, properties, loans and valuations (DB-007)."""

import datetime as dt
import uuid

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column

from cva.adapters.database.base import (
    AREA_BASES,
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

BORROWER_CATEGORIES = (
    "qatari",
    "qatari_company",
    "resident",
    "resident_company",
    "non_resident",
)
PURPOSES = ("residential", "investment_commercial", "other_corporate")
APPROACHES = ("market", "income", "cost", "other")
METHODS = (
    "comparison",
    "investment_capitalisation",
    "dcf",
    "profits",
    "residual",
    "drc",
    "other",
)


class BorrowerGroup(Versioned, Base):
    __tablename__ = "borrower_group"

    ref: Mapped[str] = mapped_column(unique=True)
    source_ref: Mapped[str] = mapped_column(unique=True)
    ingestion_run_id: Mapped[uuid.UUID] = link("ingestion_run")


class Property(Versioned, Base):
    __tablename__ = "property"
    __table_args__ = (
        one_of("property_type", PROPERTY_TYPES),
        check("areas", "plot_area_sqm > 0 AND bua_sqm > 0 AND unit_area_sqm > 0"),
        not_nan("plot_area_sqm", "bua_sqm", "unit_area_sqm"),
    )

    ref: Mapped[str] = mapped_column(unique=True)
    source_ref: Mapped[str] = mapped_column(unique=True)
    district_id: Mapped[uuid.UUID] = link("district")
    property_type: Mapped[str]
    plot_area_sqm: Mapped[Area | None]
    bua_sqm: Mapped[Area | None]
    unit_area_sqm: Mapped[Area | None]
    plot_no: Mapped[str | None] = mapped_column(index=True)
    pin: Mapped[str | None] = mapped_column(index=True)
    ingestion_run_id: Mapped[uuid.UUID] = link("ingestion_run")


class Loan(Versioned, Base):
    __tablename__ = "loan"
    __table_args__ = (
        one_of("borrower_category", BORROWER_CATEGORIES),
        one_of("purpose", PURPOSES),
        check("amounts", "origination_value >= 0 AND outstanding_amount >= 0"),
        not_nan("origination_value", "outstanding_amount"),
    )

    ref: Mapped[str] = mapped_column(unique=True)
    source_ref: Mapped[str] = mapped_column(unique=True)
    borrower_ref: Mapped[str]
    borrower_group_id: Mapped[uuid.UUID] = link("borrower_group")
    borrower_category: Mapped[str]
    purpose: Mapped[str]
    origination_value: Mapped[Money]
    property_id: Mapped[uuid.UUID] = link("property")
    outstanding_amount: Mapped[Money]
    start_date: Mapped[dt.date]
    ingestion_run_id: Mapped[uuid.UUID] = link("ingestion_run")


class Valuation(Versioned, Base):
    """From the collateral system, or read from an uploaded report (D-12)."""

    __tablename__ = "valuation"
    __table_args__ = (
        one_of("status", ("current", "superseded", "second", "uploaded")),
        one_of("origin", ("collateral_system", "uploaded_report")),
        one_of("approach", APPROACHES),
        one_of("method", METHODS),
        one_of("rate_basis", AREA_BASES),
        not_nan(
            "market_value",
            "adopted_rate_sqm",
            "restricted_marketing_value",
            "reinstatement_value",
        ),
        # What a report states is kept, right or wrong (D-30, D-31).
        check(
            "rate_has_basis",
            "origin <> 'collateral_system' OR adopted_rate_sqm IS NULL "
            "OR rate_basis IS NOT NULL",
        ),
        check(
            "amounts",
            "origin <> 'collateral_system' OR (market_value > 0 "
            "AND adopted_rate_sqm > 0 AND restricted_marketing_value >= 0 "
            "AND restricted_marketing_period_days >= 0 "
            "AND reinstatement_value >= 0 AND historic_defect_count >= 0)",
        ),
        check("second", "status <> 'second' OR is_second_valuation"),
        check("uploaded", "(status = 'uploaded') = (origin = 'uploaded_report')"),
        check(
            "required",
            "(origin = 'collateral_system' AND source_ref IS NOT NULL "
            "AND ingestion_run_id IS NOT NULL AND valuer_firm_id IS NOT NULL "
            "AND valuation_date IS NOT NULL AND market_value IS NOT NULL) "
            "OR (origin = 'uploaded_report' AND source_ref IS NULL "
            "AND ingestion_run_id IS NULL)",
        ),
        sa.Index(
            "uq_valuation_current",
            "property_id",
            unique=True,
            postgresql_where=sa.text("status = 'current'"),
        ),
    )

    property_id: Mapped[uuid.UUID] = link("property")
    valuer_firm_id: Mapped[uuid.UUID | None] = link("valuer_firm")
    valuer_id: Mapped[uuid.UUID | None] = link("valuer")
    instruction_date: Mapped[dt.date | None]
    inspection_date: Mapped[dt.date | None]
    valuation_date: Mapped[dt.date | None]
    report_date: Mapped[dt.date | None]
    approach: Mapped[str | None]
    method: Mapped[str | None]
    market_value: Mapped[Money | None]
    adopted_rate_sqm: Mapped[Money | None]
    rate_basis: Mapped[str | None]
    restricted_marketing_value: Mapped[Money | None]
    restricted_marketing_period_days: Mapped[int | None]
    reinstatement_value: Mapped[Money | None]
    is_second_valuation: Mapped[bool]
    status: Mapped[str]
    origin: Mapped[str]
    historic_defect_count: Mapped[int | None]
    source_ref: Mapped[str | None] = mapped_column(unique=True)
    ingestion_run_id: Mapped[uuid.UUID | None] = link("ingestion_run")
