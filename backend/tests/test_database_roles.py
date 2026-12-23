"""Tests for specs/database/spec.md: DB-002 roles, DB-003 migrations, DB-010 grants."""

import re
import uuid
from pathlib import Path

import database_rows as rows
import database_tables as spec
import pytest
import sqlalchemy as sa
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory
from database_server import ADMIN, RUNTIME, Server, config
from hooked_repo import REPO_DIR

from cva.adapters.database import Base
from cva.adapters.database import engine as engines

DENIED = "InsufficientPrivilege"


def _error(engine: sa.Engine, statement: str) -> str:
    """The PostgreSQL error name of a refused statement ("" when it is accepted)."""
    with engine.connect() as connection:
        try:
            connection.execute(sa.text(statement))
        except sa.exc.DBAPIError as error:
            return type(error.orig).__name__
        finally:
            connection.rollback()
    return ""


def test_db_003_there_is_exactly_one_alembic_head() -> None:
    assert len(ScriptDirectory.from_config(config()).get_heads()) == 1


def test_db_001_image_is_pinned_and_starts_without_gosu() -> None:
    text = (REPO_DIR / "deploy" / "db" / "Dockerfile").read_text("utf-8")
    assert re.search(r"^FROM postgres:16\.16-trixie@sha256:[0-9a-f]{64}$", text, re.M)
    assert "RUN rm /usr/local/bin/gosu" in text
    assert re.findall(r"^USER (.+)$", text, re.M) == ["999"]
    assert "ENV POSTGRES_INITDB_ARGS=--auth=scram-sha-256" in text


@pytest.mark.container
def test_db_001_every_connection_needs_a_password(db_server: Server) -> None:
    engine = db_server.engine(ADMIN)
    with engine.connect() as connection:
        methods = connection.scalars(
            sa.text("SELECT DISTINCT auth_method FROM pg_hba_file_rules")
        ).all()
    engine.dispose()
    assert methods == ["scram-sha-256"]


@pytest.mark.container
def test_db_002_no_role_of_ours_is_a_superuser(migrated: Server) -> None:
    with migrated.migration.connect() as connection:
        found = connection.execute(
            sa.text(
                "SELECT rolname, rolsuper, rolcreatedb, rolcreaterole, rolreplication, "
                "rolbypassrls FROM pg_roles WHERE rolname LIKE 'cva%' ORDER BY rolname"
            )
        ).all()
    assert [tuple(row) for row in found] == [
        ("cva_migration", False, False, False, False, False),
        ("cva_runtime", False, False, False, False, False),
    ]


@pytest.mark.container
def test_db_002_public_has_no_rights(migrated: Server) -> None:
    """Grantee 0 is PUBLIC; a null list would mean PostgreSQL's own defaults."""
    query = sa.text(
        "SELECT (SELECT count(*) FROM aclexplode(d.datacl) WHERE grantee = 0), "
        "(SELECT count(*) FROM aclexplode(n.nspacl) WHERE grantee = 0), "
        "d.datacl IS NULL OR n.nspacl IS NULL "
        "FROM pg_database d, pg_namespace n "
        "WHERE d.datname = current_database() AND n.nspname = 'public'"
    )
    with migrated.migration.connect() as connection:
        assert tuple(connection.execute(query).one()) == (0, 0, False)


@pytest.mark.container
@pytest.mark.parametrize(
    "statement",
    [
        "CREATE TABLE probe (id integer)",
        "CREATE SCHEMA probe",
        "CREATE TEMPORARY TABLE probe (id integer)",
        "ALTER TABLE municipality ADD COLUMN probe integer",
        "DROP TABLE market_rejected_row",
        "TRUNCATE market_rejected_row",
        "DELETE FROM alembic_version",
        "UPDATE alembic_version SET version_num = 'x'",
        "INSERT INTO alembic_version VALUES ('x')",
    ],
)
def test_db_002_runtime_role_is_refused_ddl(migrated: Server, statement: str) -> None:
    assert _error(migrated.runtime, statement) == DENIED


@pytest.mark.container
def test_db_002_runtime_role_reads_and_writes_ordinary_tables(
    migrated: Server,
) -> None:
    tables = sa.MetaData()
    tables.reflect(migrated.migration)
    table = tables.tables["municipality"]
    with migrated.runtime.connect() as connection:
        row = rows.insert(connection, tables, "municipality")
        mine = table.c.id == row["id"]
        connection.execute(sa.update(table).where(mine).values(name="Renamed"))
        assert connection.scalar(sa.select(table.c.name).where(mine)) == "Renamed"
        assert connection.execute(sa.delete(table).where(mine)).rowcount == 1
        connection.rollback()


