"""The 27 tables (DB-004 to DB-011).

Revision ID: 0001
Revises:
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "user",
        sa.Column("username", sa.Text(), nullable=False),
        sa.Column("email", sa.Text(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("role", sa.Text(), nullable=False),
        sa.Column("password_hash", sa.Text(), nullable=False),
        sa.Column("mfa_secret", sa.LargeBinary(), nullable=True),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("failed_logins", sa.Integer(), nullable=False),
        sa.Column("locked_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.CheckConstraint(
            "role IN ('REVIEWER', 'HEAD_VALUATION', 'AUDITOR', 'CREDIT_RISK', 'ADMIN')",
            name=op.f("ck_user_role"),
        ),
        sa.CheckConstraint("failed_logins >= 0", name=op.f("ck_user_failed_logins")),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["user.id"],
            name=op.f("fk_user_created_by"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["updated_by"],
            ["user.id"],
            name=op.f("fk_user_updated_by"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_user")),
    )
    op.create_index(op.f("ix_user_created_by"), "user", ["created_by"], unique=False)
    op.create_index(op.f("ix_user_updated_by"), "user", ["updated_by"], unique=False)
    op.create_index(
        "uq_user_email", "user", [sa.literal_column("lower(email)")], unique=True
    )
    op.create_index(
        "uq_user_username", "user", [sa.literal_column("lower(username)")], unique=True
    )
    op.create_table(
        "audit_anchor",
        sa.Column("seq_upto", sa.BigInteger(), nullable=False),
        sa.Column("head_hash", sa.Text(), nullable=False),
        sa.Column("written_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("export_object_key", sa.Text(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.CheckConstraint(
            "head_hash ~ '^[0-9a-f]{64}$'", name=op.f("ck_audit_anchor_head_hash")
        ),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["user.id"],
            name=op.f("fk_audit_anchor_created_by"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["updated_by"],
            ["user.id"],
            name=op.f("fk_audit_anchor_updated_by"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_audit_anchor")),
    )
    op.create_index(
        op.f("ix_audit_anchor_created_by"), "audit_anchor", ["created_by"], unique=False
    )
    op.create_index(
        op.f("ix_audit_anchor_updated_by"), "audit_anchor", ["updated_by"], unique=False
    )
    op.create_table(
        "audit_chain_head",
        sa.Column("head_seq", sa.BigInteger(), nullable=False),
        sa.Column("head_hash", sa.Text(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.CheckConstraint(
            "head_hash ~ '^[0-9a-f]{64}$'", name=op.f("ck_audit_chain_head_head_hash")
        ),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["user.id"],
            name=op.f("fk_audit_chain_head_created_by"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["updated_by"],
            ["user.id"],
            name=op.f("fk_audit_chain_head_updated_by"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_audit_chain_head")),
    )
    op.create_index(
        op.f("ix_audit_chain_head_created_by"),
        "audit_chain_head",
        ["created_by"],
        unique=False,
    )
    op.create_index(
        op.f("ix_audit_chain_head_updated_by"),
        "audit_chain_head",
        ["updated_by"],
        unique=False,
    )
    op.create_index(
        "uq_audit_chain_head_one_row",
        "audit_chain_head",
        [sa.literal_column("(true)")],
        unique=True,
    )
    op.create_table(
        "audit_log",
        sa.Column("seq", sa.BigInteger(), nullable=False),
        sa.Column("category", sa.Text(), nullable=False),
        sa.Column("actor_id", sa.Uuid(), nullable=True),
        sa.Column("action", sa.Text(), nullable=False),
        sa.Column("entity", sa.Text(), nullable=True),
        sa.Column("entity_id", sa.Text(), nullable=True),
        sa.Column(
            "before",
            postgresql.JSONB(none_as_null=True, astext_type=sa.Text()),
            nullable=True,
        ),
        sa.Column(
            "after",
            postgresql.JSONB(none_as_null=True, astext_type=sa.Text()),
            nullable=True,
        ),
        sa.Column("ip", postgresql.INET(), nullable=True),
        sa.Column("request_id", sa.Text(), nullable=True),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("prev_hash", sa.Text(), nullable=False),
        sa.Column("row_hash", sa.Text(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.CheckConstraint(
            "category IN ('change', 'security', 'access')",
            name=op.f("ck_audit_log_category"),
        ),
        sa.CheckConstraint(
            "prev_hash ~ '^[0-9a-f]{64}$' AND row_hash ~ '^[0-9a-f]{64}$'",
            name=op.f("ck_audit_log_hashes"),
        ),
        sa.CheckConstraint("seq >= 1", name=op.f("ck_audit_log_seq")),
        sa.ForeignKeyConstraint(
            ["actor_id"],
            ["user.id"],
            name=op.f("fk_audit_log_actor_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["user.id"],
            name=op.f("fk_audit_log_created_by"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["updated_by"],
            ["user.id"],
            name=op.f("fk_audit_log_updated_by"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_audit_log")),
        sa.UniqueConstraint("seq", name=op.f("uq_audit_log_seq")),
    )
    op.create_index(
        op.f("ix_audit_log_actor_id"), "audit_log", ["actor_id"], unique=False
    )
    op.create_index(
        op.f("ix_audit_log_created_by"), "audit_log", ["created_by"], unique=False
    )
    op.create_index(
        op.f("ix_audit_log_updated_by"), "audit_log", ["updated_by"], unique=False
    )
    op.create_table(
        "config_version",
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column(
            "content",
            postgresql.JSONB(none_as_null=True, astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column("changed_by", sa.Uuid(), nullable=True),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.ForeignKeyConstraint(
            ["changed_by"],
            ["user.id"],
            name=op.f("fk_config_version_changed_by"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["user.id"],
            name=op.f("fk_config_version_created_by"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["updated_by"],
            ["user.id"],
            name=op.f("fk_config_version_updated_by"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_config_version")),
        sa.UniqueConstraint(
            "name", "version", name=op.f("uq_config_version_name_version")
        ),
    )
    op.create_index(
        op.f("ix_config_version_changed_by"),
        "config_version",
        ["changed_by"],
        unique=False,
    )
    op.create_index(
        op.f("ix_config_version_created_by"),
        "config_version",
        ["created_by"],
        unique=False,
    )
    op.create_index(
        op.f("ix_config_version_updated_by"),
        "config_version",
        ["updated_by"],
        unique=False,
    )
    op.create_index(
        "uq_config_version_active",
        "config_version",
        ["name"],
        unique=True,
        postgresql_where=sa.text("active"),
    )
    op.create_table(
        "data_source",
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("adapter", sa.Text(), nullable=False),
        sa.Column("schedule", sa.Text(), nullable=True),
        sa.Column("last_success_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("record_count", sa.Integer(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.CheckConstraint(
            "adapter IN ('simulated', 'prod')", name=op.f("ck_data_source_adapter")
        ),
        sa.CheckConstraint(
            "name IN ('moj_weekly', 'collateral_system', 'valuer_registry')",
            name=op.f("ck_data_source_name"),
        ),
        sa.CheckConstraint(
            "record_count >= 0", name=op.f("ck_data_source_record_count")
        ),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["user.id"],
            name=op.f("fk_data_source_created_by"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["updated_by"],
            ["user.id"],
            name=op.f("fk_data_source_updated_by"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_data_source")),
        sa.UniqueConstraint("name", name=op.f("uq_data_source_name")),
    )
    op.create_index(
        op.f("ix_data_source_created_by"), "data_source", ["created_by"], unique=False
    )
    op.create_index(
        op.f("ix_data_source_updated_by"), "data_source", ["updated_by"], unique=False
    )
    op.create_table(
        "job",
        sa.Column("type", sa.Text(), nullable=False),
        sa.Column("idempotency_key", sa.Text(), nullable=False),
        sa.Column("entity_id", sa.Uuid(), nullable=True),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("progress_pct", sa.Integer(), nullable=False),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("dead_lettered", sa.Boolean(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.CheckConstraint("attempts >= 0", name=op.f("ck_job_attempts")),
        sa.CheckConstraint(
            "progress_pct BETWEEN 0 AND 100", name=op.f("ck_job_progress_pct")
        ),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["user.id"],
            name=op.f("fk_job_created_by"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["updated_by"],
            ["user.id"],
            name=op.f("fk_job_updated_by"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_job")),
        sa.UniqueConstraint("idempotency_key", name=op.f("uq_job_idempotency_key")),
    )
    op.create_index(op.f("ix_job_created_by"), "job", ["created_by"], unique=False)
    op.create_index(op.f("ix_job_updated_by"), "job", ["updated_by"], unique=False)
    op.create_table(
        "llm_call",
        sa.Column("prompt_id", sa.Text(), nullable=False),
        sa.Column("prompt_version", sa.Integer(), nullable=False),
        sa.Column("input_hash", sa.Text(), nullable=False),
        sa.Column("provider", sa.Text(), nullable=False),
        sa.Column("model", sa.Text(), nullable=False),
        sa.Column("latency_ms", sa.Integer(), nullable=False),
        sa.Column("tokens_in", sa.Integer(), nullable=True),
        sa.Column("tokens_out", sa.Integer(), nullable=True),
        sa.Column(
            "response",
            postgresql.JSONB(none_as_null=True, astext_type=sa.Text()),
            nullable=True,
        ),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.CheckConstraint(
            "latency_ms >= 0 AND tokens_in >= 0 AND tokens_out >= 0",
            name=op.f("ck_llm_call_counts"),
        ),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["user.id"],
            name=op.f("fk_llm_call_created_by"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["updated_by"],
            ["user.id"],
            name=op.f("fk_llm_call_updated_by"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_llm_call")),
    )
    op.create_index(
        op.f("ix_llm_call_created_by"), "llm_call", ["created_by"], unique=False
    )
    op.create_index(
        op.f("ix_llm_call_updated_by"), "llm_call", ["updated_by"], unique=False
    )
    op.create_table(
        "municipality",
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["user.id"],
            name=op.f("fk_municipality_created_by"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["updated_by"],
            ["user.id"],
            name=op.f("fk_municipality_updated_by"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_municipality")),
        sa.UniqueConstraint("name", name=op.f("uq_municipality_name")),
    )
    op.create_index(
        op.f("ix_municipality_created_by"), "municipality", ["created_by"], unique=False
    )
    op.create_index(
        op.f("ix_municipality_updated_by"), "municipality", ["updated_by"], unique=False
    )
    op.create_table(
        "session",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("token_hash", sa.Text(), nullable=False),
        sa.Column("csrf_token_hash", sa.Text(), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ip", postgresql.INET(), nullable=True),
        sa.Column("user_agent", sa.Text(), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["user.id"],
            name=op.f("fk_session_created_by"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["updated_by"],
            ["user.id"],
            name=op.f("fk_session_updated_by"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["user.id"],
            name=op.f("fk_session_user_id"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_session")),
        sa.UniqueConstraint("token_hash", name=op.f("uq_session_token_hash")),
    )
    op.create_index(
        op.f("ix_session_created_by"), "session", ["created_by"], unique=False
    )
    op.create_index(
        op.f("ix_session_updated_by"), "session", ["updated_by"], unique=False
    )
    op.create_index(op.f("ix_session_user_id"), "session", ["user_id"], unique=False)
    op.create_table(
        "district",
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("municipality_id", sa.Uuid(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["user.id"],
            name=op.f("fk_district_created_by"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["municipality_id"],
            ["municipality.id"],
            name=op.f("fk_district_municipality_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["updated_by"],
            ["user.id"],
            name=op.f("fk_district_updated_by"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_district")),
        sa.UniqueConstraint(
            "municipality_id", "name", name=op.f("uq_district_municipality_id_name")
        ),
    )
    op.create_index(
        op.f("ix_district_created_by"), "district", ["created_by"], unique=False
    )
    op.create_index(
        op.f("ix_district_updated_by"), "district", ["updated_by"], unique=False
    )
    op.create_table(
        "ingestion_run",
        sa.Column("data_source_id", sa.Uuid(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("received", sa.Integer(), nullable=False),
        sa.Column("loaded", sa.Integer(), nullable=False),
        sa.Column("rejected", sa.Integer(), nullable=False),
        sa.Column(
            "dq_report",
            postgresql.JSONB(none_as_null=True, astext_type=sa.Text()),
            nullable=True,
        ),
        sa.Column("source_document_key", sa.Text(), nullable=True),
        sa.Column("source_sha256", sa.Text(), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.CheckConstraint(
            "received >= 0 AND loaded >= 0 AND rejected >= 0",
            name=op.f("ck_ingestion_run_counts"),
        ),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["user.id"],
            name=op.f("fk_ingestion_run_created_by"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["data_source_id"],
            ["data_source.id"],
            name=op.f("fk_ingestion_run_data_source_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["updated_by"],
            ["user.id"],
            name=op.f("fk_ingestion_run_updated_by"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_ingestion_run")),
    )
    op.create_index(
        op.f("ix_ingestion_run_created_by"),
        "ingestion_run",
        ["created_by"],
        unique=False,
    )
    op.create_index(
        op.f("ix_ingestion_run_data_source_id"),
        "ingestion_run",
        ["data_source_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_ingestion_run_updated_by"),
        "ingestion_run",
        ["updated_by"],
        unique=False,
    )
    op.create_table(
        "borrower_group",
        sa.Column("ref", sa.Text(), nullable=False),
        sa.Column("source_ref", sa.Text(), nullable=False),
        sa.Column("ingestion_run_id", sa.Uuid(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["user.id"],
            name=op.f("fk_borrower_group_created_by"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["ingestion_run_id"],
            ["ingestion_run.id"],
            name=op.f("fk_borrower_group_ingestion_run_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["updated_by"],
            ["user.id"],
            name=op.f("fk_borrower_group_updated_by"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_borrower_group")),
        sa.UniqueConstraint("ref", name=op.f("uq_borrower_group_ref")),
        sa.UniqueConstraint("source_ref", name=op.f("uq_borrower_group_source_ref")),
    )
    op.create_index(
        op.f("ix_borrower_group_created_by"),
        "borrower_group",
        ["created_by"],
        unique=False,
    )
    op.create_index(
        op.f("ix_borrower_group_ingestion_run_id"),
        "borrower_group",
        ["ingestion_run_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_borrower_group_updated_by"),
        "borrower_group",
        ["updated_by"],
        unique=False,
    )
    op.create_table(
        "district_index",
        sa.Column("district_id", sa.Uuid(), nullable=False),
        sa.Column("property_type", sa.Text(), nullable=False),
        sa.Column("area_basis", sa.Text(), nullable=False),
        sa.Column("quarter", sa.Date(), nullable=False),
        sa.Column("median_rate_sqm", sa.Numeric(precision=18, scale=2), nullable=False),
        sa.Column("index_value", sa.Numeric(), nullable=False),
        sa.Column("n", sa.Integer(), nullable=False),
        sa.Column("method", sa.Text(), nullable=False),
        sa.Column("confidence", sa.Text(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.CheckConstraint(
            "area_basis IN ('plot', 'bua', 'unit')",
            name=op.f("ck_district_index_area_basis"),
        ),
        sa.CheckConstraint(
            "confidence IN ('high', 'medium', 'low')",
            name=op.f("ck_district_index_confidence"),
        ),
        sa.CheckConstraint(
            "property_type IN ('vacant_land', 'residence', 'residential_building', "
            "'residential_unit', 'commercial_admin_building', 'commercial_shop', "
            "'service_building')",
            name=op.f("ck_district_index_property_type"),
        ),
        sa.CheckConstraint(
            "extract(day FROM quarter) = 1 AND extract(month FROM quarter) IN (1, 4, "
            "7, 10)",
            name=op.f("ck_district_index_quarter"),
        ),
        sa.CheckConstraint("n >= 0", name=op.f("ck_district_index_n")),
        sa.CheckConstraint(
            "median_rate_sqm <> 'NaN'",
            name=op.f("ck_district_index_not_nan"),
        ),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["user.id"],
            name=op.f("fk_district_index_created_by"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["district_id"],
            ["district.id"],
            name=op.f("fk_district_index_district_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["updated_by"],
            ["user.id"],
            name=op.f("fk_district_index_updated_by"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_district_index")),
        sa.UniqueConstraint(
            "district_id",
            "property_type",
            "area_basis",
            "quarter",
            name="uq_district_index_cell",
        ),
    )
    op.create_index(
        op.f("ix_district_index_created_by"),
        "district_index",
        ["created_by"],
        unique=False,
    )
    op.create_index(
        op.f("ix_district_index_updated_by"),
        "district_index",
        ["updated_by"],
        unique=False,
    )
    op.create_table(
        "market_rejected_row",
        sa.Column("ingestion_run_id", sa.Uuid(), nullable=False),
        sa.Column(
            "raw",
            postgresql.JSONB(none_as_null=True, astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column(
            "reasons",
            postgresql.JSONB(none_as_null=True, astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["user.id"],
            name=op.f("fk_market_rejected_row_created_by"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["ingestion_run_id"],
            ["ingestion_run.id"],
            name=op.f("fk_market_rejected_row_ingestion_run_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["updated_by"],
            ["user.id"],
            name=op.f("fk_market_rejected_row_updated_by"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_market_rejected_row")),
    )
    op.create_index(
        op.f("ix_market_rejected_row_created_by"),
        "market_rejected_row",
        ["created_by"],
        unique=False,
    )
    op.create_index(
        op.f("ix_market_rejected_row_ingestion_run_id"),
        "market_rejected_row",
        ["ingestion_run_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_market_rejected_row_updated_by"),
        "market_rejected_row",
        ["updated_by"],
        unique=False,
    )
    op.create_table(
        "market_transaction",
        sa.Column("data_source_id", sa.Uuid(), nullable=False),
        sa.Column("source_reference", sa.Text(), nullable=False),
        sa.Column("transaction_ref", sa.Text(), nullable=False),
        sa.Column("parcel_ref", sa.Text(), nullable=False),
        sa.Column("municipality_id", sa.Uuid(), nullable=False),
        sa.Column("district_id", sa.Uuid(), nullable=False),
        sa.Column("source_property_label", sa.Text(), nullable=False),
        sa.Column("source_planning_label", sa.Text(), nullable=True),
        sa.Column("property_type", sa.Text(), nullable=False),
        sa.Column("area_source_value", sa.Numeric(), nullable=False),
        sa.Column("area_source_unit", sa.Text(), nullable=False),
        sa.Column("area_basis", sa.Text(), nullable=False),
        sa.Column("area_sqm", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("value_qar", sa.Numeric(precision=18, scale=2), nullable=False),
        sa.Column("shares_sold", sa.Integer(), nullable=True),
        sa.Column("shares_total", sa.Integer(), nullable=True),
        sa.Column("share_area_sqm", sa.Numeric(precision=14, scale=2), nullable=True),
        sa.Column("share_value_qar", sa.Numeric(precision=18, scale=2), nullable=True),
        sa.Column("is_partial_share", sa.Boolean(), nullable=False),
        sa.Column("rate_sqm", sa.Numeric(precision=18, scale=2), nullable=False),
        sa.Column("period_start", sa.Date(), nullable=False),
        sa.Column("period_end", sa.Date(), nullable=False),
        sa.Column("transaction_date", sa.Date(), nullable=True),
        sa.Column("ingestion_run_id", sa.Uuid(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.CheckConstraint(
            "area_basis IN ('plot', 'bua', 'unit')",
            name=op.f("ck_market_transaction_area_basis"),
        ),
        sa.CheckConstraint(
            "property_type IN ('vacant_land', 'residence', 'residential_building', "
            "'residential_unit', 'commercial_admin_building', 'commercial_shop', "
            "'service_building')",
            name=op.f("ck_market_transaction_property_type"),
        ),
        sa.CheckConstraint(
            "area_source_value > 0 AND area_sqm > 0 AND value_qar > 0 AND rate_sqm > 0",
            name=op.f("ck_market_transaction_amounts"),
        ),
        sa.CheckConstraint(
            "is_partial_share = coalesce(shares_sold < shares_total, false)",
            name=op.f("ck_market_transaction_partial_share"),
        ),
        sa.CheckConstraint(
            "period_start <= period_end", name=op.f("ck_market_transaction_period")
        ),
        sa.CheckConstraint(
            "area_source_value <> 'NaN' AND "
            "area_sqm <> 'NaN' AND "
            "value_qar <> 'NaN' AND "
            "share_area_sqm <> 'NaN' AND "
            "share_value_qar <> 'NaN' AND "
            "rate_sqm <> 'NaN'",
            name=op.f("ck_market_transaction_not_nan"),
        ),
        sa.CheckConstraint(
            "num_nonnulls(shares_sold, shares_total, share_area_sqm, share_value_qar) "
            "IN (0, 4) AND shares_sold > 0 AND shares_sold <= shares_total "
            "AND share_area_sqm > 0 AND share_value_qar > 0",
            name=op.f("ck_market_transaction_shares"),
        ),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["user.id"],
            name=op.f("fk_market_transaction_created_by"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["data_source_id"],
            ["data_source.id"],
            name=op.f("fk_market_transaction_data_source_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["district_id"],
            ["district.id"],
            name=op.f("fk_market_transaction_district_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["ingestion_run_id"],
            ["ingestion_run.id"],
            name=op.f("fk_market_transaction_ingestion_run_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["municipality_id"],
            ["municipality.id"],
            name=op.f("fk_market_transaction_municipality_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["updated_by"],
            ["user.id"],
            name=op.f("fk_market_transaction_updated_by"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_market_transaction")),
        sa.UniqueConstraint(
            "data_source_id",
            "source_reference",
            name=op.f("uq_market_transaction_data_source_id_source_reference"),
        ),
    )
    op.create_index(
        op.f("ix_market_transaction_created_by"),
        "market_transaction",
        ["created_by"],
        unique=False,
    )
    op.create_index(
        "ix_market_transaction_peers",
        "market_transaction",
        ["district_id", "property_type", "area_basis", "period_end"],
        unique=False,
    )
    op.create_index(
        op.f("ix_market_transaction_ingestion_run_id"),
        "market_transaction",
        ["ingestion_run_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_market_transaction_municipality_id"),
        "market_transaction",
        ["municipality_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_market_transaction_transaction_ref"),
        "market_transaction",
        ["transaction_ref"],
        unique=False,
    )
    op.create_index(
        op.f("ix_market_transaction_updated_by"),
        "market_transaction",
        ["updated_by"],
        unique=False,
    )
    op.create_table(
        "property",
        sa.Column("ref", sa.Text(), nullable=False),
        sa.Column("source_ref", sa.Text(), nullable=False),
        sa.Column("district_id", sa.Uuid(), nullable=False),
        sa.Column("property_type", sa.Text(), nullable=False),
        sa.Column("plot_area_sqm", sa.Numeric(precision=14, scale=2), nullable=True),
        sa.Column("bua_sqm", sa.Numeric(precision=14, scale=2), nullable=True),
        sa.Column("unit_area_sqm", sa.Numeric(precision=14, scale=2), nullable=True),
        sa.Column("plot_no", sa.Text(), nullable=True),
        sa.Column("pin", sa.Text(), nullable=True),
        sa.Column("ingestion_run_id", sa.Uuid(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.CheckConstraint(
            "property_type IN ('vacant_land', 'residence', 'residential_building', "
            "'residential_unit', 'commercial_admin_building', 'commercial_shop', "
            "'service_building')",
            name=op.f("ck_property_property_type"),
        ),
        sa.CheckConstraint(
            "plot_area_sqm > 0 AND bua_sqm > 0 AND unit_area_sqm > 0",
            name=op.f("ck_property_areas"),
        ),
        sa.CheckConstraint(
            "plot_area_sqm <> 'NaN' AND bua_sqm <> 'NaN' AND unit_area_sqm <> 'NaN'",
            name=op.f("ck_property_not_nan"),
        ),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["user.id"],
            name=op.f("fk_property_created_by"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["district_id"],
            ["district.id"],
            name=op.f("fk_property_district_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["ingestion_run_id"],
            ["ingestion_run.id"],
            name=op.f("fk_property_ingestion_run_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["updated_by"],
            ["user.id"],
            name=op.f("fk_property_updated_by"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_property")),
        sa.UniqueConstraint("ref", name=op.f("uq_property_ref")),
        sa.UniqueConstraint("source_ref", name=op.f("uq_property_source_ref")),
    )
    op.create_index(
        op.f("ix_property_created_by"), "property", ["created_by"], unique=False
    )
    op.create_index(
        op.f("ix_property_district_id"), "property", ["district_id"], unique=False
    )
    op.create_index(
        op.f("ix_property_ingestion_run_id"),
        "property",
        ["ingestion_run_id"],
        unique=False,
    )
    op.create_index(op.f("ix_property_pin"), "property", ["pin"], unique=False)
    op.create_index(op.f("ix_property_plot_no"), "property", ["plot_no"], unique=False)
    op.create_index(
        op.f("ix_property_updated_by"), "property", ["updated_by"], unique=False
    )
    op.create_table(
        "valuer_firm",
        sa.Column("code", sa.Text(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("on_panel", sa.Boolean(), nullable=False),
        sa.Column("panel_expiry_date", sa.Date(), nullable=False),
        sa.Column("rics_regulated", sa.Boolean(), nullable=False),
        sa.Column("source_ref", sa.Text(), nullable=False),
        sa.Column("ingestion_run_id", sa.Uuid(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["user.id"],
            name=op.f("fk_valuer_firm_created_by"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["ingestion_run_id"],
            ["ingestion_run.id"],
            name=op.f("fk_valuer_firm_ingestion_run_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["updated_by"],
            ["user.id"],
            name=op.f("fk_valuer_firm_updated_by"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_valuer_firm")),
        sa.UniqueConstraint("code", name=op.f("uq_valuer_firm_code")),
        sa.UniqueConstraint("source_ref", name=op.f("uq_valuer_firm_source_ref")),
    )
    op.create_index(
        op.f("ix_valuer_firm_created_by"), "valuer_firm", ["created_by"], unique=False
    )
    op.create_index(
        op.f("ix_valuer_firm_ingestion_run_id"),
        "valuer_firm",
        ["ingestion_run_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_valuer_firm_updated_by"), "valuer_firm", ["updated_by"], unique=False
    )
    op.create_table(
        "loan",
        sa.Column("ref", sa.Text(), nullable=False),
        sa.Column("source_ref", sa.Text(), nullable=False),
        sa.Column("borrower_ref", sa.Text(), nullable=False),
        sa.Column("borrower_group_id", sa.Uuid(), nullable=False),
        sa.Column("borrower_category", sa.Text(), nullable=False),
        sa.Column("purpose", sa.Text(), nullable=False),
        sa.Column(
            "origination_value", sa.Numeric(precision=18, scale=2), nullable=False
        ),
        sa.Column("property_id", sa.Uuid(), nullable=False),
        sa.Column(
            "outstanding_amount", sa.Numeric(precision=18, scale=2), nullable=False
        ),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("ingestion_run_id", sa.Uuid(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.CheckConstraint(
            "borrower_category IN ('qatari', 'qatari_company', 'resident', "
            "'resident_company', 'non_resident')",
            name=op.f("ck_loan_borrower_category"),
        ),
        sa.CheckConstraint(
            "purpose IN ('residential', 'investment_commercial', 'other_corporate')",
            name=op.f("ck_loan_purpose"),
        ),
        sa.CheckConstraint(
            "origination_value >= 0 AND outstanding_amount >= 0",
            name=op.f("ck_loan_amounts"),
        ),
        sa.CheckConstraint(
            "origination_value <> 'NaN' AND outstanding_amount <> 'NaN'",
            name=op.f("ck_loan_not_nan"),
        ),
        sa.ForeignKeyConstraint(
            ["borrower_group_id"],
            ["borrower_group.id"],
            name=op.f("fk_loan_borrower_group_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["user.id"],
            name=op.f("fk_loan_created_by"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["ingestion_run_id"],
            ["ingestion_run.id"],
            name=op.f("fk_loan_ingestion_run_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["property_id"],
            ["property.id"],
            name=op.f("fk_loan_property_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["updated_by"],
            ["user.id"],
            name=op.f("fk_loan_updated_by"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_loan")),
        sa.UniqueConstraint("ref", name=op.f("uq_loan_ref")),
        sa.UniqueConstraint("source_ref", name=op.f("uq_loan_source_ref")),
    )
    op.create_index(
        op.f("ix_loan_borrower_group_id"), "loan", ["borrower_group_id"], unique=False
    )
    op.create_index(op.f("ix_loan_created_by"), "loan", ["created_by"], unique=False)
    op.create_index(
        op.f("ix_loan_ingestion_run_id"), "loan", ["ingestion_run_id"], unique=False
    )
    op.create_index(op.f("ix_loan_property_id"), "loan", ["property_id"], unique=False)
    op.create_index(op.f("ix_loan_updated_by"), "loan", ["updated_by"], unique=False)
    op.create_table(
        "valuer",
        sa.Column("firm_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("registration_no", sa.Text(), nullable=False),
        sa.Column("registration_expiry", sa.Date(), nullable=False),
        sa.Column("ingestion_run_id", sa.Uuid(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["user.id"],
            name=op.f("fk_valuer_created_by"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["firm_id"],
            ["valuer_firm.id"],
            name=op.f("fk_valuer_firm_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["ingestion_run_id"],
            ["ingestion_run.id"],
            name=op.f("fk_valuer_ingestion_run_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["updated_by"],
            ["user.id"],
            name=op.f("fk_valuer_updated_by"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_valuer")),
        sa.UniqueConstraint("registration_no", name=op.f("uq_valuer_registration_no")),
    )
    op.create_index(
        op.f("ix_valuer_created_by"), "valuer", ["created_by"], unique=False
    )
    op.create_index(op.f("ix_valuer_firm_id"), "valuer", ["firm_id"], unique=False)
    op.create_index(
        op.f("ix_valuer_ingestion_run_id"), "valuer", ["ingestion_run_id"], unique=False
    )
    op.create_index(
        op.f("ix_valuer_updated_by"), "valuer", ["updated_by"], unique=False
    )
    op.create_table(
        "valuer_scorecard",
        sa.Column("valuer_firm_id", sa.Uuid(), nullable=False),
        sa.Column("refreshed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("volume", sa.Integer(), nullable=False),
        sa.Column("value_share_pct", sa.Numeric(), nullable=False),
        sa.Column("deviation_count", sa.Integer(), nullable=False),
        sa.Column("mean_deviation_pct", sa.Numeric(), nullable=True),
        sa.Column("deviation_ci_lower_pct", sa.Numeric(), nullable=True),
        sa.Column("deviation_ci_upper_pct", sa.Numeric(), nullable=True),
        sa.Column("over_10_pct", sa.Numeric(), nullable=True),
        sa.Column("mean_second_valuation_variance_pct", sa.Numeric(), nullable=True),
        sa.Column("historic_defect_count", sa.Integer(), nullable=False),
        sa.Column("median_turnaround_days", sa.Numeric(), nullable=True),
        sa.Column("over_sla_pct", sa.Numeric(), nullable=True),
        sa.Column("rotation_count", sa.Integer(), nullable=False),
        sa.Column("is_flagged", sa.Boolean(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.CheckConstraint(
            "deviation_ci_lower_pct <= deviation_ci_upper_pct",
            name=op.f("ck_valuer_scorecard_interval"),
        ),
        sa.CheckConstraint(
            "volume >= 0 AND deviation_count >= 0 AND historic_defect_count >= 0 AND "
            "rotation_count >= 0",
            name=op.f("ck_valuer_scorecard_counts"),
        ),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["user.id"],
            name=op.f("fk_valuer_scorecard_created_by"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["updated_by"],
            ["user.id"],
            name=op.f("fk_valuer_scorecard_updated_by"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["valuer_firm_id"],
            ["valuer_firm.id"],
            name=op.f("fk_valuer_scorecard_valuer_firm_id"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_valuer_scorecard")),
        sa.UniqueConstraint(
            "valuer_firm_id", name=op.f("uq_valuer_scorecard_valuer_firm_id")
        ),
    )
    op.create_index(
        op.f("ix_valuer_scorecard_created_by"),
        "valuer_scorecard",
        ["created_by"],
        unique=False,
    )
    op.create_index(
        op.f("ix_valuer_scorecard_updated_by"),
        "valuer_scorecard",
        ["updated_by"],
        unique=False,
    )
    op.create_table(
        "valuation",
        sa.Column("property_id", sa.Uuid(), nullable=False),
        sa.Column("valuer_firm_id", sa.Uuid(), nullable=True),
        sa.Column("valuer_id", sa.Uuid(), nullable=True),
        sa.Column("instruction_date", sa.Date(), nullable=True),
        sa.Column("inspection_date", sa.Date(), nullable=True),
        sa.Column("valuation_date", sa.Date(), nullable=True),
        sa.Column("report_date", sa.Date(), nullable=True),
        sa.Column("approach", sa.Text(), nullable=True),
        sa.Column("method", sa.Text(), nullable=True),
        sa.Column("market_value", sa.Numeric(precision=18, scale=2), nullable=True),
        sa.Column("adopted_rate_sqm", sa.Numeric(precision=18, scale=2), nullable=True),
        sa.Column("rate_basis", sa.Text(), nullable=True),
        sa.Column(
            "restricted_marketing_value",
            sa.Numeric(precision=18, scale=2),
            nullable=True,
        ),
        sa.Column("restricted_marketing_period_days", sa.Integer(), nullable=True),
        sa.Column(
            "reinstatement_value", sa.Numeric(precision=18, scale=2), nullable=True
        ),
        sa.Column("is_second_valuation", sa.Boolean(), nullable=False),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("origin", sa.Text(), nullable=False),
        sa.Column("historic_defect_count", sa.Integer(), nullable=True),
        sa.Column("source_ref", sa.Text(), nullable=True),
        sa.Column("ingestion_run_id", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.CheckConstraint(
            "(origin = 'collateral_system' AND source_ref IS NOT NULL AND "
            "ingestion_run_id IS NOT NULL AND valuer_firm_id IS NOT NULL AND "
            "valuation_date IS NOT NULL AND market_value IS NOT NULL) OR (origin = "
            "'uploaded_report' AND source_ref IS NULL AND ingestion_run_id IS NULL)",
            name=op.f("ck_valuation_required"),
        ),
        sa.CheckConstraint(
            "(status = 'uploaded') = (origin = 'uploaded_report')",
            name=op.f("ck_valuation_uploaded"),
        ),
        sa.CheckConstraint(
            "approach IN ('market', 'income', 'cost', 'other')",
            name=op.f("ck_valuation_approach"),
        ),
        sa.CheckConstraint(
            "method IN ('comparison', 'investment_capitalisation', 'dcf', 'profits', "
            "'residual', 'drc', 'other')",
            name=op.f("ck_valuation_method"),
        ),
        sa.CheckConstraint(
            "origin IN ('collateral_system', 'uploaded_report')",
            name=op.f("ck_valuation_origin"),
        ),
        sa.CheckConstraint(
            "rate_basis IN ('plot', 'bua', 'unit')",
            name=op.f("ck_valuation_rate_basis"),
        ),
        sa.CheckConstraint(
            "status IN ('current', 'superseded', 'second', 'uploaded')",
            name=op.f("ck_valuation_status"),
        ),
        sa.CheckConstraint(
            "market_value <> 'NaN' AND "
            "adopted_rate_sqm <> 'NaN' AND "
            "restricted_marketing_value <> 'NaN' AND "
            "reinstatement_value <> 'NaN'",
            name=op.f("ck_valuation_not_nan"),
        ),
        sa.CheckConstraint(
            "origin <> 'collateral_system' OR adopted_rate_sqm IS NULL "
            "OR rate_basis IS NOT NULL",
            name=op.f("ck_valuation_rate_has_basis"),
        ),
        sa.CheckConstraint(
            "origin <> 'collateral_system' OR (market_value > 0 "
            "AND adopted_rate_sqm > 0 AND restricted_marketing_value >= 0 "
            "AND restricted_marketing_period_days >= 0 "
            "AND reinstatement_value >= 0 AND historic_defect_count >= 0)",
            name=op.f("ck_valuation_amounts"),
        ),
        sa.CheckConstraint(
            "status <> 'second' OR is_second_valuation",
            name=op.f("ck_valuation_second"),
        ),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["user.id"],
            name=op.f("fk_valuation_created_by"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["ingestion_run_id"],
            ["ingestion_run.id"],
            name=op.f("fk_valuation_ingestion_run_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["property_id"],
            ["property.id"],
            name=op.f("fk_valuation_property_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["updated_by"],
            ["user.id"],
            name=op.f("fk_valuation_updated_by"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["valuer_firm_id"],
            ["valuer_firm.id"],
            name=op.f("fk_valuation_valuer_firm_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["valuer_id"],
            ["valuer.id"],
            name=op.f("fk_valuation_valuer_id"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_valuation")),
        sa.UniqueConstraint("source_ref", name=op.f("uq_valuation_source_ref")),
    )
    op.create_index(
        op.f("ix_valuation_created_by"), "valuation", ["created_by"], unique=False
    )
    op.create_index(
        op.f("ix_valuation_ingestion_run_id"),
        "valuation",
        ["ingestion_run_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_valuation_property_id"), "valuation", ["property_id"], unique=False
    )
    op.create_index(
        op.f("ix_valuation_updated_by"), "valuation", ["updated_by"], unique=False
    )
    op.create_index(
        op.f("ix_valuation_valuer_firm_id"),
        "valuation",
        ["valuer_firm_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_valuation_valuer_id"), "valuation", ["valuer_id"], unique=False
    )
    op.create_index(
        "uq_valuation_current",
        "valuation",
        ["property_id"],
        unique=True,
        postgresql_where=sa.text("status = 'current'"),
    )
    op.create_table(
        "report",
        sa.Column("ref", sa.Text(), nullable=False),
        sa.Column("valuation_id", sa.Uuid(), nullable=True),
        sa.Column("object_key", sa.Text(), nullable=False),
        sa.Column("sha256", sa.Text(), nullable=False),
        sa.Column("original_filename_sanitised", sa.Text(), nullable=False),
        sa.Column("size_bytes", sa.BigInteger(), nullable=False),
        sa.Column("page_count", sa.Integer(), nullable=True),
        sa.Column("av_status", sa.Text(), nullable=False),
        sa.Column("processing_status", sa.Text(), nullable=False),
        sa.Column("pipeline_version", sa.Text(), nullable=True),
        sa.Column("uploaded_by", sa.Uuid(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.CheckConstraint("size_bytes > 0", name=op.f("ck_report_size_bytes")),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["user.id"],
            name=op.f("fk_report_created_by"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["updated_by"],
            ["user.id"],
            name=op.f("fk_report_updated_by"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["uploaded_by"],
            ["user.id"],
            name=op.f("fk_report_uploaded_by"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["valuation_id"],
            ["valuation.id"],
            name=op.f("fk_report_valuation_id"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_report")),
        sa.UniqueConstraint("object_key", name=op.f("uq_report_object_key")),
        sa.UniqueConstraint("ref", name=op.f("uq_report_ref")),
        sa.UniqueConstraint("valuation_id", name=op.f("uq_report_valuation_id")),
    )
    op.create_index(
        op.f("ix_report_created_by"), "report", ["created_by"], unique=False
    )
    op.create_index(
        op.f("ix_report_updated_by"), "report", ["updated_by"], unique=False
    )
    op.create_index(
        op.f("ix_report_uploaded_by"), "report", ["uploaded_by"], unique=False
    )
    op.create_table(
        "comparable",
        sa.Column("report_id", sa.Uuid(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("page_no", sa.Integer(), nullable=True),
        sa.Column("quote", sa.Text(), nullable=True),
        sa.Column("citation_verified", sa.Boolean(), nullable=False),
        sa.Column("source_reference", sa.Text(), nullable=True),
        sa.Column("district_id", sa.Uuid(), nullable=True),
        sa.Column("property_type", sa.Text(), nullable=True),
        sa.Column("date", sa.Date(), nullable=True),
        sa.Column("area_sqm", sa.Numeric(precision=14, scale=2), nullable=True),
        sa.Column("area_basis", sa.Text(), nullable=True),
        sa.Column("price", sa.Numeric(precision=18, scale=2), nullable=True),
        sa.Column("rate_sqm", sa.Numeric(precision=18, scale=2), nullable=True),
        sa.Column(
            "adjustments",
            postgresql.JSONB(none_as_null=True, astext_type=sa.Text()),
            nullable=True,
        ),
        sa.Column(
            "adjusted_rate_sqm", sa.Numeric(precision=18, scale=2), nullable=True
        ),
        sa.Column("matched_transaction_id", sa.Uuid(), nullable=True),
        sa.Column("match_status", sa.Text(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.CheckConstraint(
            "area_basis IN ('plot', 'bua', 'unit')",
            name=op.f("ck_comparable_area_basis"),
        ),
        sa.CheckConstraint(
            "property_type IN ('vacant_land', 'residence', 'residential_building', "
            "'residential_unit', 'commercial_admin_building', 'commercial_shop', "
            "'service_building')",
            name=op.f("ck_comparable_property_type"),
        ),
        sa.CheckConstraint(
            "NOT citation_verified OR (page_no IS NOT NULL AND quote IS NOT NULL)",
            name=op.f("ck_comparable_citation"),
        ),
        sa.CheckConstraint("position >= 1", name=op.f("ck_comparable_position")),
        sa.CheckConstraint(
            "area_sqm <> 'NaN' AND "
            "price <> 'NaN' AND "
            "rate_sqm <> 'NaN' AND "
            "adjusted_rate_sqm <> 'NaN'",
            name=op.f("ck_comparable_not_nan"),
        ),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["user.id"],
            name=op.f("fk_comparable_created_by"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["district_id"],
            ["district.id"],
            name=op.f("fk_comparable_district_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["matched_transaction_id"],
            ["market_transaction.id"],
            name=op.f("fk_comparable_matched_transaction_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["report_id"],
            ["report.id"],
            name=op.f("fk_comparable_report_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["updated_by"],
            ["user.id"],
            name=op.f("fk_comparable_updated_by"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_comparable")),
        sa.UniqueConstraint(
            "report_id", "position", name=op.f("uq_comparable_report_id_position")
        ),
    )
    op.create_index(
        op.f("ix_comparable_created_by"), "comparable", ["created_by"], unique=False
    )
    op.create_index(
        op.f("ix_comparable_district_id"), "comparable", ["district_id"], unique=False
    )
    op.create_index(
        op.f("ix_comparable_matched_transaction_id"),
        "comparable",
        ["matched_transaction_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_comparable_updated_by"), "comparable", ["updated_by"], unique=False
    )
    op.create_table(
        "extracted_field",
        sa.Column("report_id", sa.Uuid(), nullable=False),
        sa.Column("field_key", sa.Text(), nullable=False),
        sa.Column("value_raw", sa.Text(), nullable=True),
        sa.Column(
            "value_normalised",
            postgresql.JSONB(none_as_null=True, astext_type=sa.Text()),
            nullable=True,
        ),
        sa.Column("page_no", sa.Integer(), nullable=True),
        sa.Column("quote", sa.Text(), nullable=True),
        sa.Column("citation_verified", sa.Boolean(), nullable=False),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.CheckConstraint(
            "status <> 'found' OR (page_no IS NOT NULL AND quote IS NOT NULL)",
            name=op.f("ck_extracted_field_citation"),
        ),
        sa.CheckConstraint(
            "status IN ('found', 'not_found')", name=op.f("ck_extracted_field_status")
        ),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["user.id"],
            name=op.f("fk_extracted_field_created_by"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["report_id"],
            ["report.id"],
            name=op.f("fk_extracted_field_report_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["updated_by"],
            ["user.id"],
            name=op.f("fk_extracted_field_updated_by"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_extracted_field")),
        sa.UniqueConstraint(
            "report_id",
            "field_key",
            name=op.f("uq_extracted_field_report_id_field_key"),
        ),
    )
    op.create_index(
        op.f("ix_extracted_field_created_by"),
        "extracted_field",
        ["created_by"],
        unique=False,
    )
    op.create_index(
        op.f("ix_extracted_field_updated_by"),
        "extracted_field",
        ["updated_by"],
        unique=False,
    )
    op.create_table(
        "finding",
        sa.Column("report_id", sa.Uuid(), nullable=False),
        sa.Column("rule_id", sa.Text(), nullable=False),
        sa.Column("ruleset_version", sa.Text(), nullable=False),
        sa.Column("severity", sa.Text(), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("short_title", sa.Text(), nullable=False),
        sa.Column("explanation", sa.Text(), nullable=False),
        sa.Column("page_no", sa.Integer(), nullable=True),
        sa.Column("quote", sa.Text(), nullable=True),
        sa.Column(
            "evidence",
            postgresql.JSONB(none_as_null=True, astext_type=sa.Text()),
            nullable=True,
        ),
        sa.Column("reviewer_status", sa.Text(), nullable=False),
        sa.Column("reviewer_reason", sa.Text(), nullable=True),
        sa.Column("reviewed_by", sa.Uuid(), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.CheckConstraint(
            "reviewer_status IN ('open')", name=op.f("ck_finding_reviewer_status")
        ),
        sa.CheckConstraint(
            "severity IN ('red', 'amber', 'info')", name=op.f("ck_finding_severity")
        ),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["user.id"],
            name=op.f("fk_finding_created_by"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["report_id"],
            ["report.id"],
            name=op.f("fk_finding_report_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["reviewed_by"],
            ["user.id"],
            name=op.f("fk_finding_reviewed_by"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["updated_by"],
            ["user.id"],
            name=op.f("fk_finding_updated_by"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_finding")),
    )
    op.create_index(
        op.f("ix_finding_created_by"), "finding", ["created_by"], unique=False
    )
    op.create_index(
        op.f("ix_finding_report_id"), "finding", ["report_id"], unique=False
    )
    op.create_index(
        op.f("ix_finding_reviewed_by"), "finding", ["reviewed_by"], unique=False
    )
    op.create_index(
        op.f("ix_finding_updated_by"), "finding", ["updated_by"], unique=False
    )
    op.create_table(
        "report_page",
        sa.Column("report_id", sa.Uuid(), nullable=False),
        sa.Column("page_no", sa.Integer(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("is_ocr", sa.Boolean(), nullable=False),
        sa.Column("image_object_key", sa.Text(), nullable=False),
        sa.Column(
            "words",
            postgresql.JSONB(none_as_null=True, astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.CheckConstraint("page_no >= 1", name=op.f("ck_report_page_page_no")),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["user.id"],
            name=op.f("fk_report_page_created_by"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["report_id"],
            ["report.id"],
            name=op.f("fk_report_page_report_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["updated_by"],
            ["user.id"],
            name=op.f("fk_report_page_updated_by"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_report_page")),
        sa.UniqueConstraint(
            "report_id", "page_no", name=op.f("uq_report_page_report_id_page_no")
        ),
    )
    op.create_index(
        op.f("ix_report_page_created_by"), "report_page", ["created_by"], unique=False
    )
    op.create_index(
        op.f("ix_report_page_updated_by"), "report_page", ["updated_by"], unique=False
    )
    # Only the migration role records which migrations ran (DB-002).
    op.execute("REVOKE INSERT, UPDATE, DELETE ON alembic_version FROM cva_runtime")


def downgrade() -> None:
    op.drop_index(op.f("ix_report_page_updated_by"), table_name="report_page")
    op.drop_index(op.f("ix_report_page_created_by"), table_name="report_page")
    op.drop_table("report_page")
    op.drop_index(op.f("ix_finding_updated_by"), table_name="finding")
    op.drop_index(op.f("ix_finding_reviewed_by"), table_name="finding")
    op.drop_index(op.f("ix_finding_report_id"), table_name="finding")
    op.drop_index(op.f("ix_finding_created_by"), table_name="finding")
    op.drop_table("finding")
    op.drop_index(op.f("ix_extracted_field_updated_by"), table_name="extracted_field")
    op.drop_index(op.f("ix_extracted_field_created_by"), table_name="extracted_field")
    op.drop_table("extracted_field")
    op.drop_index(op.f("ix_comparable_updated_by"), table_name="comparable")
    op.drop_index(op.f("ix_comparable_matched_transaction_id"), table_name="comparable")
    op.drop_index(op.f("ix_comparable_district_id"), table_name="comparable")
    op.drop_index(op.f("ix_comparable_created_by"), table_name="comparable")
    op.drop_table("comparable")
    op.drop_index(op.f("ix_report_uploaded_by"), table_name="report")
    op.drop_index(op.f("ix_report_updated_by"), table_name="report")
    op.drop_index(op.f("ix_report_created_by"), table_name="report")
    op.drop_table("report")
    op.drop_index(
        "uq_valuation_current",
        table_name="valuation",
        postgresql_where=sa.text("status = 'current'"),
    )
    op.drop_index(op.f("ix_valuation_valuer_id"), table_name="valuation")
    op.drop_index(op.f("ix_valuation_valuer_firm_id"), table_name="valuation")
    op.drop_index(op.f("ix_valuation_updated_by"), table_name="valuation")
    op.drop_index(op.f("ix_valuation_property_id"), table_name="valuation")
    op.drop_index(op.f("ix_valuation_ingestion_run_id"), table_name="valuation")
    op.drop_index(op.f("ix_valuation_created_by"), table_name="valuation")
    op.drop_table("valuation")
    op.drop_index(op.f("ix_valuer_scorecard_updated_by"), table_name="valuer_scorecard")
    op.drop_index(op.f("ix_valuer_scorecard_created_by"), table_name="valuer_scorecard")
    op.drop_table("valuer_scorecard")
    op.drop_index(op.f("ix_valuer_updated_by"), table_name="valuer")
    op.drop_index(op.f("ix_valuer_ingestion_run_id"), table_name="valuer")
    op.drop_index(op.f("ix_valuer_firm_id"), table_name="valuer")
    op.drop_index(op.f("ix_valuer_created_by"), table_name="valuer")
    op.drop_table("valuer")
    op.drop_index(op.f("ix_loan_updated_by"), table_name="loan")
    op.drop_index(op.f("ix_loan_property_id"), table_name="loan")
    op.drop_index(op.f("ix_loan_ingestion_run_id"), table_name="loan")
    op.drop_index(op.f("ix_loan_created_by"), table_name="loan")
    op.drop_index(op.f("ix_loan_borrower_group_id"), table_name="loan")
    op.drop_table("loan")
    op.drop_index(op.f("ix_valuer_firm_updated_by"), table_name="valuer_firm")
    op.drop_index(op.f("ix_valuer_firm_ingestion_run_id"), table_name="valuer_firm")
    op.drop_index(op.f("ix_valuer_firm_created_by"), table_name="valuer_firm")
    op.drop_table("valuer_firm")
    op.drop_index(op.f("ix_property_updated_by"), table_name="property")
    op.drop_index(op.f("ix_property_plot_no"), table_name="property")
    op.drop_index(op.f("ix_property_pin"), table_name="property")
    op.drop_index(op.f("ix_property_ingestion_run_id"), table_name="property")
    op.drop_index(op.f("ix_property_district_id"), table_name="property")
    op.drop_index(op.f("ix_property_created_by"), table_name="property")
    op.drop_table("property")
    op.drop_index(
        op.f("ix_market_transaction_updated_by"), table_name="market_transaction"
    )
    op.drop_index(
        op.f("ix_market_transaction_transaction_ref"), table_name="market_transaction"
    )
    op.drop_index(
        op.f("ix_market_transaction_municipality_id"), table_name="market_transaction"
    )
    op.drop_index(
        op.f("ix_market_transaction_ingestion_run_id"), table_name="market_transaction"
    )
    op.drop_index(
        "ix_market_transaction_peers",
        table_name="market_transaction",
    )
    op.drop_index(
        op.f("ix_market_transaction_created_by"), table_name="market_transaction"
    )
    op.drop_table("market_transaction")
    op.drop_index(
        op.f("ix_market_rejected_row_updated_by"), table_name="market_rejected_row"
    )
    op.drop_index(
        op.f("ix_market_rejected_row_ingestion_run_id"),
        table_name="market_rejected_row",
    )
    op.drop_index(
        op.f("ix_market_rejected_row_created_by"), table_name="market_rejected_row"
    )
    op.drop_table("market_rejected_row")
    op.drop_index(op.f("ix_district_index_updated_by"), table_name="district_index")
    op.drop_index(op.f("ix_district_index_created_by"), table_name="district_index")
    op.drop_table("district_index")
    op.drop_index(op.f("ix_borrower_group_updated_by"), table_name="borrower_group")
    op.drop_index(
        op.f("ix_borrower_group_ingestion_run_id"), table_name="borrower_group"
    )
    op.drop_index(op.f("ix_borrower_group_created_by"), table_name="borrower_group")
    op.drop_table("borrower_group")
    op.drop_index(op.f("ix_ingestion_run_updated_by"), table_name="ingestion_run")
    op.drop_index(op.f("ix_ingestion_run_data_source_id"), table_name="ingestion_run")
    op.drop_index(op.f("ix_ingestion_run_created_by"), table_name="ingestion_run")
    op.drop_table("ingestion_run")
    op.drop_index(op.f("ix_district_updated_by"), table_name="district")
    op.drop_index(op.f("ix_district_created_by"), table_name="district")
    op.drop_table("district")
    op.drop_index(op.f("ix_session_user_id"), table_name="session")
    op.drop_index(op.f("ix_session_updated_by"), table_name="session")
    op.drop_index(op.f("ix_session_created_by"), table_name="session")
    op.drop_table("session")
    op.drop_index(op.f("ix_municipality_updated_by"), table_name="municipality")
    op.drop_index(op.f("ix_municipality_created_by"), table_name="municipality")
    op.drop_table("municipality")
    op.drop_index(op.f("ix_llm_call_updated_by"), table_name="llm_call")
    op.drop_index(op.f("ix_llm_call_created_by"), table_name="llm_call")
    op.drop_table("llm_call")
    op.drop_index(op.f("ix_job_updated_by"), table_name="job")
    op.drop_index(op.f("ix_job_created_by"), table_name="job")
    op.drop_table("job")
    op.drop_index(op.f("ix_data_source_updated_by"), table_name="data_source")
    op.drop_index(op.f("ix_data_source_created_by"), table_name="data_source")
    op.drop_table("data_source")
    op.drop_index(
        "uq_config_version_active",
        table_name="config_version",
        postgresql_where=sa.text("active"),
    )
    op.drop_index(op.f("ix_config_version_updated_by"), table_name="config_version")
    op.drop_index(op.f("ix_config_version_created_by"), table_name="config_version")
    op.drop_index(op.f("ix_config_version_changed_by"), table_name="config_version")
    op.drop_table("config_version")
    op.drop_index(op.f("ix_audit_log_updated_by"), table_name="audit_log")
    op.drop_index(op.f("ix_audit_log_created_by"), table_name="audit_log")
    op.drop_index(op.f("ix_audit_log_actor_id"), table_name="audit_log")
    op.drop_table("audit_log")
    op.drop_index("uq_audit_chain_head_one_row", table_name="audit_chain_head")
    op.drop_index(op.f("ix_audit_chain_head_updated_by"), table_name="audit_chain_head")
    op.drop_index(op.f("ix_audit_chain_head_created_by"), table_name="audit_chain_head")
    op.drop_table("audit_chain_head")
    op.drop_index(op.f("ix_audit_anchor_updated_by"), table_name="audit_anchor")
    op.drop_index(op.f("ix_audit_anchor_created_by"), table_name="audit_anchor")
    op.drop_table("audit_anchor")
    op.drop_index("uq_user_username", table_name="user")
    op.drop_index("uq_user_email", table_name="user")
    op.drop_index(op.f("ix_user_updated_by"), table_name="user")
    op.drop_index(op.f("ix_user_created_by"), table_name="user")
    op.drop_table("user")
