"""Tests for specs/database/spec.md: DB-004 to DB-012, the tables (TST-4).

They read the migrated database's own catalogue and try writes it must refuse.
"""

import datetime as dt
import re
from collections.abc import Iterator
from decimal import Decimal
from typing import Any

import database_rows as rows
import database_tables as spec
import pytest
import sqlalchemy as sa
from database_server import Server
from sqlalchemy.orm import Session
from sqlalchemy.orm.exc import StaleDataError

from cva.adapters.database import Base
from cva.adapters.database.reference import Municipality

pytestmark = pytest.mark.container
TABLES = sorted(spec.OWN_COLUMNS)
TYPES = {
    "timestamp with time zone": "timestamptz",
}


@pytest.fixture(scope="module")
def tables(migrated: Server) -> sa.MetaData:
    metadata = sa.MetaData()
    metadata.reflect(migrated.migration)
    return metadata


@pytest.fixture
def connection(migrated: Server) -> Iterator[sa.Connection]:
    """A connection of the migration role; everything is rolled back."""
    with migrated.migration.connect() as connection:
        yield connection
        connection.rollback()


def _all(connection: sa.Connection, query: str, **values: Any) -> list[tuple[Any, ...]]:
    return [tuple(row) for row in connection.execute(sa.text(query), values)]


def test_db_012_exactly_the_27_tables_exist(connection: sa.Connection) -> None:
    found = _all(
        connection, "SELECT tablename FROM pg_tables WHERE schemaname = 'public'"
    )
    assert len(TABLES) == 27
    assert sorted(name for (name,) in found) == sorted([*TABLES, "alembic_version"])


@pytest.mark.parametrize("table", TABLES)
def test_db_004_columns_match_the_spec(connection: sa.Connection, table: str) -> None:
    found = _all(
        connection,
        "SELECT attname, format_type(atttypid, atttypmod), NOT attnotnull "
        "FROM pg_attribute WHERE attrelid = CAST(:t AS regclass) "
        "AND attnum > 0 AND NOT attisdropped",
        t=f'public."{table}"',
    )
    actual = {name: (TYPES.get(kind, kind), null) for name, kind, null in found}
    assert actual == spec.columns(table)


@pytest.mark.parametrize("table", TABLES)
def test_db_004_foreign_keys_restrict_deletes(
    connection: sa.Connection, table: str
) -> None:
    found = _all(
        connection,
        "SELECT a.attname, t.relname, c.confdeltype::text FROM pg_constraint c "
        "JOIN pg_attribute a ON a.attrelid = c.conrelid AND a.attnum = c.conkey[1] "
        "JOIN pg_class t ON t.oid = c.confrelid "
        "WHERE c.contype = 'f' AND c.conrelid = CAST(:t AS regclass)",
        t=f'public."{table}"',
    )
    assert {name: target for name, target, _ in found} == spec.foreign_keys(table)
    assert {rule for _, _, rule in found} <= {"r"}


@pytest.mark.parametrize("table", TABLES)
def test_db_004_every_foreign_key_has_an_index(
    connection: sa.Connection, table: str
) -> None:
    found = _all(
        connection,
        "SELECT a.attname FROM pg_index i JOIN pg_attribute a "
        "ON a.attrelid = i.indrelid AND a.attnum = i.indkey[0] "
        "WHERE i.indrelid = CAST(:t AS regclass) AND i.indpred IS NULL",
        t=f'public."{table}"',
    )
    assert set(spec.foreign_keys(table)) <= {name for (name,) in found}


@pytest.mark.parametrize(
    ("table", "columns"),
    [
        (
            "market_transaction",
            ["district_id", "property_type", "area_basis", "period_end"],
        ),
        ("market_transaction", ["transaction_ref"]),
        ("property", ["pin"]),
        ("property", ["plot_no"]),
    ],
)
def test_db_007_db_008_query_indexes_exist(
    migrated: Server, table: str, columns: list[str]
) -> None:
    indexes = sa.inspect(migrated.migration).get_indexes(table)
    assert columns in [index["column_names"] for index in indexes]


@pytest.mark.parametrize("table", TABLES)
def test_db_012_a_valid_row_is_accepted(
    connection: sa.Connection, tables: sa.MetaData, table: str
) -> None:
    if table == "audit_chain_head":
        connection.execute(sa.delete(tables.tables[table]))
    rows.insert(connection, tables, table)


