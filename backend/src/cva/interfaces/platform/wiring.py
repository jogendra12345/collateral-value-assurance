"""Composition root: the only module that may import `cva.adapters` (D-21, PLT-004).

It builds the adapters from configuration at startup and passes them on (DP6).
"""

from collections.abc import Callable, Mapping
from functools import partial

from cva.adapters.audit import LogAuditSink
from cva.adapters.clock import SystemClock
from cva.adapters.database import engine


def database_probe(settings: Mapping[str, str]) -> Callable[[], bool]:
    """Whether the database answers as `cva_runtime`, for `/readyz` (PLT-017)."""
    return partial(engine.answers, engine.from_environment(settings))


def system_clock() -> SystemClock:
    """The app's `Clock`, in UTC (PLT-024)."""
    return SystemClock()


def audit_sink() -> LogAuditSink:
    """The app's `AuditSink`: the JSON logs until F4 (PLT-026)."""
    return LogAuditSink()
