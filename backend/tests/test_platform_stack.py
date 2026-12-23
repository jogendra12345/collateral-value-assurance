"""Tests for specs/platform/spec.md: PLT-018 one-command stack (`make up`).

The smoke test runs in a temporary copy of the repository with its own generated
secrets and its own Compose project name, never in the real `secrets/`.
"""

import json
import re
from pathlib import Path

import httpx2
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
DEBIAN_BASE = (
    "debian:trixie-20261218-slim@sha256:"
    "faa19aad47c2bab02ff384beff2e98af8a452d6a089015a639b502e123d48979"
)
POSTGRES_BASE = (
    "postgres:16.16-trixie@sha256:"
    "8c56a5f8982cf54400049fdfa1887ac6c3894f9a3c2e1c96646a69a7b9751084"
)
# The containers' own listening ports (PLT-023): reached only inside the stack.
API_PORT, WEB_PORT = 8000, 3000
DATABASE_URL = "postgresql+psycopg://{role}@db:5432/cva?connect_timeout=3"
API_PROBE = (
    "import sys, urllib.request; sys.exit(urllib.request.urlopen("
    f"'http://127.0.0.1:{API_PORT}/healthz', timeout=3).status != 200)"
)
WEB_PROBE = (
    f"fetch('http://127.0.0.1:{WEB_PORT}/').then((r) => process.exit(r.ok ? 0 : 1), "
    "() => process.exit(1))"
)
API_HEALTHCHECK = ["CMD", "python", "-c", API_PROBE]
WEB_HEALTHCHECK = ["CMD", "/usr/local/bin/node", "-e", WEB_PROBE]
EGRESS_HEALTHCHECK = ["CMD", "bash", "-c", "exec 3<>/dev/tcp/127.0.0.1/3128"]
# A real request: a 2xx or 3xx status line is needed, not only an open port.
PROXY_PROBE = (
    "exec 3<>/dev/tcp/127.0.0.1/8080 && printf 'GET / HTTP/1.0\\r\\n\\r\\n' >&3 "
    "&& head -c 12 <&3 | grep -qE '^HTTP/1\\.[01] [23][0-9][0-9]'"
)
PROXY_HEALTHCHECK = ["CMD", "bash", "-c", PROXY_PROBE]
# Over TCP: the image's first-start server listens only on its socket (DB-001).
DB_HEALTHCHECK = [
    "CMD",
    "pg_isready",
    "--host=127.0.0.1",
    "--username=postgres",
    "--dbname=cva",
]
SERVICES = ["api", "db", "egress-proxy", "migrate", "proxy", "web"]
# `migrate` runs once and exits (DB-003).
RUNNING = [name for name in SERVICES if name != "migrate"]
FOLDERS = {
    "api": "backend",
    "web": "frontend",
    "egress-proxy": "deploy/egress-proxy",
    "proxy": "deploy/proxy",
    "db": "deploy/db",
}
FROM = re.compile(r"^FROM\s+(\S+)(?:\s+AS\s+\S+)?\s*$", re.MULTILINE | re.IGNORECASE)


def _froms(folder: str) -> list[str]:
    return FROM.findall((REPO_DIR / folder / "Dockerfile").read_text("utf-8"))


def test_plt_018_base_images_are_pinned_by_digest() -> None:
    assert sorted(set(_froms("backend"))) == sorted({PYTHON_BASE, UV_IMAGE})
    assert sorted(set(_froms("frontend"))) == sorted({NODE_BASE, DISTROLESS})
    assert _froms("deploy/egress-proxy") == [DEBIAN_BASE]
    assert _froms("deploy/proxy") == [DEBIAN_BASE]
    assert _froms("deploy/db") == [POSTGRES_BASE]
    for image in [i for folder in FOLDERS.values() for i in _froms(folder)]:
        assert re.fullmatch(r"[\w./-]+:[\w.-]+@sha256:[0-9a-f]{64}", image), image


def test_plt_018_images_run_as_non_root_users() -> None:
    backend = (REPO_DIR / "backend" / "Dockerfile").read_text("utf-8")
    frontend = (REPO_DIR / "frontend" / "Dockerfile").read_text("utf-8")
    assert backend.rstrip().splitlines()[-3:][0].startswith("USER 10001")
    assert "USER 65532" in frontend
    assert "uv sync --locked --no-dev" in backend
    users = {"deploy/egress-proxy": "13", "deploy/proxy": "33", "deploy/db": "999"}
    for folder, user in users.items():
        text = (REPO_DIR / folder / "Dockerfile").read_text("utf-8")
        assert re.findall(r"^USER (.+)$", text, re.MULTILINE) == [user], folder