PROPERTY_TYPES = {
    "vacant_land",
    "residence",
    "residential_building",
    "residential_unit",
    "commercial_admin_building",
    "commercial_shop",
    "service_building",
}
AREA_BASES = {"plot", "bua", "unit"}
# Every fixed list, written out from the spec.
FIXED_LISTS = {
    "ck_user_role": {
        "REVIEWER",
        "HEAD_VALUATION",
        "AUDITOR",
        "CREDIT_RISK",
        "ADMIN",
    },
    "ck_property_property_type": PROPERTY_TYPES,
    "ck_loan_borrower_category": {
        "qatari",
        "qatari_company",
        "resident",
        "resident_company",
        "non_resident",
    },
    "ck_loan_purpose": {"residential", "investment_commercial", "other_corporate"},
    "ck_valuation_status": {"current", "superseded", "second", "uploaded"},
    "ck_valuation_origin": {"collateral_system", "uploaded_report"},
    "ck_valuation_approach": {"market", "income", "cost", "other"},
    "ck_valuation_method": {
        "comparison",
        "investment_capitalisation",
        "dcf",
        "profits",
        "residual",
        "drc",
        "other",
    },
    "ck_valuation_rate_basis": AREA_BASES,
    "ck_data_source_name": {"moj_weekly", "collateral_system", "valuer_registry"},
    "ck_data_source_adapter": {"simulated", "prod"},
    "ck_market_transaction_property_type": PROPERTY_TYPES,
    "ck_market_transaction_area_basis": AREA_BASES,
    "ck_district_index_property_type": PROPERTY_TYPES,
    "ck_district_index_area_basis": AREA_BASES,
    "ck_district_index_confidence": {"high", "medium", "low"},
    "ck_extracted_field_status": {"found", "not_found"},
    "ck_comparable_property_type": PROPERTY_TYPES,
    "ck_comparable_area_basis": AREA_BASES,
    "ck_finding_severity": {"red", "amber", "info"},
    "ck_finding_reviewer_status": {"open"},
    "ck_audit_log_category": {"change", "security", "access"},
}


@pytest.mark.parametrize("constraint", sorted(FIXED_LISTS))
def test_db_012_fixed_lists_allow_exactly_the_spec(
    connection: sa.Connection, constraint: str
) -> None:
    query = "SELECT pg_get_constraintdef(oid) FROM pg_constraint WHERE conname = :name"
    [(definition,)] = _all(connection, query, name=constraint)
    assert set(re.findall(r"'([^']*)'", definition)) == FIXED_LISTS[constraint]


def test_db_006_place_names_and_registrations_are_unique(
    connection: sa.Connection,
) -> None:
    """Two municipalities may each have a district of the same name."""
    assert _unique_columns(connection, "municipality") == {("name",)}
    assert _unique_columns(connection, "district") == {("municipality_id", "name")}
    assert _unique_columns(connection, "valuer_firm") == {("code",), ("source_ref",)}
    assert _unique_columns(connection, "valuer") == {("registration_no",)}


def test_db_008_index_cell_is_all_four_columns(connection: sa.Connection) -> None:
    cell = ("district_id", "property_type", "area_basis", "quarter")
    assert _unique_columns(connection, "district_index") == {cell}


def _unique_columns(connection: sa.Connection, table: str) -> set[tuple[str, ...]]:
    found = sa.inspect(connection).get_unique_constraints(table)
    return {tuple(name for name in c["column_names"] if name) for c in found}


BAD_TYPE = {"property_type": "castle"}
BAD_BASIS = {"area_basis": "roof"}
# (constraint, table, the values that break it)
NAN = Decimal("NaN")
# Every money, area and rate column, and the area as the feed gave it (D-27).
NO_NAN = {
    "property": ["plot_area_sqm", "bua_sqm", "unit_area_sqm"],
    "loan": ["origination_value", "outstanding_amount"],
    "valuation": [
        "market_value",
        "adopted_rate_sqm",
        "restricted_marketing_value",
        "reinstatement_value",
    ],
    "market_transaction": [
        "area_source_value",
        "area_sqm",
        "value_qar",
        "share_area_sqm",
        "share_value_qar",
        "rate_sqm",
    ],
    "district_index": ["median_rate_sqm"],
    "comparable": ["area_sqm", "price", "rate_sqm", "adjusted_rate_sqm"],
}
SHARES = {
    "shares_sold": 1200,
    "shares_total": 2400,
    "share_area_sqm": Decimal("450.00"),
    "share_value_qar": Decimal("3600000.00"),
    "is_partial_share": True,
}

