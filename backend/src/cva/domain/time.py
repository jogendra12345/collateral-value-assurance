"""Times in UTC (SEC-46, PLT-024)."""

from datetime import UTC, datetime


class NaiveTime(ValueError):
    """A time without a time zone, which CVA never accepts."""


def as_utc(value: datetime) -> datetime:
    """`value` as the same instant in UTC; a naive time raises `NaiveTime`."""
    if value.tzinfo is None or value.utcoffset() is None:
        raise NaiveTime("a time without a time zone is not accepted")
    return value.astimezone(UTC)
