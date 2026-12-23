"""Tests for specs/platform/spec.md: PLT-025 structured JSON logs (NFR-9, SEC-27)."""

import ast
import io
import json
import logging
import subprocess
import uuid
from pathlib import Path

import pytest
from api_app import ALLOWED_KEYS, RAISE_LINE, client, lines, planted
from hooked_repo import BACKEND_DIR, clean_env

from cva.interfaces.http import __main__ as api_main
from cva.interfaces.platform.logs import method_label, request_id

CVA_SOURCE = BACKEND_DIR / "src" / "cva"
LOG_METHODS = {"debug", "info", "warning", "error", "exception", "critical"}


def _request_lines(stream: io.StringIO) -> list[dict[str, object]]:
    return [line for line in lines(stream.getvalue()) if line["event"] == "request"]


def test_plt_025_every_line_is_json_with_only_the_allowed_keys(
    tmp_path: Path, log_lines: io.StringIO
) -> None:
    client(tmp_path).get("/healthz")
    written = lines(log_lines.getvalue())
    assert written
    for line in written:
        assert set(line) <= ALLOWED_KEYS
        assert {"time", "level", "logger", "event", "request_id"} <= set(line)


def test_plt_025_request_line_has_the_route_template(
    tmp_path: Path, log_lines: io.StringIO
) -> None:
    client(tmp_path).get("/healthz")
    [line] = _request_lines(log_lines)
    assert line["time"] == "2026-12-23T09:30:00+00:00"
    assert (line["method"], line["route"], line["status"]) == ("GET", "/healthz", 200)
    assert isinstance(line["duration_ms"], float)


def test_plt_025_unmatched_path_has_no_route(
    tmp_path: Path, log_lines: io.StringIO
) -> None:
    token = planted()
    client(tmp_path).get(f"/{token}")
    [line] = _request_lines(log_lines)
    assert (line["route"], line["status"]) == (None, 404)
    assert token not in log_lines.getvalue()


def test_plt_025_each_request_has_its_own_request_id(
    tmp_path: Path, log_lines: io.StringIO
) -> None:
    api = client(tmp_path)
    api.get("/healthz")
    api.get("/healthz")
    first, second = _request_lines(log_lines)
    assert first["request_id"] != second["request_id"]
    for line in (first, second):
        assert uuid.UUID(str(line["request_id"])).version == 4


def test_plt_025_request_id_is_never_taken_from_the_request(
    tmp_path: Path, log_lines: io.StringIO
) -> None:
    token = planted()
    client(tmp_path).get("/healthz", headers={"X-Request-ID": token})
    [line] = _request_lines(log_lines)
    assert line["request_id"] != token
    assert token not in log_lines.getvalue()


def test_plt_025_token_in_a_request_is_never_logged(
    tmp_path: Path, log_lines: io.StringIO
) -> None:
    token = planted()
    api = client(tmp_path)
    api.cookies.set("session", token)
    for method in ("GET", "POST"):
        api.request(
            method,
            f"/healthz?token={token}",
            headers={"Authorization": f"Bearer {token}", "X-Probe": token},
            content=token,
        )
    assert token not in log_lines.getvalue()
    assert [line["route"] for line in _request_lines(log_lines)] == [
        "/healthz",
        "/healthz",
    ]


@pytest.mark.parametrize(
    "body", ["invalid", "valid"], ids=["refused-body", "accepted-body"]
)
def test_plt_025_token_in_a_validated_body_is_never_logged(
    tmp_path: Path, log_lines: io.StringIO, body: str
) -> None:
    token = planted()
    payload = {"n": token} if body == "invalid" else {"n": 1, "extra": token}
    response = client(tmp_path).post("/probe/body", json=payload)
    assert response.status_code == 422
    assert token not in log_lines.getvalue()


def test_plt_025_a_log_call_cannot_replace_the_request_id(
    log_lines: io.StringIO,
) -> None:
    token = planted()
    current = request_id.set("the-request")
    try:
        logging.getLogger("cva.probe").info("probe", extra={"request_id": token})
    finally:
        request_id.reset(current)
    [line] = lines(log_lines.getvalue())
    assert line["request_id"] == "the-request"


def test_plt_025_uvicorn_runs_without_its_own_logging(
    tmp_path: Path, log_lines: io.StringIO, monkeypatch: pytest.MonkeyPatch
) -> None:
    """No uvicorn log configuration and no plain-text access log (ADR-0019)."""
    for name, value in {
        "APP_ENV": "dev",
        "CVA_SECRETS_DIR": str(tmp_path),
        "CVA_REQUIRED_SECRETS": "app_secret_key",
        "CVA_DATABASE_URL": "postgresql+psycopg://cva_runtime@127.0.0.1:1/cva",
        "CVA_DATABASE_PASSWORD_SECRET": "db_runtime_password",
    }.items():
        monkeypatch.setenv(name, value)
    runs: list[dict[str, object]] = []
    monkeypatch.setattr(api_main.uvicorn, "run", lambda app, **kw: runs.append(kw))
    assert api_main.main() == 0
    assert runs == [
        {"host": "0.0.0.0", "port": 8000, "log_config": None, "access_log": False}
    ]