REFUSED_CHECKS: list[tuple[str, str, dict[str, Any]]] = [
    *(
        (
            f"ck_{table}_not_nan",
            table,
            (SHARES if column.startswith("share_") else {}) | {column: NAN},
        )
        for table, columns in NO_NAN.items()
        for column in columns
    ),
    *(
        ("ck_market_transaction_shares", "market_transaction", SHARES | change)
        for change in (
            {"shares_total": None, "is_partial_share": False},
            {"shares_sold": None, "is_partial_share": False},
            {"share_area_sqm": None},
            {"share_value_qar": None},
            {"shares_sold": 3000, "is_partial_share": False},
            {"shares_sold": 0},
            {"share_area_sqm": Decimal(0)},
            {"share_value_qar": Decimal(-1)},
        )
    ),
    ("ck_user_role", "user", {"role": "OWNER"}),
    ("ck_user_failed_logins", "user", {"failed_logins": -1}),
    ("ck_property_property_type", "property", BAD_TYPE),
    ("ck_property_areas", "property", {"plot_area_sqm": Decimal(0)}),
    ("ck_property_areas", "property", {"bua_sqm": Decimal(-1)}),
    ("ck_property_areas", "property", {"unit_area_sqm": Decimal(0)}),
    ("ck_loan_borrower_category", "loan", {"borrower_category": "x"}),
    ("ck_loan_purpose", "loan", {"purpose": "x"}),
    ("ck_loan_amounts", "loan", {"origination_value": Decimal(-1)}),
    ("ck_loan_amounts", "loan", {"outstanding_amount": Decimal(-1)}),
    ("ck_valuation_status", "valuation", {"status": "old"}),
    ("ck_valuation_origin", "valuation", {"origin": "x"}),
    ("ck_valuation_approach", "valuation", {"approach": "x"}),
    ("ck_valuation_method", "valuation", {"method": "x"}),
    ("ck_valuation_rate_basis", "valuation", {"rate_basis": "roof"}),
    ("ck_valuation_uploaded", "valuation", {"status": "uploaded"}),
    ("ck_valuation_second", "valuation", {"status": "second"}),
    (
        "ck_valuation_rate_has_basis",
        "valuation",
        {"adopted_rate_sqm": Decimal("8000.00"), "rate_basis": None},
    ),
    *(
        ("ck_valuation_amounts", "valuation", change)
        for change in (
            {"market_value": Decimal(0)},
            {"market_value": Decimal(-5)},
            {"adopted_rate_sqm": Decimal(0), "rate_basis": "plot"},
            {"restricted_marketing_value": Decimal(-1)},
            {"restricted_marketing_period_days": -1},
            {"reinstatement_value": Decimal(-1)},
            {"historic_defect_count": -1},
        )
    ),
    (
        "ck_market_transaction_amounts",
        "market_transaction",
        {"area_source_value": Decimal(-5)},
    ),
    (
        "ck_market_transaction_amounts",
        "market_transaction",
        {"area_source_value": Decimal(0)},
    ),
    ("ck_valuation_required", "valuation", {"source_ref": None}),
    ("ck_valuation_required", "valuation", {"ingestion_run_id": None}),
    ("ck_valuation_required", "valuation", {"valuer_firm_id": None}),
    ("ck_valuation_required", "valuation", {"valuation_date": None}),
    ("ck_valuation_required", "valuation", {"market_value": None}),
    (
        "ck_valuation_required",
        "valuation",
        {"status": "uploaded", "origin": "uploaded_report", "ingestion_run_id": None},
    ),
    (
        "ck_valuation_required",
        "valuation",
        {"status": "uploaded", "origin": "uploaded_report", "source_ref": None},
    ),
    (
        "ck_valuation_uploaded",
        "valuation",
        {"origin": "uploaded_report", "source_ref": None, "ingestion_run_id": None},
    ),
    ("ck_data_source_name", "data_source", {"name": "x"}),
    ("ck_data_source_adapter", "data_source", {"adapter": "x"}),
    ("ck_data_source_record_count", "data_source", {"record_count": -1}),
    ("ck_ingestion_run_counts", "ingestion_run", {"received": -1}),
    ("ck_ingestion_run_counts", "ingestion_run", {"loaded": -1}),
    ("ck_ingestion_run_counts", "ingestion_run", {"rejected": -1}),
    ("ck_market_transaction_property_type", "market_transaction", BAD_TYPE),
    ("ck_market_transaction_area_basis", "market_transaction", BAD_BASIS),
    ("ck_market_transaction_amounts", "market_transaction", {"area_sqm": Decimal(0)}),
    ("ck_market_transaction_amounts", "market_transaction", {"value_qar": Decimal(0)}),
    ("ck_market_transaction_amounts", "market_transaction", {"rate_sqm": Decimal(0)}),
    (
        "ck_market_transaction_period",
        "market_transaction",
        {"period_start": dt.date(2026, 11, 11)},
    ),
    (
        "ck_market_transaction_partial_share",
        "market_transaction",
        SHARES | {"is_partial_share": False},
    ),
    (
        "ck_market_transaction_partial_share",
        "market_transaction",
        SHARES | {"shares_sold": 2400},
    ),
    (
        "ck_market_transaction_partial_share",
        "market_transaction",
        {"is_partial_share": True},
    ),
    ("ck_district_index_property_type", "district_index", BAD_TYPE),
    ("ck_district_index_area_basis", "district_index", BAD_BASIS),
    ("ck_district_index_quarter", "district_index", {"quarter": dt.date(2026, 11, 1)}),
    ("ck_district_index_quarter", "district_index", {"quarter": dt.date(2026, 10, 2)}),
    ("ck_district_index_confidence", "district_index", {"confidence": "x"}),
    ("ck_district_index_n", "district_index", {"n": -1}),
    ("ck_valuer_scorecard_counts", "valuer_scorecard", {"volume": -1}),
    ("ck_valuer_scorecard_counts", "valuer_scorecard", {"deviation_count": -1}),
    ("ck_valuer_scorecard_counts", "valuer_scorecard", {"historic_defect_count": -1}),
    ("ck_valuer_scorecard_counts", "valuer_scorecard", {"rotation_count": -1}),
    (
        "ck_valuer_scorecard_interval",
        "valuer_scorecard",
        {"deviation_ci_lower_pct": Decimal(2), "deviation_ci_upper_pct": Decimal(1)},
    ),
    ("ck_report_size_bytes", "report", {"size_bytes": 0}),
    ("ck_report_page_page_no", "report_page", {"page_no": 0}),
    ("ck_extracted_field_status", "extracted_field", {"status": "x"}),
    ("ck_extracted_field_citation", "extracted_field", {"status": "found"}),
    (
        "ck_extracted_field_citation",
        "extracted_field",
        {"status": "found", "page_no": 1},
    ),
    (
        "ck_extracted_field_citation",
        "extracted_field",
        {"status": "found", "quote": "x"},
    ),
    ("ck_comparable_position", "comparable", {"position": 0}),
    ("ck_comparable_citation", "comparable", {"citation_verified": True}),
    (
        "ck_comparable_citation",
        "comparable",
        {"citation_verified": True, "page_no": 1},
    ),
    (
        "ck_comparable_citation",
        "comparable",
        {"citation_verified": True, "quote": "x"},
    ),
    ("ck_comparable_property_type", "comparable", BAD_TYPE),
    ("ck_comparable_area_basis", "comparable", BAD_BASIS),
    ("ck_finding_severity", "finding", {"severity": "green"}),
    ("ck_finding_reviewer_status", "finding", {"reviewer_status": "accepted"}),
    ("ck_audit_log_seq", "audit_log", {"seq": 0}),
    ("ck_audit_log_category", "audit_log", {"category": "x"}),
    ("ck_audit_log_hashes", "audit_log", {"prev_hash": "A" * 64}),
    ("ck_audit_log_hashes", "audit_log", {"row_hash": "a" * 63}),
    ("ck_audit_anchor_head_hash", "audit_anchor", {"head_hash": "x"}),
    ("ck_audit_chain_head_head_hash", "audit_chain_head", {"head_hash": "x"}),
    ("ck_job_progress_pct", "job", {"progress_pct": 101}),
    ("ck_job_progress_pct", "job", {"progress_pct": -1}),
    ("ck_job_attempts", "job", {"attempts": -1}),
    ("ck_llm_call_counts", "llm_call", {"latency_ms": -1}),
    ("ck_llm_call_counts", "llm_call", {"tokens_in": -1}),
    ("ck_llm_call_counts", "llm_call", {"tokens_out": -1}),
]
# (index or constraint, table, the columns that must not repeat, values for both)
REFUSED_REPEATS: list[tuple[str, str, list[str], dict[str, Any]]] = [
    ("uq_user_username", "user", ["username"], {}),
    ("uq_user_email", "user", ["email"], {}),
    ("uq_session_token_hash", "session", ["token_hash"], {}),
    ("uq_municipality_name", "municipality", ["name"], {}),
    ("uq_district_municipality_id_name", "district", ["municipality_id", "name"], {}),
    ("uq_valuer_firm_code", "valuer_firm", ["code"], {}),
    ("uq_valuer_firm_source_ref", "valuer_firm", ["source_ref"], {}),
    ("uq_valuer_registration_no", "valuer", ["registration_no"], {}),
    ("uq_borrower_group_ref", "borrower_group", ["ref"], {}),
    ("uq_borrower_group_source_ref", "borrower_group", ["source_ref"], {}),
    ("uq_property_ref", "property", ["ref"], {}),
    ("uq_property_source_ref", "property", ["source_ref"], {}),
    ("uq_loan_ref", "loan", ["ref"], {}),
    ("uq_loan_source_ref", "loan", ["source_ref"], {}),
    ("uq_valuation_source_ref", "valuation", ["source_ref"], {}),
    ("uq_valuation_current", "valuation", ["property_id"], {"status": "current"}),
    ("uq_data_source_name", "data_source", ["name"], {}),
    (
        "uq_market_transaction_data_source_id_source_reference",
        "market_transaction",
        ["data_source_id", "source_reference"],
        {},
    ),
    ("uq_district_index_cell", "district_index", ["district_id"], {}),
    ("uq_valuer_scorecard_valuer_firm_id", "valuer_scorecard", ["valuer_firm_id"], {}),
    ("uq_report_ref", "report", ["ref"], {}),
    ("uq_report_object_key", "report", ["object_key"], {}),
    ("uq_report_page_report_id_page_no", "report_page", ["report_id"], {}),
    (
        "uq_extracted_field_report_id_field_key",
        "extracted_field",
        ["report_id", "field_key"],
        {},
    ),
    ("uq_comparable_report_id_position", "comparable", ["report_id"], {}),
    ("uq_audit_log_seq", "audit_log", ["seq"], {}),
    ("uq_job_idempotency_key", "job", ["idempotency_key"], {}),
    ("uq_config_version_name_version", "config_version", ["name", "version"], {}),
]


