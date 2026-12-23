"""Edge cases for specs/platform/spec.md PLT-025, PLT-027 and PLT-028 (CHG-JG-024)."""

import datetime
import decimal
import enum
import io
import logging
import uuid
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from api_app import app, client_of, lines, planted

from cva.interfaces.http.schemas import StrictModel


class Colour(enum.Enum):
    RED = "red"


class Typed(StrictModel):
    """One field of each type PLT-028 names; each test sends one of them."""

    some_uuid: uuid.UUID | None = None
    some_date: datetime.date | None = None
    some_datetime: datetime.datetime | None = None
    some_decimal: decimal.Decimal | None = None
    some_enum: Colour | None = None


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("some_uuid", "12345678-1234-4234-8234-123456789abc"),
        ("some_date", "2026-12-23"),
        ("some_datetime", "2026-12-23T09:30:00+00:00"),
        ("some_decimal", "1.25"),
        ("some_enum", "red"),
    ],
    ids=["uuid", "date", "datetime", "decimal", "enum"],
)
def test_plt_028_strict_types_sent_as_json_strings_are_refused(
    tmp_path: Path, field: str, value: str
) -> None:
    """PLT-028: in strict mode these types are refused when sent as a JSON string."""
    application = app(tmp_path)
    calls: list[str] = []

    def probe_typed(body: Typed) -> dict[str, str]:
        calls.append(field)
        return {}

    application.add_api_route("/probe/typed", probe_typed, methods=["POST"])
    response = client_of(application).post("/probe/typed", json={field: value})
    assert response.status_code == 422
    assert response.headers["content-type"] == "application/problem+json"
    assert calls == []


def test_plt_027_malformed_json_body_is_a_problem_without_its_text(
    tmp_path: Path, log_lines: io.StringIO
) -> None:
    """Hostile input: a broken JSON body; its text is in neither response nor logs."""
    token = planted()
    application = app(tmp_path)
    response = client_of(application).post(
        "/probe/body",
        content='{"n": "' + token,
        headers={"content-type": "application/json"},
    )
    assert response.status_code == 422
    assert response.headers["content-type"] == "application/problem+json"
    body = response.json()
    assert set(body) == {"type", "title", "status", "request_id", "errors"}
    assert (body["type"], body["title"], body["status"]) == (
        "about:blank",
        "Unprocessable Entity",
        422,
    )
    for error in body["errors"]:
        assert set(error) == {"location", "type"}
    assert token not in response.text
    assert token not in log_lines.getvalue()
    assert application.state.probe_calls == []


@pytest.fixture
def library_logger() -> Iterator[logging.Logger]:
    """A library logger (outside `cva` and `uvicorn`) that sets its own level."""
    logger = logging.getLogger("probe_library.engine")
    saved = logger.level
    logger.setLevel(logging.DEBUG)
    try:
        yield logger
    finally:
        logger.setLevel(saved)


def test_plt_025_library_logger_with_its_own_level_is_held_at_warning(
    log_lines: io.StringIO, library_logger: logging.Logger
) -> None:
    """PLT-025: loggers outside `cva` and `uvicorn` log at WARNING and above."""
    library_logger.debug("library_debug")
    library_logger.info("library_info")
    library_logger.warning("library_warning")
    events = [line["event"] for line in lines(log_lines.getvalue())]
    assert events == ["library_warning"]


def test_plt_025_request_id_is_null_outside_a_request(
    log_lines: io.StringIO,
) -> None:
    logging.getLogger("cva.probe").info("probe")
    [line] = lines(log_lines.getvalue())
    assert line["request_id"] is None


@pytest.fixture
def own_level_logger() -> Iterator[Callable[[str], logging.Logger]]:
    """Gives a logger by name with its own DEBUG level; its level is restored."""
    touched: list[tuple[logging.Logger, int]] = []

    def make(name: str) -> logging.Logger:
        logger = logging.getLogger(name)
        touched.append((logger, logger.level))
        logger.setLevel(logging.DEBUG)
        return logger

    try:
        yield make
    finally:
        for logger, level in touched:
            logger.setLevel(level)


@pytest.mark.parametrize(
    "name", ["cva", "cva.probe.child", "uvicorn", "uvicorn.error", "uvicorn.access"]
)
def test_plt_025_cva_and_uvicorn_loggers_and_children_write_from_info(
    log_lines: io.StringIO,
    own_level_logger: Callable[[str], logging.Logger],
    name: str,
) -> None:
    """PLT-025: `cva` and `uvicorn` (and their child loggers) log at INFO and
    above; DEBUG is not written even when the logger sets DEBUG itself."""
    logger = own_level_logger(name)
    logger.debug("probe_debug")
    logger.info("probe_info")
    written = lines(log_lines.getvalue())
    assert [line["event"] for line in written] == ["probe_info"]
    assert [line["logger"] for line in written] == [name]


@pytest.mark.parametrize("name", ["uvicornx", "uvicornx.error", "cvax", "cva_lib"])
def test_plt_025_prefixed_name_that_is_not_a_child_is_held_at_warning(
    log_lines: io.StringIO,
    own_level_logger: Callable[[str], logging.Logger],
    name: str,
) -> None:
    """PLT-025: a logger whose name only starts with `uvicorn` or `cva` is outside
    them, so it logs at WARNING and above, even with a lower level of its own."""
    logger = own_level_logger(name)
    logger.debug("probe_debug")
    logger.info("probe_info")
    logger.warning("probe_warning")
    events = [line["event"] for line in lines(log_lines.getvalue())]
    assert events == ["probe_warning"]


def test_plt_025_inherited_levels_hold_cva_child_at_info_and_library_at_warning(
    log_lines: io.StringIO,
) -> None:
    """PLT-025: without levels of their own, a `cva` child writes INFO and a
    library logger does not."""
    logging.getLogger("cva.probe.inherit").info("cva_info")
    logging.getLogger("probe_library.inherit").info("library_info")
    logging.getLogger("uvicornx.inherit").info("uvicornx_info")
    events = [line["event"] for line in lines(log_lines.getvalue())]
    assert events == ["cva_info"]
