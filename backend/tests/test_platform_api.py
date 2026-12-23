"""Tests for specs/platform/spec.md: PLT-017 backend API health and environment.

The app runs in the test process (FastAPI's test client); secrets are files in a
temporary folder.
"""

import json
import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from hooked_repo import BACKEND_DIR, clean_env

from cva.application import environment
from cva.application.environment import StartupRefused, check_startup
from cva.interfaces.http import ROUTES
from cva.interfaces.http.app import create_app
from cva.interfaces.platform.wiring import database_probe

SECRET = "app_secret_key"


SETTINGS = {
    "CVA_REQUIRED_SECRETS": SECRET,
    "CVA_DATABASE_URL": "postgresql+psycopg://cva_runtime@127.0.0.1:1/cva",
    "CVA_DATABASE_PASSWORD_SECRET": "db_runtime_password",
}


def _client(secrets_dir: Path, *, database: bool = True) -> TestClient:
    app = create_app(
        secrets_dir=secrets_dir, required=(SECRET,), database_ready=lambda: database
    )
    return TestClient(app)


def test_plt_017_healthz_says_ok(tmp_path: Path) -> None:
    response = _client(tmp_path).get("/healthz")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_plt_017_readyz_is_ready_with_every_secret_file(tmp_path: Path) -> None:
    (tmp_path / SECRET).write_text("value\n", encoding="utf-8")
    response = _client(tmp_path).get("/readyz")
    assert response.status_code == 200
    assert response.json() == {"status": "ready"}


@pytest.mark.parametrize("content", [None, "", "\n"], ids=["missing", "empty", "blank"])
def test_plt_017_readyz_is_not_ready_without_a_secret(
    tmp_path: Path, content: str | None
) -> None:
    if content is not None:
        (tmp_path / SECRET).write_text(content, encoding="utf-8")
    response = _client(tmp_path).get("/readyz")
    assert response.status_code == 503
    assert response.json() == {"status": "not ready"}
    assert SECRET not in response.text


def test_plt_017_readyz_is_not_ready_without_the_database(tmp_path: Path) -> None:
    (tmp_path / SECRET).write_text("value\n", encoding="utf-8")
    response = _client(tmp_path, database=False).get("/readyz")
    assert response.status_code == 503
    assert response.json() == {"status": "not ready"}


def test_plt_017_readiness_probe_is_wired_to_the_database(tmp_path: Path) -> None:
    """The real probe: nothing listens on the port in SETTINGS."""
    (tmp_path / "db_runtime_password").write_text("value\n", encoding="utf-8")
    probe = database_probe(SETTINGS | {"CVA_SECRETS_DIR": str(tmp_path)})
    assert probe() is False


def test_plt_017_app_has_exactly_the_declared_routes(tmp_path: Path) -> None:
    app = create_app(
        secrets_dir=tmp_path, required=(SECRET,), database_ready=lambda: True
    )
    routes = {
        (method, route.path)
        for route in app.routes
        for method in getattr(route, "methods", set())
    }
    assert routes == {("GET", "/healthz"), ("GET", "/readyz"), ("GET", "/metrics")}
    assert ROUTES == {
        ("GET", "/healthz"): "anyone, no data",
        ("GET", "/readyz"): "anyone, no data",
        ("GET", "/metrics"): "internal network only",
    }
    assert (app.docs_url, app.redoc_url, app.openapi_url) == (None, None, None)


@pytest.mark.parametrize("app_env", ["dev", "test", "demo", "production"])
def test_plt_017_known_environments_start(app_env: str) -> None:
    assert check_startup(app_env, {}) == app_env


@pytest.mark.parametrize("app_env", [None, "", "staging", "Dev", " dev"])
def test_plt_017_missing_or_unknown_environment_is_refused(
    app_env: str | None,
) -> None:
    with pytest.raises(StartupRefused, match="APP_ENV"):
        check_startup(app_env, {})


@pytest.mark.parametrize("app_env", ["dev", "test", "production"])
def test_plt_017_demo_feature_outside_demo_is_refused(app_env: str) -> None:
    with pytest.raises(StartupRefused, match="probe_feature"):
        check_startup(app_env, {"probe_feature": True})
    assert check_startup(app_env, {"probe_feature": False}) == app_env


def test_plt_017_demo_feature_in_demo_starts() -> None:
    assert check_startup("demo", {"probe_feature": True}) == "demo"


def test_plt_017_no_demo_only_feature_exists_yet() -> None:
    assert environment.DEMO_ONLY_FEATURES == ()
    assert environment.ENVIRONMENTS == ("dev", "test", "demo", "production")


def test_plt_017_api_refuses_to_start_in_an_unknown_environment(
    tmp_path: Path,
) -> None:
    env = {
        **clean_env(),
        **SETTINGS,
        "APP_ENV": "staging",
        "CVA_SECRETS_DIR": str(tmp_path),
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
    assert "APP_ENV" in result.stdout + result.stderr
    assert "Uvicorn running" not in result.stdout + result.stderr


@pytest.mark.parametrize("missing", ["CVA_SECRETS_DIR", *SETTINGS])
def test_plt_017_api_refuses_to_start_without_its_settings(
    tmp_path: Path, missing: str
) -> None:
    """D-23, DB-002: the API needs them to know its secrets and its database."""
    env = {
        **clean_env(),
        **SETTINGS,
        "APP_ENV": "dev",
        "CVA_SECRETS_DIR": str(tmp_path),
    }
    del env[missing]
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
    # One JSON line naming only the missing setting (PLT-025).
    [line] = [json.loads(text) for text in result.stdout.splitlines() if text]
    assert line["event"] == "startup_refused"
    assert line["reason"] == f"{missing} must be set"
    assert "Uvicorn running" not in result.stdout + result.stderr
