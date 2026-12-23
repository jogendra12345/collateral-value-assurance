"""Structured JSON logs (NFR-9, SEC-27, ADR-0019; PLT-025).

One JSON object per line. Only the fields below are written: anything else given
to a log call is dropped, and an exception gives only its type and the place it
was raised, never its message, traceback, source text or variable values.
"""

import json
import logging
import sys
from contextvars import ContextVar
from typing import Any, TextIO

from cva.ports.clock import Clock

# Written when the code gives them (PLT-025, PLT-026).
EXTRA_FIELDS = (
    "method",
    "route",
    "status",
    "duration_ms",
    "error_type",
    "error_at",
    "reason",
    "category",
    "action",
    "occurred_at",
    "actor_id",
    "entity",
    "entity_id",
)
METHODS = frozenset({"GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"})
# Loggers that write from INFO; every other logger from WARNING.
INFO_LOGGERS = ("cva", "uvicorn")

request_id: ContextVar[str | None] = ContextVar("request_id", default=None)


def method_label(method: str) -> str:
    """The HTTP method as logged and counted: one of `METHODS`, otherwise OTHER."""
    return method if method in METHODS else "OTHER"


def error_place(error: BaseException) -> str:
    """`module:line` where `error` was raised; no source text, no values."""
    trace = error.__traceback__
    if trace is None:
        return "unknown"
    while trace.tb_next is not None:
        trace = trace.tb_next
    module = trace.tb_frame.f_globals.get("__name__", "unknown")
    return f"{module}:{trace.tb_lineno}"


class JsonFormatter(logging.Formatter):
    def __init__(self, clock: Clock) -> None:
        super().__init__()
        self._clock = clock

    def format(self, record: logging.LogRecord) -> str:
        line: dict[str, Any] = {
            "time": self._clock.now().isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "event": record.getMessage(),
            # The request's own id; outside a request, an audit event's (PLT-026).
            "request_id": request_id.get() or getattr(record, "request_id", None),
        }
        for field in EXTRA_FIELDS:
            if hasattr(record, field):
                line[field] = getattr(record, field)
        if record.exc_info is not None and record.exc_info[1] is not None:
            error = record.exc_info[1]
            line["error_type"] = type(error).__name__
            line["error_at"] = error_place(error)
        return json.dumps(line, default=str)


def _from_info_logger(name: str) -> bool:
    return any(name == top or name.startswith(f"{top}.") for top in INFO_LOGGERS)


class LevelFloor(logging.Filter):
    """INFO and above from `cva` and `uvicorn`; WARNING and above from any other
    logger, even one that sets a lower level of its own."""

    def filter(self, record: logging.LogRecord) -> bool:
        return record.levelno >= logging.WARNING or (
            record.levelno >= logging.INFO and _from_info_logger(record.name)
        )


def configure(clock: Clock, stream: TextIO | None = None) -> None:
    """Send every log record to `stream` (standard output) as JSON lines."""
    handler = logging.StreamHandler(sys.stdout if stream is None else stream)
    handler.setFormatter(JsonFormatter(clock))
    handler.addFilter(LevelFloor())
    root = logging.getLogger()
    root.handlers[:] = [handler]
    root.setLevel(logging.WARNING)
    for name in INFO_LOGGERS:
        logging.getLogger(name).setLevel(logging.INFO)
