"""What every table shares (DB-004): common columns, types, names and links."""

import datetime as dt
import uuid
from collections.abc import Sequence
from decimal import Decimal
from typing import Annotated, Any

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, declared_attr, mapped_column

Money = Annotated[Decimal, mapped_column(sa.Numeric(18, 2))]
Area = Annotated[Decimal, mapped_column(sa.Numeric(14, 2))]
Exact = Annotated[Decimal, mapped_column(sa.Numeric())]
JSON = JSONB(none_as_null=True)

PROPERTY_TYPES = (
    "vacant_land",
    "residence",
    "residential_building",
    "residential_unit",
    "commercial_admin_building",
    "commercial_shop",
    "service_building",
)
AREA_BASES = ("plot", "bua", "unit")


class Base(DeclarativeBase):
    """No column has a database default: times come from the Clock port (SEC-46)."""

    metadata = sa.MetaData(
        naming_convention={
            "pk": "pk_%(table_name)s",
            "fk": "fk_%(table_name)s_%(column_0_name)s",
            "uq": "uq_%(table_name)s_%(column_0_N_name)s",
            "ix": "ix_%(table_name)s_%(column_0_N_name)s",
            "ck": "ck_%(table_name)s_%(constraint_name)s",
        }
    )
    type_annotation_map = {
        str: sa.Text(),
        dt.datetime: sa.DateTime(timezone=True),
    }

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    created_at: Mapped[dt.datetime]
    updated_at: Mapped[dt.datetime]
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        sa.ForeignKey("user.id", ondelete="RESTRICT"), index=True
    )
    updated_by: Mapped[uuid.UUID | None] = mapped_column(
        sa.ForeignKey("user.id", ondelete="RESTRICT"), index=True
    )


class Versioned:
    """Optimistic locking: a stale update changes no row and fails (FR-9-9)."""

    version: Mapped[int]

    @declared_attr.directive
    def __mapper_args__(cls) -> dict[str, Any]:
        return {"version_id_col": cls.version}


def link(table: str, *, index: bool = True) -> Any:
    """A foreign key; `index=False` when another index already starts with it."""
    return mapped_column(sa.ForeignKey(f"{table}.id", ondelete="RESTRICT"), index=index)


def check(name: str, rule: str) -> sa.CheckConstraint:
    return sa.CheckConstraint(rule, name=name)


def one_of(column: str, values: Sequence[str]) -> sa.CheckConstraint:
    """The column holds one of a fixed list (or null, where null is allowed)."""
    listed = ", ".join(f"'{value}'" for value in values)
    return check(column, f"{column} IN ({listed})")


def not_nan(*columns: str) -> sa.CheckConstraint:
    """PostgreSQL counts NaN as larger than every number, so "> 0" accepts it (D-27)."""
    return check("not_nan", " AND ".join(f"{column} <> 'NaN'" for column in columns))


def is_hash(*columns: str) -> str:
    return " AND ".join(f"{column} ~ '^[0-9a-f]{{64}}$'" for column in columns)