def _refused_by(error: sa.exc.IntegrityError) -> str | None:
    name: str | None = error.orig.diag.constraint_name  # type: ignore[union-attr]
    return name


@pytest.mark.parametrize(("constraint", "table", "changes"), REFUSED_CHECKS)
def test_db_012_checks_refuse_bad_values(
    connection: sa.Connection,
    tables: sa.MetaData,
    constraint: str,
    table: str,
    changes: dict[str, Any],
) -> None:
    if table == "audit_chain_head":
        connection.execute(sa.delete(tables.tables[table]))
    with pytest.raises(sa.exc.IntegrityError) as refused:
        rows.insert(connection, tables, table, **changes)
    assert _refused_by(refused.value) == constraint


@pytest.mark.parametrize(
    ("table", "changes"),
    [
        (
            "market_transaction",
            SHARES,
        ),
        (
            "market_transaction",
            SHARES | {"shares_sold": 2400, "is_partial_share": False},
        ),
        # D-31: zero is allowed for these, on a collateral system row.
        (
            "valuation",
            {
                "adopted_rate_sqm": Decimal("8000.00"),
                "restricted_marketing_value": Decimal(0),
                "restricted_marketing_period_days": 0,
                "reinstatement_value": Decimal(0),
                "historic_defect_count": 0,
            },
        ),
        # D-30: a report may state a rate and an area without their basis.
        (
            "comparable",
            {
                "area_sqm": Decimal("900.00"),
                "rate_sqm": Decimal("8000.00"),
                "area_basis": None,
            },
        ),
        ("extracted_field", {"status": "found", "page_no": 1, "quote": "x"}),
        ("comparable", {"citation_verified": True, "page_no": 1, "quote": "x"}),
        (
            "loan",
            {"origination_value": Decimal(0), "outstanding_amount": Decimal(0)},
        ),
        ("job", {"progress_pct": 100}),
        ("district_index", {"n": 0, "quarter": dt.date(2026, 1, 1)}),
        ("district_index", {"quarter": dt.date(2026, 4, 1)}),
        ("district_index", {"quarter": dt.date(2026, 7, 1)}),
        (
            "valuer_scorecard",
            {
                "deviation_ci_lower_pct": Decimal(1),
                "deviation_ci_upper_pct": Decimal(1),
            },
        ),
    ],
)
def test_db_012_checks_accept_the_values_the_spec_allows(
    connection: sa.Connection,
    tables: sa.MetaData,
    table: str,
    changes: dict[str, Any],
) -> None:
    """The other side of each rule: its boundary, and a complete citation."""
    rows.insert(connection, tables, table, **changes)


