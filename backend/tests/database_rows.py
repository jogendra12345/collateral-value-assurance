"""One valid row per table, with its parents, for the refused-write tests (DB-012)."""

import datetime as dt
import uuid
from decimal import Decimal
from typing import Any

import database_tables as spec
import sqlalchemy as sa

NOW = dt.datetime(2026, 12, 1, 9, 0, tzinfo=dt.UTC)
DAY = dt.date(2026, 11, 10)
HASH = "a" * 64
Row = dict[str, Any]


def _unique() -> str:
    return uuid.uuid4().hex


def own_values(table: str) -> Row:
    """Valid values of the table's own columns; foreign keys are added by `insert`."""
    u = _unique()
    n = uuid.uuid4().int % 10**9 + 1
    values: dict[str, Row] = {
        "user": {
            "username": u,
            "email": f"{u}@example.test",
            "name": "Test user",
            "role": "REVIEWER",
            "password_hash": "x",
            "status": "x",
            "failed_logins": 0,
        },
        "session": {
            "token_hash": u,
            "csrf_token_hash": u,
            "last_seen_at": NOW,
            "expires_at": NOW,
        },
        "municipality": {"name": u},
        "district": {"name": u},
        "valuer_firm": {
            "code": u,
            "name": "Firm",
            "on_panel": True,
            "panel_expiry_date": DAY,
            "rics_regulated": True,
            "source_ref": u,
        },
        "valuer": {"name": "V", "registration_no": u, "registration_expiry": DAY},
        "borrower_group": {"ref": u, "source_ref": u},
        "property": {"ref": u, "source_ref": u, "property_type": "residence"},
        "loan": {
            "ref": u,
            "source_ref": u,
            "borrower_ref": u,
            "borrower_category": "resident",
            "purpose": "residential",
            "origination_value": Decimal("1.00"),
            "outstanding_amount": Decimal("1.00"),
            "start_date": DAY,
        },
        "valuation": {
            "valuation_date": DAY,
            "approach": "market",
            "method": "comparison",
            "market_value": Decimal("7650000.00"),
            "rate_basis": "plot",
            "is_second_valuation": False,
            "status": "superseded",
            "origin": "collateral_system",
            "source_ref": u,
        },
        "data_source": {
            "name": "moj_weekly",
            "adapter": "simulated",
            "record_count": 0,
        },
        "ingestion_run": {
            "started_at": NOW,
            "status": "x",
            "received": 0,
            "loaded": 0,
            "rejected": 0,
        },
        "market_transaction": {
            "source_reference": u,
            "transaction_ref": u,
            "parcel_ref": u,
            "source_property_label": "Villa",
            "property_type": "residence",
            "area_source_value": Decimal("900.123"),
            "area_source_unit": "sqm",
            "area_basis": "plot",
            "area_sqm": Decimal("900.12"),
            "value_qar": Decimal("7200000.00"),
            "is_partial_share": False,
            "rate_sqm": Decimal("7998.93"),
            "period_start": DAY,
            "period_end": DAY,
        },
        "market_rejected_row": {"raw": {}, "reasons": ["x"]},
        "district_index": {
            "property_type": "residence",
            "area_basis": "plot",
            "quarter": dt.date(2026, 10, 1),
            "median_rate_sqm": Decimal("8000.00"),
            "index_value": Decimal("100.1234567"),
            "n": 30,
            "method": "x",
            "confidence": "high",
        },
        "valuer_scorecard": {
            "refreshed_at": NOW,
            "volume": 0,
            "value_share_pct": Decimal(0),
            "deviation_count": 0,
            "historic_defect_count": 0,
            "rotation_count": 0,
            "is_flagged": False,
        },
        "report": {
            "ref": u,
            "object_key": u,
            "sha256": HASH,
            "original_filename_sanitised": "r.pdf",
            "size_bytes": 1,
            "av_status": "x",
            "processing_status": "x",
        },
        "report_page": {
            "page_no": 1,
            "text": "",
            "is_ocr": False,
            "image_object_key": u,
            "words": [],
        },
        "extracted_field": {
            "field_key": u,
            "citation_verified": False,
            "status": "not_found",
        },
        "comparable": {"position": 1, "citation_verified": False},
        "finding": {
            "rule_id": "RC-01",
            "ruleset_version": "1",
            "severity": "red",
            "title": "T",
            "short_title": "S",
            "explanation": "E",
            "reviewer_status": "open",
        },
        "audit_log": {
            "seq": n,
            "category": "change",
            "action": "x",
            "occurred_at": NOW,
            "prev_hash": HASH,
            "row_hash": HASH,
        },
        "audit_anchor": {
            "seq_upto": 1,
            "head_hash": HASH,
            "written_at": NOW,
            "export_object_key": u,
        },
        "audit_chain_head": {"head_seq": 0, "head_hash": HASH},
        "job": {
            "type": "x",
            "idempotency_key": u,
            "status": "x",
            "attempts": 0,
            "progress_pct": 0,
            "dead_lettered": False,
        },
        "config_version": {
            "name": u,
            "version": 1,
            "content": {},
            "reason": "x",
            "active": False,
        },
        "llm_call": {
            "prompt_id": "x",
            "prompt_version": 1,
            "input_hash": HASH,
            "provider": "fake",
            "model": "fake",
            "latency_ms": 0,
        },
    }
    return values[table]


def _data_source(connection: sa.Connection, tables: sa.MetaData) -> uuid.UUID | None:
    """The one data source a test needs (its name comes from a fixed list)."""
    found: uuid.UUID | None = connection.scalar(
        sa.select(tables.tables["data_source"].c.id)
    )
    return found


def insert(
    connection: sa.Connection, tables: sa.MetaData, table: str, **changes: Any
) -> Row:
    """Insert one valid row with `changes`, and any parent it needs; return it."""
    row: Row = {"id": uuid.uuid4(), "created_at": NOW, "updated_at": NOW}
    if table in spec.VERSIONED:
        row["version"] = 1
    row |= own_values(table) | changes
    for column, target in spec.foreign_keys(table).items():
        kind, null = spec.columns(table)[column]
        needed = table == "valuation" and column in (
            "valuer_firm_id",
            "ingestion_run_id",
        )
        if column in row or (null and not needed):
            continue
        shared = _data_source(connection, tables) if target == "data_source" else None
        row[column] = shared or insert(connection, tables, target)["id"]
    connection.execute(sa.insert(tables.tables[table]).values(**row))
    return row
