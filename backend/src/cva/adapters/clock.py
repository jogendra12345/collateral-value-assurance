"""`Clock` adapters (SEC-46, PLT-024)."""

from datetime import UTC, datetime

from cva.domain.time import as_utc


class SystemClock:
    """The system's time, in UTC."""

    def now(self) -> datetime:
        return datetime.now(UTC)


class FixedClock:
    """Always the same time, for tests; a naive time is refused."""

    def __init__(self, at: datetime) -> None:
        self._at = as_utc(at)

    def now(self) -> datetime:
        return self._at
