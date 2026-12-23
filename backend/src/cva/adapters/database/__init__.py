"""PostgreSQL through SQLAlchemy (specs/database/spec.md).

Importing this package registers every table on `Base.metadata`.
"""

from cva.adapters.database import (
    audit,
    login,
    market,
    portfolio,
    reference,
    reports,
    system,
)
from cva.adapters.database.base import Base

__all__ = [
    "Base",
    "audit",
    "login",
    "market",
    "portfolio",
    "reference",
    "reports",
    "system",
]