@pytest.mark.parametrize(("constraint", "table", "same", "both"), REFUSED_REPEATS)
def test_db_012_unique_rules_refuse_repeats(
    connection: sa.Connection,
    tables: sa.MetaData,
    constraint: str,
    table: str,
    same: list[str],
    both: dict[str, Any],
) -> None:
    first = rows.insert(connection, tables, table, **both)
    with pytest.raises(sa.exc.IntegrityError) as refused:
        rows.insert(connection, tables, table, **both, **{c: first[c] for c in same})
    assert _refused_by(refused.value) == constraint


def test_db_005_username_and_email_ignore_case(
    connection: sa.Connection, tables: sa.MetaData
) -> None:
    rows.insert(connection, tables, "user", username="Head1", email="Head1@x.test")
    for changes in ({"username": "hEAD1"}, {"email": "head1@X.test"}):
        with (
            pytest.raises(sa.exc.IntegrityError),
            connection.begin_nested(),
        ):
            rows.insert(connection, tables, "user", **changes)


def test_db_009_one_report_per_valuation(
    connection: sa.Connection, tables: sa.MetaData
) -> None:
    valuation = rows.insert(connection, tables, "valuation")["id"]
    rows.insert(connection, tables, "report", valuation_id=valuation)
    rows.insert(connection, tables, "report")  # no property matched (FR-1-10)
    rows.insert(connection, tables, "report")
    with pytest.raises(sa.exc.IntegrityError) as refused:
        rows.insert(connection, tables, "report", valuation_id=valuation)
    assert _refused_by(refused.value) == "uq_report_valuation_id"


