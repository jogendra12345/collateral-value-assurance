"""The FastAPI app: probes, metrics, logs and errors (NFR-9, NFR-10; PLT-017, PLT-025
to PLT-029)."""

import logging
import time
import uuid
from collections.abc import Awaitable, Callable, Sequence
from pathlib import Path

from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse
from prometheus_client import (
    CONTENT_TYPE_LATEST,
    CollectorRegistry,
    Histogram,
    generate_latest,
)

from cva.interfaces.http import errors
from cva.interfaces.platform.logs import method_label, request_id

logger = logging.getLogger("cva.http")


def _secrets_present(secrets_dir: Path, required: Sequence[str]) -> bool:
    for name in required:
        try:
            if not (secrets_dir / name).read_text(encoding="utf-8").strip():
                return False
        except OSError:
            return False
    return True


def healthz() -> dict[str, str]:
    return {"status": "ok"}


def readyz(request: Request) -> JSONResponse:
    state = request.app.state
    if (
        _secrets_present(state.secrets_dir, state.required_secrets)
        and state.database_ready()
    ):
        return JSONResponse({"status": "ready"})
    return JSONResponse({"status": "not ready"}, status_code=503)


def metrics(request: Request) -> Response:
    """Prometheus text format, this process only (ADR-0019; PLT-029)."""
    return Response(
        generate_latest(request.app.state.metrics_registry),
        media_type=CONTENT_TYPE_LATEST,
    )


async def _handle(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    """Request id, one `request` log line, the latency metric and the 500 problem."""
    token = request_id.set(str(uuid.uuid4()))
    started = time.perf_counter()
    try:
        try:
            response = await call_next(request)
        except Exception as error:
            logger.error("request_failed", exc_info=error)
            response = errors.problem(500)
        route = request.scope.get("route")
        template = getattr(route, "path", None)
        method = method_label(request.method)
        seconds = time.perf_counter() - started
        request.app.state.request_duration.labels(
            method=method,
            route=template or "unmatched",
            status=str(response.status_code),
        ).observe(seconds)
        logger.info(
            "request",
            extra={
                "method": method,
                "route": template,
                "status": response.status_code,
                "duration_ms": round(seconds * 1000, 3),
            },
        )
        return response
    finally:
        request_id.reset(token)


def create_app(
    *, secrets_dir: Path, required: Sequence[str], database_ready: Callable[[], bool]
) -> FastAPI:
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    app.state.secrets_dir = secrets_dir
    app.state.required_secrets = tuple(required)
    app.state.database_ready = database_ready
    registry = CollectorRegistry()
    app.state.metrics_registry = registry
    app.state.request_duration = Histogram(
        "cva_http_request_duration_seconds",
        "API request duration in seconds, by method, route template and status.",
        ["method", "route", "status"],
        registry=registry,
    )
    errors.install(app)
    app.middleware("http")(_handle)
    app.add_api_route("/healthz", healthz, methods=["GET"])
    app.add_api_route("/readyz", readyz, methods=["GET"])
    app.add_api_route("/metrics", metrics, methods=["GET"])
    return app