def test_plt_018_compose_has_exactly_the_services_of_today() -> None:
    config = _compose_config()
    assert config["name"] == "cva"
    services = config["services"]
    assert isinstance(services, dict)
    assert sorted(services) == SERVICES
    api, web = services["api"], services["web"]
    egress, proxy = services["egress-proxy"], services["proxy"]
    images = {n: f"cva/{n}:local" for n in RUNNING}
    assert {n: s["image"] for n, s in services.items()} == {
        **images,
        "migrate": images["api"],
    }
    assert api["command"] == ["python", "-m", "cva.interfaces.http"]
    assert api["environment"] == {
        "APP_ENV": "${APP_ENV:-dev}",
        "CVA_SECRETS_DIR": "/run/secrets",
        # The names of the secrets api mounts, never values (D-23).
        "CVA_REQUIRED_SECRETS": ",".join(s["source"] for s in api["secrets"]),
        "CVA_DATABASE_URL": DATABASE_URL.format(role="cva_runtime"),
        "CVA_DATABASE_PASSWORD_SECRET": "db_runtime_password",
        "HTTPS_PROXY": "http://egress-proxy:3128",
        "NO_PROXY": "localhost,127.0.0.1,api,web,egress-proxy,proxy,db,migrate",
    }
    assert web["environment"] == {
        "NEXT_TELEMETRY_DISABLED": "1",
        "HOSTNAME": "0.0.0.0",
        "PORT": str(WEB_PORT),
    }
    assert "environment" not in egress
    assert "environment" not in proxy
    assert {n: services[n]["healthcheck"]["test"] for n in RUNNING} == {
        "api": API_HEALTHCHECK,
        "web": WEB_HEALTHCHECK,
        "egress-proxy": EGRESS_HEALTHCHECK,
        "proxy": PROXY_HEALTHCHECK,
        "db": DB_HEALTHCHECK,
    }
    assert proxy["depends_on"] == {
        "api": {"condition": "service_healthy", "required": True},
        "web": {"condition": "service_healthy", "required": True},
    }
    for name, folder in FOLDERS.items():
        build = services[name]["build"]
        assert Path(build["context"]).resolve() == (REPO_DIR / folder).resolve()
        assert build["dockerfile"] == "Dockerfile"


def test_plt_018_database_and_migrations_start_before_api() -> None:
    """DB-001, DB-002, DB-003: `db` healthy, then `migrate` succeeds, then `api`."""
    config = _compose_config()
    services = config["services"]
    assert isinstance(services, dict)
    api, db, migrate = services["api"], services["db"], services["migrate"]
    assert db["environment"] == {
        "POSTGRES_DB": "cva",
        "POSTGRES_PASSWORD_FILE": "/run/secrets/db_admin_password",
    }
    assert [(v["type"], v["source"], v["target"]) for v in db["volumes"]] == [
        ("volume", "db_data", "/var/lib/postgresql/data")
    ]
    volumes = config["volumes"]
    assert isinstance(volumes, dict)
    assert list(volumes) == ["db_data"]
    assert migrate["command"] == ["alembic", "upgrade", "head"]
    assert migrate["environment"] == {
        "CVA_SECRETS_DIR": "/run/secrets",
        "CVA_DATABASE_URL": DATABASE_URL.format(role="cva_migration"),
        "CVA_DATABASE_PASSWORD_SECRET": "db_migration_password",
    }
    assert migrate["depends_on"] == {
        "db": {"condition": "service_healthy", "required": True}
    }
    assert api["depends_on"] == {
        "migrate": {"condition": "service_completed_successfully", "required": True}
    }


def _in_api(stack_up: Path, path: str) -> tuple[int, object]:
    """GET one API path from inside the api container (no host port, PLT-023)."""
    from container import compose

    code = (
        "import json, sys, urllib.request; r = urllib.request.urlopen("
        f"'http://127.0.0.1:{API_PORT}' + sys.argv[1], timeout=30); "
        "print(json.dumps([r.status, json.loads(r.read())]))"
    )
    result = compose(stack_up, "exec", "-T", "api", "python", "-c", code, path)
    assert result.returncode == 0, result.stdout + result.stderr
    status, body = json.loads(result.stdout)
    return status, body


@pytest.mark.container
def test_plt_018_make_up_starts_a_healthy_stack(stack_up: Path) -> None:
    assert _in_api(stack_up, "/healthz") == (200, {"status": "ok"})
    assert _in_api(stack_up, "/readyz") == (200, {"status": "ready"})
    # Literal URL only (PLT-010): the start page through proxy (PLT-023).
    start = httpx2.get("http://127.0.0.1:8080/", timeout=30)
    assert start.status_code == 200
    assert "<h1>Collateral Value Assurance</h1>" in start.text


@pytest.mark.container
def test_plt_018_make_up_prints_the_proxy_address(stack_up: Path) -> None:
    from container import SMOKE_PROJECT, make

    result = make("up", cwd=stack_up, project=SMOKE_PROJECT)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "CVA is up: http://127.0.0.1:8080/" in result.stdout.splitlines()


@pytest.mark.container
def test_plt_018_containers_run_as_non_root(stack_up: Path) -> None:
    from container import compose, docker

    users = {}
    for service in RUNNING:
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
    assert users == {
        "api": "10001 true",
        "web": "65532 true",
        "egress-proxy": "13 true",
        "proxy": "33 true",
        "db": "999 true",
    }


CHAIN_HEAD_ID = (
    "import os, sqlalchemy as sa; from cva.adapters.database import engine; "
    "print(engine.from_environment(os.environ).connect()"
    ".scalar(sa.text('SELECT id FROM audit_chain_head')))"
)


@pytest.mark.container
def test_db_001_host_cannot_reach_the_database(stack_up: Path) -> None:
    """Docker publishes no host port for `db` (SEC-29)."""
    from container import compose, docker

    [db] = compose(stack_up, "ps", "--quiet", "db").stdout.split()
    ports = docker(stack_up, "port", db)
    assert (ports.returncode, ports.stdout.strip()) == (0, "")


@pytest.mark.container
def test_db_001_make_down_keeps_the_data(stack_up: Path) -> None:
    from container import SMOKE_PROJECT, compose, make

    def chain_head() -> str:
        found = compose(stack_up, "exec", "-T", "api", "python", "-c", CHAIN_HEAD_ID)
        assert found.returncode == 0, found.stdout + found.stderr
        return found.stdout.strip()

    before = chain_head()
    for target in ("down", "up"):
        result = make(target, cwd=stack_up, project=SMOKE_PROJECT)
        assert result.returncode == 0, result.stdout + result.stderr
    assert chain_head() == before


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
