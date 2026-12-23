"""The FastAPI app with the health and readiness probes (NFR-10; PLT-017)."""

from collections.abc import Callable, Sequence
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse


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


def create_app(
    *, secrets_dir: Path, required: Sequence[str], database_ready: Callable[[], bool]
) -> FastAPI:
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    app.state.secrets_dir = secrets_dir
    app.state.required_secrets = tuple(required)
    app.state.database_ready = database_ready
    app.add_api_route("/healthz", healthz, methods=["GET"])
    app.add_api_route("/readyz", readyz, methods=["GET"])
    return app
