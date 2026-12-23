"""Alembic's entry point: runs the migrations as `cva_migration` (DB-003)."""

import os

from alembic import context

from cva.adapters.database import Base
from cva.adapters.database import engine as engines

engine = engines.from_environment(os.environ)
with engine.connect() as connection:
    context.configure(
        connection=connection, target_metadata=Base.metadata, compare_type=True
    )
    with context.begin_transaction():
        context.run_migrations()
engine.dispose()
