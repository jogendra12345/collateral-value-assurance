"""Append-only audit tables and the first chain head (DB-010, ADR-0014).

Revision ID: 0002
Revises: 0001
"""

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

APPEND_ONLY = ("audit_log", "audit_anchor")


def upgrade() -> None:
    op.execute(
        """
        CREATE FUNCTION audit_refuse_change() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION '% is append-only', TG_TABLE_NAME;
        END
        $$
        """
    )
    for table in APPEND_ONLY:
        op.execute(f"REVOKE UPDATE, DELETE ON {table} FROM cva_runtime")
        # For each statement: it also stops TRUNCATE, and a change of no rows.
        op.execute(
            f"CREATE TRIGGER {table}_append_only "
            f"BEFORE UPDATE OR DELETE OR TRUNCATE ON {table} "
            "FOR EACH STATEMENT EXECUTE FUNCTION audit_refuse_change()"
        )
    op.execute("REVOKE INSERT, DELETE ON audit_chain_head FROM cva_runtime")
    op.execute(
        "INSERT INTO audit_chain_head "
        "(id, created_at, updated_at, head_seq, head_hash) "
        "VALUES (gen_random_uuid(), now(), now(), 0, repeat('0', 64))"
    )


def downgrade() -> None:
    op.execute("DELETE FROM audit_chain_head")
    op.execute("GRANT INSERT, DELETE ON audit_chain_head TO cva_runtime")
    for table in APPEND_ONLY:
        op.execute(f"DROP TRIGGER {table}_append_only ON {table}")
        op.execute(f"GRANT UPDATE, DELETE ON {table} TO cva_runtime")
    op.execute("DROP FUNCTION audit_refuse_change()")
