"""Tests for specs/platform/spec.md: PLT-023 host ports and the `proxy` (SEC-29)."""

import re
import socket
import subprocess
from pathlib import Path

import httpx2
import pytest
import yaml
from hooked_repo import REPO_DIR, clean_env
from test_platform_secrets import _compose_config

NGINX_CONF = """\
# PLT-023: the proxy (nginx), the only service with a host port. Plain HTTP on
# 127.0.0.1 until F2 adds TLS, security headers and rate limits. No resolver: it
# can reach only the two upstreams below. No access log, and errors at `crit` only:
# lower levels name the request path and query, which are never logged.
worker_processes 1;
pid /tmp/nginx.pid;
error_log stderr crit;

events {
    worker_connections 256;
}

http {
    server_tokens off;
    access_log off;
    client_body_temp_path /tmp/client_body;
    proxy_temp_path /tmp/proxy;
    fastcgi_temp_path /tmp/fastcgi;
    uwsgi_temp_path /tmp/uwsgi;
    scgi_temp_path /tmp/scgi;

    server {
        listen 8080;

        location / {
            proxy_pass http://web:3000;
        }

        location /api/v1/ {
            proxy_pass http://api:8000;
        }
    }
}
"""
# Debian's signed nginx package, pinned and updated by hand (PLT-012, PLT-023).
PROXY_DOCKERFILE_RUN = (
    "RUN apt-get update \\\n"
    "    && apt-get install -y --no-install-recommends nginx=1.26.3-3+deb13u12 \\\n"
    "    && rm -rf /var/lib/apt/lists/*"
)
NGINX_PATH = REPO_DIR / "deploy" / "proxy" / "nginx.conf"
# A host address on the containers' own ports; built so this file does not match.
OLD_ADDRESS = re.compile(r"(?:127\.0\.0\.1|localhost):(?:3000|8000)\b")


def _rendered(app_env: str) -> dict[str, object]:
    """The Compose file as `docker compose` renders it for one APP_ENV value."""
    result = subprocess.run(
        [
            "docker",
            "compose",
            "-f",
            "deploy/compose.yaml",
            "config",
            "--format",
            "json",
        ],
        cwd=REPO_DIR,
        env={**clean_env(), "APP_ENV": app_env},
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    loaded: dict[str, object] = yaml.safe_load(result.stdout)
    return loaded


@pytest.mark.parametrize("app_env", ["dev", "test", "demo", "production"])
def test_plt_023_only_proxy_publishes_a_port(app_env: str) -> None:
    services = _rendered(app_env)["services"]
    assert isinstance(services, dict)
    assert services["api"]["environment"]["APP_ENV"] == app_env
    published = {
        name: [(p["host_ip"], p["published"], p["target"]) for p in s["ports"]]
        for name, s in services.items()
        if s.get("ports")
    }
    assert published == {"proxy": [("127.0.0.1", "8080", 8080)]}


def test_plt_023_nginx_config_is_exactly_the_spec() -> None:
    text = NGINX_PATH.read_text(encoding="utf-8")
    assert text == NGINX_CONF
    assert "resolver" not in re.sub(r"#.*", "", text)
    targets = re.findall(r"^\s*proxy_pass\s+(\S+);", text, re.MULTILINE)
    assert sorted(targets) == ["http://api:8000", "http://web:3000"]


def test_plt_023_proxy_has_no_volumes_and_no_secrets() -> None:
    services = _compose_config()["services"]
    assert isinstance(services, dict)
    proxy = services["proxy"]
    for key in ("volumes", "secrets", "configs", "environment", "env_file"):
        assert key not in proxy, key
    dockerfile = (REPO_DIR / "deploy" / "proxy" / "Dockerfile").read_text("utf-8")
    assert PROXY_DOCKERFILE_RUN in dockerfile
    assert "COPY nginx.conf /etc/nginx/nginx.conf" in dockerfile
    assert 'ENTRYPOINT ["nginx", "-e", "stderr", "-g", "daemon off;"]' in dockerfile


def _checked_files() -> list[Path]:
    listed = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
        cwd=REPO_DIR,
        capture_output=True,
        check=True,
    ).stdout.decode("utf-8")
    files = []
    for relative in filter(None, listed.split("\0")):
        top = relative.split("/", 1)[0]
        if relative in ("README.md", "Makefile") or top in ("docs", "specs"):
            pass
        elif not relative.startswith("backend/tests/"):
            continue
        # History is not edited (product owner, 22 Dec 2026).
        if (
            relative.startswith("docs/changes/")
            or relative == "docs/plan/estimates.csv"
        ):
            continue
        if (REPO_DIR / relative).is_file():
            files.append(REPO_DIR / relative)
    return files


def test_plt_023_no_old_host_address_is_left() -> None:
    files = _checked_files()
    assert REPO_DIR / "README.md" in files
    assert Path(__file__) in files
    found = [
        f.relative_to(REPO_DIR).as_posix()
        for f in files
        if OLD_ADDRESS.search(f.read_text(encoding="utf-8", errors="replace"))
    ]
    assert found == []


def test_plt_023_old_address_pattern_matches() -> None:
    host = "127.0.0.1"
    assert OLD_ADDRESS.search(f"see http://{host}:{3000}/ now")
    assert OLD_ADDRESS.search(f"localhost:{8000}")
    assert not OLD_ADDRESS.search(f"http://{host}:8080/ and web:3000")


def _answers(port: int) -> bool:
    with socket.socket() as s:
        s.settimeout(3)
        return s.connect_ex(("127.0.0.1", port)) == 0


@pytest.mark.container
def test_plt_023_only_the_proxy_answers_on_the_host(stack_up: Path) -> None:
    # Literal URLs only (PLT-010).
    start = httpx2.get("http://127.0.0.1:8080/", timeout=30)
    assert start.status_code == 200
    assert "<h1>Collateral Value Assurance</h1>" in start.text
    api = httpx2.get("http://127.0.0.1:8080/api/v1/", timeout=30)
    # api's RFC 9457 404 (PLT-027) shows the request reached api, not web.
    assert api.status_code == 404
    assert api.headers["content-type"] == "application/problem+json"
    assert api.json()["status"] == 404
    assert "server" not in api.headers or "nginx/" not in api.headers["server"]
    assert (_answers(3000), _answers(8000)) == (False, False)