def test_plt_025_planted_http_method_is_written_as_other(
    tmp_path: Path, log_lines: io.StringIO
) -> None:
    token = planted()
    client(tmp_path).request(token, "/healthz")
    [line] = _request_lines(log_lines)
    assert line["method"] == "OTHER"
    assert token not in log_lines.getvalue()


@pytest.mark.parametrize(
    "method", ["GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"]
)
def test_plt_025_known_methods_are_kept(method: str) -> None:
    assert method_label(method) == method


@pytest.mark.parametrize("method", ["get", "TRACE", "CONNECT", "PROPFIND", ""])
def test_plt_025_other_methods_are_other(method: str) -> None:
    assert method_label(method) == "OTHER"


def test_plt_025_exception_logs_only_its_type_and_place(
    tmp_path: Path, log_lines: io.StringIO
) -> None:
    token = planted()
    client(tmp_path).get("/probe/error", params={"message": token})
    text = log_lines.getvalue()
    assert token not in text
    assert "Traceback" not in text
    [failed] = [line for line in lines(text) if line["event"] == "request_failed"]
    assert failed["error_type"] == "RuntimeError"
    assert failed["error_at"] == f"api_app:{RAISE_LINE}"
    assert failed["level"] == "ERROR"
    assert failed["request_id"] == _request_lines(log_lines)[0]["request_id"]


def test_plt_025_formatter_drops_other_fields_and_exception_text(
    log_lines: io.StringIO,
) -> None:
    token = planted()
    try:
        raise ValueError(token)
    except ValueError:
        logging.getLogger("cva.probe").exception(
            "probe_failed", extra={"password": token, "status": 1}
        )
    [line] = lines(log_lines.getvalue())
    assert token not in log_lines.getvalue()
    assert line["status"] == 1
    assert line["error_type"] == "ValueError"
    assert str(line["error_at"]).startswith("test_platform_logs:")
    assert "password" not in line


def test_plt_025_library_loggers_below_warning_are_not_written(
    log_lines: io.StringIO,
) -> None:
    logging.getLogger("sqlalchemy.engine").info("library_info")
    logging.getLogger("sqlalchemy.engine").warning("library_warning")
    logging.getLogger("cva.probe").info("cva_info")
    logging.getLogger("uvicorn.error").info("uvicorn_info")
    events = [line["event"] for line in lines(log_lines.getvalue())]
    assert events == ["library_warning", "cva_info", "uvicorn_info"]


def _non_literal_log_calls(source: str, filename: str) -> list[str]:
    """Logging calls in `source` whose message is not a literal string."""
    found = []
    for node in ast.walk(ast.parse(source)):
        if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)):
            continue
        name = node.func.attr
        position = 1 if name == "log" else 0
        if name not in LOG_METHODS | {"log"}:
            continue
        message = node.args[position] if len(node.args) > position else None
        literal = isinstance(message, ast.Constant) and isinstance(message.value, str)
        # Arguments after the message would be put into `event` (PLT-025).
        if not literal or len(node.args) > position + 1:
            found.append(f"{filename}:{node.lineno}")
    return found


def test_plt_025_cva_log_calls_have_literal_messages() -> None:
    found = [
        call
        for path in sorted(CVA_SOURCE.rglob("*.py"))
        for call in _non_literal_log_calls(
            path.read_text(encoding="utf-8"), path.relative_to(BACKEND_DIR).as_posix()
        )
    ]
    assert found == []


@pytest.mark.parametrize(
    "source",
    [
        'logger.info(f"user {name}")\n',
        "logger.warning(message)\n",
        'logger.error("a %s" % name)\n',
        "logger.log(20, text)\n",
        'logger.warning("not ready: %s", kind)\n',
        'logger.log(30, "not ready: %s", kind)\n',
    ],
)
def test_plt_025_non_literal_log_message_is_detected(source: str) -> None:
    assert _non_literal_log_calls(source, "probe.py") == ["probe.py:1"]


def test_plt_025_startup_refusal_is_one_json_line(tmp_path: Path) -> None:
    env = {
        **clean_env(),
        "APP_ENV": "staging",
        "CVA_SECRETS_DIR": str(tmp_path),
        "CVA_REQUIRED_SECRETS": "app_secret_key",
        "CVA_DATABASE_URL": "postgresql+psycopg://cva_runtime@127.0.0.1:1/cva",
        "CVA_DATABASE_PASSWORD_SECRET": "db_runtime_password",
    }
    result = subprocess.run(
        ["uv", "run", "--locked", "python", "-m", "cva.interfaces.http"],
        cwd=BACKEND_DIR,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert result.returncode == 1, result.stdout + result.stderr
    [line] = lines(result.stdout)
    assert set(line) <= ALLOWED_KEYS
    assert (line["event"], line["level"]) == ("startup_refused", "ERROR")
    assert "APP_ENV" in str(line["reason"])
    assert str(line["time"]).endswith("+00:00")


@pytest.mark.container
def test_plt_025_api_container_logs_are_json(stack_up: Path) -> None:
    from container import compose

    result = compose(stack_up, "logs", "--no-log-prefix", "api")
    assert result.returncode == 0, result.stderr
    written = [json.loads(line) for line in result.stdout.splitlines() if line]
    assert written
    for line in written:
        assert set(line) <= ALLOWED_KEYS
        assert str(line["time"]).endswith("+00:00")
