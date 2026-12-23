"""Tests for specs/platform/spec.md: PLT-027 errors as RFC 9457 problems (SEC-54)."""

import io
from pathlib import Path

import pytest
from api_app import client, lines, planted

PROBLEM = "application/problem+json"


def _request_id(stream: io.StringIO) -> object:
    [line] = [x for x in lines(stream.getvalue()) if x["event"] == "request"]
    return line["request_id"]


@pytest.mark.parametrize(
    ("method", "path", "status", "title"),
    [
        ("GET", "/no-such-path", 404, "Not Found"),
        ("POST", "/healthz", 405, "Method Not Allowed"),
        ("GET", "/probe/busy", 429, "Too Many Requests"),
    ],
)
def test_plt_027_http_error_is_a_problem_with_request_id(
    tmp_path: Path,
    log_lines: io.StringIO,
    method: str,
    path: str,
    status: int,
    title: str,
) -> None:
    response = client(tmp_path).request(method, path)
    assert response.status_code == status
    assert response.headers["content-type"] == PROBLEM
    assert response.json() == {
        "type": "about:blank",
        "title": title,
        "status": status,
        "request_id": _request_id(log_lines),
    }


def test_plt_027_method_not_allowed_keeps_its_allow_header(tmp_path: Path) -> None:
    response = client(tmp_path).post("/healthz")
    assert response.status_code == 405
    assert response.headers["allow"] == "GET"


def test_plt_027_http_error_keeps_its_retry_after_header(tmp_path: Path) -> None:
    response = client(tmp_path).get("/probe/busy")
    assert response.headers["retry-after"] == "5"


def test_plt_027_validation_error_gives_locations_and_types_only(
    tmp_path: Path, log_lines: io.StringIO
) -> None:
    token = planted()
    response = client(tmp_path).post("/probe/body", json={"n": token})
    assert response.status_code == 422
    assert response.headers["content-type"] == PROBLEM
    assert response.json() == {
        "type": "about:blank",
        "title": "Unprocessable Entity",  # Python 3.12's HTTPStatus phrase
        "status": 422,
        "request_id": _request_id(log_lines),
        "errors": [{"location": ["body", "n"], "type": "int_type"}],
    }
    assert token not in response.text


def test_plt_027_unhandled_error_is_a_500_problem_without_internals(
    tmp_path: Path, log_lines: io.StringIO
) -> None:
    token = planted()
    response = client(tmp_path).get("/probe/error", params={"message": token})
    assert response.status_code == 500
    assert response.headers["content-type"] == PROBLEM
    assert response.json() == {
        "type": "about:blank",
        "title": "Internal Server Error",
        "status": 500,
        "request_id": _request_id(log_lines),
    }
    for text in (response.text, log_lines.getvalue()):
        assert token not in text
        assert "Traceback" not in text
    assert "RuntimeError" not in response.text
    [failed] = [
        x for x in lines(log_lines.getvalue()) if x["event"] == "request_failed"
    ]
    assert set(failed) >= {"error_type", "error_at"}


def test_plt_027_probes_keep_their_bodies(tmp_path: Path) -> None:
    response = client(tmp_path).get("/healthz")
    assert response.headers["content-type"] == "application/json"
    assert response.json() == {"status": "ok"}