def test_db_010_chain_head_has_exactly_one_row(
    connection: sa.Connection, tables: sa.MetaData
) -> None:
    head = tables.tables["audit_chain_head"]
    found = connection.execute(sa.select(head.c.head_seq, head.c.head_hash)).all()
    assert [tuple(row) for row in found] == [(0, "0" * 64)]
    with pytest.raises(sa.exc.IntegrityError) as refused:
        rows.insert(connection, tables, "audit_chain_head")
    assert _refused_by(refused.value) == "uq_audit_chain_head_one_row"


def test_db_011_one_active_configuration_per_name(
    connection: sa.Connection, tables: sa.MetaData
) -> None:
    rows.insert(connection, tables, "config_version", name="bands", active=True)
    rows.insert(connection, tables, "config_version", name="bands", version=2)
    with pytest.raises(sa.exc.IntegrityError) as refused:
        rows.insert(
            connection, tables, "config_version", name="bands", version=3, active=True
        )
    assert _refused_by(refused.value) == "uq_config_version_active"


def test_db_007_uploaded_valuation_may_leave_values_out(
    connection: sa.Connection, tables: sa.MetaData
) -> None:
    """FR-1-9: a report may not state them."""
    rows.insert(
        connection,
        tables,
        "valuation",
        status="uploaded",
        origin="uploaded_report",
        source_ref=None,
        ingestion_run_id=None,
        valuer_firm_id=None,
        valuation_date=None,
        market_value=None,
        approach=None,
        method=None,
        rate_basis=None,
    )


