"""Tests for specs/platform/spec.md: PLT-028 strict request validation (SEC-50)."""

from pathlib import Path

import pytest
from api_app import app, client_of
from fastapi import Body, FastAPI
from fastapi.routing import APIRoute
from pydantic import BaseModel, ConfigDict

from cva.interfaces.http.app import create_app
from cva.interfaces.http.schemas import StrictModel


def _loose_body_models(application: FastAPI) -> list[str]:
    """Routes with a request body that is not exactly a `StrictModel` subclass."""
    found = []
    for route in application.routes:
        if not isinstance(route, APIRoute):
            continue
        for param in route.dependant.body_params:
            model = param.field_info.annotation
            strict = isinstance(model, type) and issubclass(model, StrictModel)
            if not strict:
                found.append(route.path)
    return found


def test_plt_028_strict_model_configuration_is_exact() -> None:
    assert StrictModel.model_config == ConfigDict(strict=True, extra="forbid")


def test_plt_028_real_app_has_no_loose_body_model(tmp_path: Path) -> None:
    application = create_app(
        secrets_dir=tmp_path, required=(), database_ready=lambda: True
    )
    assert _loose_body_models(application) == []


def test_plt_028_probe_body_route_uses_a_strict_model(tmp_path: Path) -> None:
    assert _loose_body_models(app(tmp_path)) == []


class Loose(BaseModel):
    n: int


def _loose_model(body: Loose) -> None:
    return None


def _optional_model(body: Loose | None = None) -> None:
    return None


def _plain_dict(body: dict[str, int]) -> None:
    return None


def _scalar(n: int = Body()) -> None:
    return None


@pytest.mark.parametrize(
    "endpoint",
    [_loose_model, _optional_model, _plain_dict, _scalar],
    ids=["loose-model", "optional-model", "dict", "scalar"],
)
def test_plt_028_body_that_is_not_a_strict_model_is_detected(
    tmp_path: Path, endpoint: object
) -> None:
    application = app(tmp_path)
    application.add_api_route("/probe/loose", endpoint, methods=["POST"])
    assert _loose_body_models(application) == ["/probe/loose"]


@pytest.mark.parametrize(
    "body",
    [{"n": 1, "extra": 2}, {"n": "1"}, {"n": 1.0}, {}],
    ids=["unknown-field", "string-for-int", "float-for-int", "missing"],
)
def test_plt_028_invalid_body_is_refused_before_the_route_runs(
    tmp_path: Path, body: dict[str, object]
) -> None:
    application = app(tmp_path)
    response = client_of(application).post("/probe/body", json=body)
    assert response.status_code == 422
    assert application.state.probe_calls == []


def test_plt_028_valid_body_is_accepted(tmp_path: Path) -> None:
    application = app(tmp_path)
    response = client_of(application).post("/probe/body", json={"n": 3})
    assert (response.status_code, response.json()) == (200, {"n": 3})
    assert application.state.probe_calls == [3]
