"""The API app in the test process, with probe routes (PLT-025 to PLT-029)."""

import json
import secrets
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from cva.interfaces.http.app import create_app
from cva.interfaces.http.schemas import StrictModel

# Every key a JSON log line may hold (PLT-025, PLT-026).
ALLOWED_KEYS = {
    "time",
    "level",
    "logger",
    "event",
    "request_id",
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
}


def planted() -> str:
    """A fresh token, made at run time so no secret-looking text is in the code."""
    return "PLANTED" + secrets.token_hex(8).upper()


class Probe(StrictModel):
    n: int


def raise_planted(message: str) -> None:
    raise RuntimeError(message)


RAISE_LINE = raise_planted.__code__.co_firstlineno + 1


def app(secrets_dir: Path) -> FastAPI:
    """The real app plus probe routes for a body, an exception and a 429."""
    application = create_app(
        secrets_dir=secrets_dir, required=(), database_ready=lambda: True
    )
    calls: list[int] = []
    application.state.probe_calls = calls

    def probe_body(body: Probe) -> dict[str, int]:
        calls.append(body.n)
        return {"n": body.n}

    def probe_error(message: str = "") -> None:
        raise_planted(message)

    def probe_busy() -> None:
        raise HTTPException(429, headers={"Retry-After": "5"})

    application.add_api_route("/probe/body", probe_body, methods=["POST"])
    application.add_api_route("/probe/error", probe_error, methods=["GET"])
    application.add_api_route("/probe/busy", probe_busy, methods=["GET"])
    return application


def client_of(application: FastAPI) -> TestClient:
    return TestClient(application, raise_server_exceptions=False)


def client(secrets_dir: Path) -> TestClient:
    return client_of(app(secrets_dir))


def lines(text: str) -> list[dict[str, object]]:
    """The JSON log lines written so far; each must parse."""
    return [json.loads(line) for line in text.splitlines() if line.strip()]
