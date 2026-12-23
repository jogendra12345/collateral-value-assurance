"""The one error mapper: RFC 9457 problems with `request_id` (§15, SEC-54; PLT-027)."""

from collections.abc import Mapping
from http import HTTPStatus
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from cva.interfaces.platform.logs import request_id

MEDIA_TYPE = "application/problem+json"


def problem(
    status: int,
    *,
    headers: Mapping[str, str] | None = None,
    extra: Mapping[str, Any] | None = None,
) -> JSONResponse:
    body: dict[str, Any] = {
        "type": "about:blank",
        "title": HTTPStatus(status).phrase,
        "status": status,
        "request_id": request_id.get(),
    }
    body.update(extra or {})
    return JSONResponse(
        body, status_code=status, headers=dict(headers or {}), media_type=MEDIA_TYPE
    )


async def _http_error(request: Request, error: HTTPException) -> JSONResponse:
    return problem(error.status_code, headers=error.headers)


async def _validation_error(
    request: Request, error: RequestValidationError
) -> JSONResponse:
    # Locations and types only: never the input values or the messages.
    errors = [
        {"location": list(item["loc"]), "type": item["type"]} for item in error.errors()
    ]
    return problem(422, extra={"errors": errors})


def install(app: FastAPI) -> None:
    app.add_exception_handler(HTTPException, _http_error)
    app.add_exception_handler(RequestValidationError, _validation_error)