def test_db_007_uploaded_report_keeps_a_wrong_figure(
    connection: sa.Connection, tables: sa.MetaData
) -> None:
    """Stored as the report says it, so that it can be flagged (D-30, D-31)."""
    rows.insert(
        connection,
        tables,
        "valuation",
        status="uploaded",
        origin="uploaded_report",
        source_ref=None,
        ingestion_run_id=None,
        market_value=Decimal(-5),
        adopted_rate_sqm=Decimal(0),
        rate_basis=None,
    )


def test_db_007_other_valuations_may_stand_beside_the_current_one(
    connection: sa.Connection, tables: sa.MetaData
) -> None:
    """Only `current` is limited to one per property (§12.10)."""
    current = rows.insert(connection, tables, "valuation", status="current")
    same = {"property_id": current["property_id"]}
    for status in ("superseded", "superseded", "second", "second"):
        second = status == "second"
        rows.insert(
            connection,
            tables,
            "valuation",
            status=status,
            is_second_valuation=second,
            **same,
        )
    for _ in range(2):
        rows.insert(
            connection,
            tables,
            "valuation",
            status="uploaded",
            origin="uploaded_report",
            source_ref=None,
            ingestion_run_id=None,
            **same,
        )


def test_db_004_versioned_models_start_at_1_and_refuse_a_stale_update(
    connection: sa.Connection,
) -> None:
    """FR-9-9: the second of two edits of the same version is refused."""
    session = Session(bind=connection, join_transaction_mode="create_savepoint")
    row = Municipality(name="First", created_at=rows.NOW, updated_at=rows.NOW)
    session.add(row)
    session.commit()
    assert row.version == 1
    table = Municipality.__table__
    mine = table.c.id == row.id
    connection.execute(sa.update(table).where(mine).values(name="Other", version=2))
    row.name = "Stale"
    with pytest.raises(StaleDataError):
        session.flush()
    session.close()


@pytest.mark.parametrize(
    "mapper", Base.registry.mappers, ids=lambda m: m.class_.__name__
)
def test_db_004_exactly_the_marked_models_are_versioned(mapper: Any) -> None:
    column = mapper.version_id_col
    versioned = column is not None and column.name == "version"
    assert versioned is (mapper.local_table.name in spec.VERSIONED)


def test_db_004_every_money_and_area_column_refuses_nan(
    connection: sa.Connection,
) -> None:
    """numeric(18,2) is money or a rate and numeric(14,2) an area (D-27)."""
    found = _all(
        connection,
        "SELECT table_name, column_name FROM information_schema.columns "
        "WHERE table_schema = 'public' AND numeric_scale = 2",
    )
    listed = {(table, column) for table, names in NO_NAN.items() for column in names}
    assert set(found) | {("market_transaction", "area_source_value")} == listed


def test_db_012_every_rule_in_the_database_is_tested(migrated: Server) -> None:
    """No check or unique rule exists that the tests above do not name."""
    tested = {c for c, _, _ in REFUSED_CHECKS} | {c for c, *_ in REFUSED_REPEATS}
    tested |= {
        "uq_report_valuation_id",
        "uq_audit_chain_head_one_row",
        "uq_config_version_active",
    }
    with migrated.migration.connect() as connection:
        checks = _all(
            connection,
            "SELECT conname FROM pg_constraint WHERE contype = 'c' "
            "AND connamespace = 'public'::regnamespace",
        )
        unique = _all(
            connection,
            "SELECT c.relname FROM pg_index i JOIN pg_class c ON c.oid = i.indexrelid "
            "JOIN pg_class t ON t.oid = i.indrelid "
            "WHERE i.indisunique AND NOT i.indisprimary "
            "AND t.relnamespace = 'public'::regnamespace",
        )
    assert {name for (name,) in checks + unique} == tested


def test_db_004_a_used_row_cannot_be_deleted(
    connection: sa.Connection, tables: sa.MetaData
) -> None:
    district = rows.insert(connection, tables, "district")
    municipality = tables.tables["municipality"]
    with pytest.raises(sa.exc.IntegrityError):
        connection.execute(
            sa.delete(municipality).where(
                municipality.c.id == district["municipality_id"]
            )
        )


def test_adr_0003_no_column_uses_floating_point(connection: sa.Connection) -> None:
    found = _all(
        connection,
        "SELECT table_name, column_name FROM information_schema.columns "
        "WHERE table_schema = 'public' AND data_type IN ('real', 'double precision')",
    )
    assert found == []
