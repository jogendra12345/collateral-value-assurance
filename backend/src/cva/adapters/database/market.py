"""Feeds, market sales, the district index and the scorecard (DB-008)."""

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
    Exact,
    Money,
    Versioned,
    check,
    link,
    not_nan,
    one_of,
)


class DataSource(Versioned, Base):
    __tablename__ = "data_source"
    __table_args__ = (
        one_of("name", ("moj_weekly", "collateral_system", "valuer_registry")),
        one_of("adapter", ("simulated", "prod")),
        check("record_count", "record_count >= 0"),
    )

    name: Mapped[str] = mapped_column(unique=True)
    adapter: Mapped[str]
    schedule: Mapped[str | None]
    last_success_at: Mapped[dt.datetime | None]
    last_error: Mapped[str | None]
    record_count: Mapped[int]


class IngestionRun(Base):
    __tablename__ = "ingestion_run"
    __table_args__ = (
        check("counts", "received >= 0 AND loaded >= 0 AND rejected >= 0"),
    )

    data_source_id: Mapped[uuid.UUID] = link("data_source")
    started_at: Mapped[dt.datetime]
    finished_at: Mapped[dt.datetime | None]
    status: Mapped[str]
    received: Mapped[int]
    loaded: Mapped[int]
    rejected: Mapped[int]
    dq_report: Mapped[Any | None] = mapped_column(JSON)
    source_document_key: Mapped[str | None]
    source_sha256: Mapped[str | None]


class MarketTransaction(Base):
    __tablename__ = "market_transaction"
    __table_args__ = (
        sa.UniqueConstraint("data_source_id", "source_reference"),
        one_of("property_type", PROPERTY_TYPES),
        one_of("area_basis", AREA_BASES),
        check(
            "amounts",
            "area_source_value > 0 AND area_sqm > 0 AND value_qar > 0 AND rate_sqm > 0",
        ),
        not_nan(
            "area_source_value",
            "area_sqm",
            "value_qar",
            "share_area_sqm",
            "share_value_qar",
            "rate_sqm",
        ),
        # All four or none; a comparison with null passes (D-28).
        check(
            "shares",
            "num_nonnulls(shares_sold, shares_total, share_area_sqm, share_value_qar) "
            "IN (0, 4) AND shares_sold > 0 AND shares_sold <= shares_total "
            "AND share_area_sqm > 0 AND share_value_qar > 0",
        ),
        check("period", "period_start <= period_end"),
        check(
            "partial_share",
            "is_partial_share = coalesce(shares_sold < shares_total, false)",
        ),
        sa.Index(
            "ix_market_transaction_peers",
            "district_id",
            "property_type",
            "area_basis",
            "period_end",
        ),
    )

    data_source_id: Mapped[uuid.UUID] = link("data_source", index=False)
    source_reference: Mapped[str]
    transaction_ref: Mapped[str] = mapped_column(index=True)
    parcel_ref: Mapped[str]
    municipality_id: Mapped[uuid.UUID] = link("municipality")
    district_id: Mapped[uuid.UUID] = link("district", index=False)
    source_property_label: Mapped[str]
    source_planning_label: Mapped[str | None]
    property_type: Mapped[str]
    area_source_value: Mapped[Exact]
    area_source_unit: Mapped[str]
    area_basis: Mapped[str]
    area_sqm: Mapped[Area]
    value_qar: Mapped[Money]
    shares_sold: Mapped[int | None]
    shares_total: Mapped[int | None]
    share_area_sqm: Mapped[Area | None]
    share_value_qar: Mapped[Money | None]
    is_partial_share: Mapped[bool]
    rate_sqm: Mapped[Money]
    period_start: Mapped[dt.date]
    period_end: Mapped[dt.date]
    transaction_date: Mapped[dt.date | None]
    ingestion_run_id: Mapped[uuid.UUID] = link("ingestion_run")


class MarketRejectedRow(Base):
    __tablename__ = "market_rejected_row"

    ingestion_run_id: Mapped[uuid.UUID] = link("ingestion_run")
    raw: Mapped[Any] = mapped_column(JSON, nullable=False)
    reasons: Mapped[Any] = mapped_column(JSON, nullable=False)


class DistrictIndex(Base):
    __tablename__ = "district_index"
    __table_args__ = (
        sa.UniqueConstraint(
            "district_id",
            "property_type",
            "area_basis",
            "quarter",
            name="uq_district_index_cell",
        ),
        one_of("property_type", PROPERTY_TYPES),
        one_of("area_basis", AREA_BASES),
        one_of("confidence", ("high", "medium", "low")),
        check(
            "quarter",
            "extract(day FROM quarter) = 1 "
            "AND extract(month FROM quarter) IN (1, 4, 7, 10)",
        ),
        check("n", "n >= 0"),
        not_nan("median_rate_sqm"),
    )

    district_id: Mapped[uuid.UUID] = link("district", index=False)
    property_type: Mapped[str]
    area_basis: Mapped[str]
    quarter: Mapped[dt.date]
    median_rate_sqm: Mapped[Money]
    index_value: Mapped[Exact]
    n: Mapped[int]
    method: Mapped[str]
    confidence: Mapped[str]


class ValuerScorecard(Base):
    """Stored results of the background refresh, one row per firm (D-26)."""

    __tablename__ = "valuer_scorecard"
    __table_args__ = (
        sa.UniqueConstraint("valuer_firm_id"),
        check(
            "counts",
            "volume >= 0 AND deviation_count >= 0 "
            "AND historic_defect_count >= 0 AND rotation_count >= 0",
        ),
        check("interval", "deviation_ci_lower_pct <= deviation_ci_upper_pct"),
    )

    valuer_firm_id: Mapped[uuid.UUID] = link("valuer_firm", index=False)
    refreshed_at: Mapped[dt.datetime]
    volume: Mapped[int]
    value_share_pct: Mapped[Exact]
    deviation_count: Mapped[int]
    mean_deviation_pct: Mapped[Exact | None]
    deviation_ci_lower_pct: Mapped[Exact | None]
    deviation_ci_upper_pct: Mapped[Exact | None]
    over_10_pct: Mapped[Exact | None]
    mean_second_valuation_variance_pct: Mapped[Exact | None]
    historic_defect_count: Mapped[int]
    median_turnaround_days: Mapped[Exact | None]
    over_sla_pct: Mapped[Exact | None]
    rotation_count: Mapped[int]
    is_flagged: Mapped[bool]
