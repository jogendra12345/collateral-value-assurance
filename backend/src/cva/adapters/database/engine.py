"""The database connection (DB-002, PLT-016).

The settings hold no password: it is read from its secret file at each connection.
"""

import logging
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import sqlalchemy as sa

logger = logging.getLogger(__name__)


def create(url: str, password_file: Path) -> sa.Engine:
    # Error texts never hold row values, such as quotes or borrower refs (SEC-27).
    engine = sa.create_engine(url, pool_pre_ping=True, hide_parameters=True)

    def _add_password(
        _dialect: Any, _record: Any, _arguments: Any, parameters: dict[str, Any]
    ) -> None:
        parameters["password"] = password_file.read_text(encoding="utf-8").strip()

    sa.event.listen(engine, "do_connect", _add_password)
    return engine


def from_environment(settings: Mapping[str, str]) -> sa.Engine:
    secrets = Path(settings["CVA_SECRETS_DIR"])
    return create(
        settings["CVA_DATABASE_URL"],
        secrets / settings["CVA_DATABASE_PASSWORD_SECRET"],
    )


def answers(engine: sa.Engine) -> bool:
    """Whether the database answers a query (PLT-017); logs only the error's type."""
    try:
        with engine.connect() as connection:
            connection.execute(sa.text("SELECT 1"))
    except (sa.exc.SQLAlchemyError, OSError) as error:
        # A fixed event; the error's type only (PLT-025).
        logger.warning("database_not_ready", extra={"error_type": type(error).__name__})
        return False
    return True
