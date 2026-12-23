"""Tests for specs/platform/spec.md: PLT-024 Clock in UTC (SEC-46)."""

from datetime import UTC, datetime, timedelta, timezone

import pytest

from cva.adapters.clock import FixedClock, SystemClock
from cva.domain.time import NaiveTime, as_utc
from cva.interfaces.platform.wiring import system_clock

INSTANT = datetime(2026, 12, 23, 9, 30, tzinfo=UTC)
OFFSETS = [timedelta(0), timedelta(hours=3), timedelta(hours=-5)]


def test_plt_024_system_clock_is_utc() -> None:
    now = SystemClock().now()
    assert now.tzinfo is UTC
    assert now.utcoffset() == timedelta(0)


def test_plt_024_wiring_gives_the_system_clock() -> None:
    assert isinstance(system_clock(), SystemClock)


@pytest.mark.parametrize("offset", OFFSETS, ids=["+00:00", "+03:00", "-05:00"])
def test_plt_024_fixed_clock_returns_its_time_in_utc(offset: timedelta) -> None:
    local = INSTANT.astimezone(timezone(offset))
    now = FixedClock(local).now()
    assert now == INSTANT
    assert now.tzinfo is UTC


@pytest.mark.parametrize("offset", OFFSETS, ids=["+00:00", "+03:00", "-05:00"])
def test_plt_024_as_utc_keeps_the_instant(offset: timedelta) -> None:
    converted = as_utc(INSTANT.astimezone(timezone(offset)))
    assert converted == INSTANT
    assert converted.tzinfo is UTC


def test_plt_024_naive_time_is_refused_by_as_utc() -> None:
    with pytest.raises(NaiveTime):
        as_utc(datetime(2026, 12, 23, 9, 30))


def test_plt_024_naive_time_is_refused_by_the_fixed_clock() -> None:
    with pytest.raises(NaiveTime):
        FixedClock(datetime(2026, 12, 23, 9, 30))


def test_plt_024_naive_time_is_a_value_error() -> None:
    assert issubclass(NaiveTime, ValueError)
