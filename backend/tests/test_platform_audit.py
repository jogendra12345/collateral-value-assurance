"""Tests for specs/platform/spec.md: PLT-026 audit events to the JSON logs."""

import dataclasses
import io
import json
import uuid
from datetime import UTC, datetime

import pytest

from cva.adapters.audit import LogAuditSink
from cva.domain.audit import AuditCategory, AuditEvent
from cva.domain.time import NaiveTime
from cva.interfaces.platform.wiring import audit_sink

AT = datetime(2026, 12, 23, 9, 30, tzinfo=UTC)  # the log_lines fixture's time too
FIELDS = (
    "category",
    "action",
    "occurred_at",
    "request_id",
    "actor_id",
    "entity",
    "entity_id",
    "ip",
)


def _event(**overrides: object) -> AuditEvent:
    fields: dict[str, object] = {
        "category": AuditCategory.SECURITY,
        "action": "login_failed",
        "occurred_at": AT,
        "request_id": "a1b2",
        "actor_id": uuid.UUID(int=7),
        "entity": "user",
        "entity_id": str(uuid.UUID(int=7)),
        "ip": "192.0.2.10",
    }
    return AuditEvent(**(fields | overrides))


def test_plt_026_event_has_exactly_the_audit_log_fields() -> None:
    assert tuple(f.name for f in dataclasses.fields(AuditEvent)) == FIELDS
    assert [c.value for c in AuditCategory] == ["change", "security", "access"]


def test_plt_026_event_refuses_an_unknown_field() -> None:
    with pytest.raises(TypeError):
        _event(username="someone")


def test_plt_026_event_refuses_a_naive_time() -> None:
    with pytest.raises(NaiveTime):
        _event(occurred_at=datetime(2026, 12, 23, 9, 30))


def test_plt_026_event_is_frozen() -> None:
    with pytest.raises(dataclasses.FrozenInstanceError):
        _event().action = "changed"


def test_plt_026_security_event_is_one_json_line_without_the_ip(
    log_lines: io.StringIO,
) -> None:
    LogAuditSink().record(_event())
    lines = log_lines.getvalue().splitlines()
    assert len(lines) == 1
    line = json.loads(lines[0])
    assert line == {
        "time": "2026-12-23T09:30:00+00:00",
        "level": "INFO",
        "logger": "cva.audit",
        "event": "audit",
        "request_id": "a1b2",
        "category": "security",
        "action": "login_failed",
        "occurred_at": "2026-12-23T09:30:00+00:00",
        "actor_id": str(uuid.UUID(int=7)),
        "entity": "user",
        "entity_id": str(uuid.UUID(int=7)),
    }
    assert "192.0.2.10" not in log_lines.getvalue()


def test_plt_026_wiring_gives_the_log_audit_sink() -> None:
    assert isinstance(audit_sink(), LogAuditSink)
