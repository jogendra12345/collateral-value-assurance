"""Tests for specs/platform/spec.md: PLT-018 one-command stack (`make up`).

The smoke test runs in a temporary copy of the repository with its own generated
secrets and its own Compose project name, never in the real `secrets/`.
"""

import re
from pathlib import Path

import httpx
import pytest
import stack
from hooked_repo import REPO_DIR
from test_platform_secrets import _compose_config

PYTHON_BASE = (
    "python:3.12.16-slim-trixie@sha256:"
    "d348349087e79cfc52b4a3eda389c62ff9cee8f71f01cafb9e0f4e3e7eb70c14"
)
UV_IMAGE = (
    "ghcr.io/astral-sh/uv:0.13.15@sha256:"
    "9e1afff0fa28872489c48436636abdb8b81f1a7cb4ad2052e73cb28b834f0027"
)
NODE_BASE = (
    "node:26.15.0-trixie-slim@sha256:"
    "d1bc497dd8ceb2b022365a924f667bca16d1cfe64079911ede70f426a8346818"
)
DISTROLESS = (
    "gcr.io/distroless/cc-debian13:nonroot@sha256:"
    "147226966a55b5d45e282d5c504872f2b0abcc2ef2a3a7eba44f8e175f872bdd"
)
API_PROBE = (
    "import sys, urllib.request; sys.exit(urllib.request.urlopen("
    "'http://127.0.0.1:8000/healthz', timeout=3).status != 200)"
)
WEB_PROBE = (
    "fetch('http://127.0.0.1:3000/').then((r) => process.exit(r.ok ? 0 : 1), "
    "() => process.exit(1))"
)
API_HEALTHCHECK = ["CMD", "python", "-c", API_PROBE]
WEB_HEALTHCHECK = ["CMD", "/usr/local/bin/node", "-e", WEB_PROBE]
FROM = re.compile(r"^FROM\s+(\S+)(?:\s+AS\s+\S+)?\s*$", re.MULTILINE | re.IGNORECASE)


def _froms(folder: str) -> list[str]:
    return FROM.findall((REPO_DIR / folder / "Dockerfile").read_text("utf-8"))


def test_plt_018_base_images_are_pinned_by_digest() -> None:
    assert sorted(set(_froms("backend"))) == sorted({PYTHON_BASE, UV_IMAGE})
    assert sorted(set(_froms("frontend"))) == sorted({NODE_BASE, DISTROLESS})
    for image in _froms("backend") + _froms("frontend"):
        assert re.fullmatch(r"[\w./-]+:[\w.-]+@sha256:[0-9a-f]{64}", image), image


def test_plt_018_images_run_as_non_root_users() -> None:
    backend = (REPO_DIR / "backend" / "Dockerfile").read_text("utf-8")
    frontend = (REPO_DIR / "frontend" / "Dockerfile").read_text("utf-8")
    assert backend.rstrip().splitlines()[-3:][0].startswith("USER 10001")
    assert "USER 65532" in frontend
    assert "uv sync --locked --no-dev" in backend


def test_plt_018_compose_has_exactly_the_services_of_today() -> None:
    config = _compose_config()
    assert config["name"] == "cva"
    services = config["services"]
    assert isinstance(services, dict)
    assert sorted(services) == ["api", "web"]
    api, web = services["api"], services["web"]
    assert api["image"] == "cva/api:local"
    assert web["image"] == "cva/web:local"
    assert api["command"] == ["python", "-m", "cva.interfaces.http"]
    assert api["environment"] == {
        "APP_ENV": "dev",
        "CVA_SECRETS_DIR": "/run/secrets",
        # The names from the secrets list, never values (D-23).
        "CVA_REQUIRED_SECRETS": ",".join(stack.secret_names(REPO_DIR)),
    }
    assert web["environment"] == {
        "NEXT_TELEMETRY_DISABLED": "1",
        "HOSTNAME": "0.0.0.0",
        "PORT": "3000",
    }
    assert [s["source"] for s in api["secrets"]] == ["app_secret_key"]
    assert "secrets" not in web
    ports = {
        name: [(p["host_ip"], p["published"], p["target"]) for p in s["ports"]]
        for name, s in services.items()
    }
    assert ports == {
        "api": [("127.0.0.1", "8000", 8000)],
        "web": [("127.0.0.1", "3000", 3000)],
    }
    assert api["healthcheck"]["test"] == API_HEALTHCHECK
    assert web["healthcheck"]["test"] == WEB_HEALTHCHECK
    for name, folder in (("api", "backend"), ("web", "frontend")):
        build = services[name]["build"]
        assert Path(build["context"]).resolve() == (REPO_DIR / folder).resolve()
        assert build["dockerfile"] == "Dockerfile"


@pytest.mark.container
def test_plt_018_make_up_starts_a_healthy_stack(stack_up: Path) -> None:
    # Literal URLs only (PLT-010); httpx is FastAPI's test client (PLT-017).
    healthz = httpx.get("http://127.0.0.1:8000/healthz", timeout=30)
    assert (healthz.status_code, healthz.json()) == (200, {"status": "ok"})
    readyz = httpx.get("http://127.0.0.1:8000/readyz", timeout=30)
    assert (readyz.status_code, readyz.json()) == (200, {"status": "ready"})
    start = httpx.get("http://127.0.0.1:3000/", timeout=30)
    assert start.status_code == 200
    assert "<h1>Collateral Value Assurance</h1>" in start.text


@pytest.mark.container
def test_plt_018_containers_run_as_non_root(stack_up: Path) -> None:
    from container import compose, docker

    users = {}
    for service in ("api", "web"):
        ids = compose(stack_up, "ps", "--quiet", service).stdout.split()
        assert len(ids) == 1, service
        inspected = docker(
            stack_up,
            "inspect",
            "--format",
            "{{.Config.User}} {{.State.Running}}",
            ids[0],
        )
        users[service] = inspected.stdout.strip()
    assert users == {"api": "10001 true", "web": "65532 true"}


@pytest.mark.container
def test_plt_016_rendered_compose_holds_no_generated_secret(stack_up: Path) -> None:
    from container import compose

    rendered = compose(stack_up, "config", "--format", "json")
    assert rendered.returncode == 0, rendered.stderr
    values = [p.read_text("utf-8").strip() for p in (stack_up / "secrets").iterdir()]
    assert len(values) == len(stack.secret_names(stack_up))
    # A count only, so a failure never prints a secret value.
    assert sum(1 for v in values if v in rendered.stdout) == 0


@pytest.mark.container
def test_plt_018_api_container_refuses_an_unknown_environment(stack_up: Path) -> None:
    from container import compose

    result = compose(
        stack_up, "run", "--rm", "--no-deps", "-e", "APP_ENV=staging", "api"
    )
    assert result.returncode == 1, result.stdout + result.stderr
    assert "APP_ENV" in result.stdout + result.stderr