@pytest.mark.container
def test_db_002_runtime_grants_are_exactly_the_spec(migrated: Server) -> None:
    ordinary = {"SELECT", "INSERT", "UPDATE", "DELETE"}
    narrow = {
        "audit_log": {"SELECT", "INSERT"},
        "audit_anchor": {"SELECT", "INSERT"},
        "audit_chain_head": {"SELECT", "UPDATE"},
        "alembic_version": {"SELECT"},
    }
    with migrated.migration.connect() as connection:
        found = connection.execute(
            sa.text(
                "SELECT table_name, privilege_type FROM "
                "information_schema.role_table_grants WHERE grantee = 'cva_runtime'"
            )
        ).all()
    granted: dict[str, set[str]] = {}
    for table, privilege in found:
        granted.setdefault(table, set()).add(privilege)
    expected = {table: narrow.get(table, ordinary) for table in spec.OWN_COLUMNS}
    assert granted == expected | {"alembic_version": narrow["alembic_version"]}


@pytest.mark.container
@pytest.mark.parametrize("table", ["audit_log", "audit_anchor"])
def test_db_010_audit_rows_cannot_change(migrated: Server, table: str) -> None:
    """The runtime role has no right to; triggers stop the table's owner too."""
    statements = [
        f"UPDATE {table} SET updated_at = now()",
        f"DELETE FROM {table}",
        f"TRUNCATE {table}",
    ]
    assert [_error(migrated.runtime, s) for s in statements] == [DENIED] * 3
    assert [_error(migrated.migration, s) for s in statements] == ["RaiseException"] * 3


@pytest.mark.container
@pytest.mark.parametrize("table", ["audit_log", "audit_anchor"])
def test_db_010_superuser_cannot_change_audit_rows(
    migrated: Server, table: str
) -> None:
    """DB-010 scenario: "any role" includes the image's own superuser."""
    admin = migrated.engine(ADMIN)
    statements = [
        f"UPDATE {table} SET updated_at = now()",
        f"DELETE FROM {table}",
        f"TRUNCATE {table}",
    ]
    refused = [_error(admin, s) for s in statements]
    admin.dispose()
    assert refused == ["RaiseException"] * 3


@pytest.mark.container
@pytest.mark.parametrize(
    "statement", ["DELETE FROM audit_chain_head", "TRUNCATE audit_chain_head"]
)
def test_db_010_runtime_cannot_remove_the_chain_head(
    migrated: Server, statement: str
) -> None:
    assert _error(migrated.runtime, statement) == DENIED


@pytest.mark.container
def test_db_003_models_and_database_do_not_differ(migrated: Server) -> None:
    with migrated.migration.connect() as connection:
        context = MigrationContext.configure(connection, opts={"compare_type": True})
        assert compare_metadata(context, Base.metadata) == []


@pytest.mark.container
def test_db_003_downgrade_and_upgrade_again(migrated: Server) -> None:
    query = sa.text(
        "SELECT (SELECT count(*) FROM pg_tables WHERE schemaname = 'public'), "
        "(SELECT count(*) FROM pg_proc WHERE pronamespace = 'public'::regnamespace)"
    )
    migrated.alembic("downgrade", "base")
    with migrated.migration.connect() as connection:
        assert tuple(connection.execute(query).one()) == (1, 0)  # alembic_version
    migrated.alembic("upgrade", "head")
    with migrated.migration.connect() as connection:
        assert tuple(connection.execute(query).one()) == (28, 1)


@pytest.mark.container
def test_db_003_migrations_insert_only_the_chain_head(migrated: Server) -> None:
    with migrated.migration.connect() as connection:
        filled = [
            table
            for table in spec.OWN_COLUMNS
            if connection.scalar(
                sa.select(sa.func.count()).select_from(sa.table(table))
            )
        ]
    assert filled == ["audit_chain_head"]


@pytest.mark.container
def test_plt_017_database_answers_as_the_runtime_role(migrated: Server) -> None:
    engine = migrated.engine(RUNTIME)
    assert engines.answers(engine) is True
    with engine.connect() as connection:
        assert connection.scalar(sa.text("SELECT current_user")) == RUNTIME


@pytest.mark.container
def test_plt_017_wrong_password_is_not_ready(
    migrated: Server, tmp_path_factory: pytest.TempPathFactory
) -> None:
    folder = tmp_path_factory.mktemp("wrong")
    (folder / "db_runtime_password").write_text(uuid.uuid4().hex, encoding="utf-8")
    settings = migrated.environment(RUNTIME) | {"CVA_SECRETS_DIR": str(folder)}
    assert engines.answers(engines.from_environment(settings)) is False


def test_sec_27_database_errors_hide_the_row_values(tmp_path: Path) -> None:
    engine = engines.create("postgresql+psycopg://x@127.0.0.1:1/x", tmp_path / "x")
    assert engine.hide_parameters is True


def test_plt_017_missing_password_file_is_not_ready(
    tmp_path_factory: pytest.TempPathFactory, caplog: pytest.LogCaptureFixture
) -> None:
    settings = {
        "CVA_DATABASE_URL": "postgresql+psycopg://cva_runtime@127.0.0.1:1/cva",
        "CVA_DATABASE_PASSWORD_SECRET": "db_runtime_password",
        "CVA_SECRETS_DIR": str(tmp_path_factory.mktemp("empty")),
    }
    assert engines.answers(engines.from_environment(settings)) is False
    # The error's type only: no address, path or secret name (NFR-9).
    assert caplog.messages == ["database_not_ready"]
    assert [r.error_type for r in caplog.records] == ["FileNotFoundError"]
