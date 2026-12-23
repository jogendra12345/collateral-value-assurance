"""Tests for specs/platform/spec.md: PLT-021 internal networks and the egress proxy.

The egress test runs from inside the api container of the smoke stack (PLT-018).
Its probe path and query are random, made when the test runs.
"""

import json
import re
import secrets
from pathlib import Path

import pytest
from hooked_repo import REPO_DIR
from test_platform_secrets import _compose_config

ALLOWED_HOST = "generativelanguage.googleapis.com"
SQUID_CONF = """\
# PLT-021: the egress proxy (Squid, run unmodified). Only CONNECT to port 443 of a
# host in the allow-list (config/defaults/egress-allow-list.txt) is allowed.
http_port 3128
acl allow_list dstdomain "/etc/squid/allow-list.txt"
acl tls_port port 443
acl CONNECT method CONNECT
http_access allow CONNECT tls_port allow_list
http_access deny all
# No cache, and nothing about the client is passed on.
cache deny all
cache_mem 0 MB
via off
forwarded_for delete
pinger_enable off
# One line per request: never the URL path or query, headers or bodies (SEC-27).
# The health check's own connections (from localhost) are not logged.
logformat cva %{%Y-%m-%dT%H:%M:%S%z}tl %>a %>rm %>rd:%>rP %>Hs %Ss
access_log stdio:/dev/stdout cva !localhost
cache_log /dev/stderr
pid_filename none
"""
EGRESS_DOCKERFILE_RUN = (
    "RUN apt-get update \\\n"
    "    && apt-get install -y --no-install-recommends squid=6.13-2+deb13u4 \\\n"
    "    && rm -rf /var/lib/apt/lists/*"
)
LOG_LINE = re.compile(
    r"^\S+ (?P<client>\S+) (?P<method>\S+) (?P<host>[^\s:]+):(?P<port>\S+) "
    r"(?P<status>\d{3}) (?P<code>\S+)$"
)


def test_plt_021_networks_keep_every_service_internal() -> None:
    config = _compose_config()
    networks = config["networks"]
    assert isinstance(networks, dict)
    assert sorted(networks) == ["edge", "internal", "outbound"]
    assert networks["internal"]["internal"] is True
    assert not networks["outbound"].get("internal", False)
    assert not networks["edge"].get("internal", False)
    assert networks["edge"]["driver_opts"] == {
        "com.docker.network.bridge.enable_ip_masquerade": "false"
    }
    services = config["services"]
    assert isinstance(services, dict)
    joined = {name: sorted(s["networks"]) for name, s in services.items()}
    assert joined == {
        "api": ["internal"],
        "web": ["internal"],
        "egress-proxy": ["internal", "outbound"],
        "proxy": ["edge", "internal"],
        "db": ["internal"],
        "migrate": ["internal"],
    }


def test_plt_021_squid_config_is_exactly_the_spec() -> None:
    path = REPO_DIR / "deploy" / "egress-proxy" / "squid.conf"
    assert path.read_text(encoding="utf-8") == SQUID_CONF


def test_plt_021_squid_is_debians_pinned_package() -> None:
    text = (REPO_DIR / "deploy" / "egress-proxy" / "Dockerfile").read_text("utf-8")
    assert EGRESS_DOCKERFILE_RUN in text
    assert "COPY squid.conf /etc/squid/squid.conf" in text
    assert 'ENTRYPOINT ["squid", "-N", "-f", "/etc/squid/squid.conf"]' in text
    # The allow-list is configuration, never built into the image (SEC-57).
    instructions = [line for line in text.splitlines() if not line.startswith("#")]
    assert [line for line in instructions if "allow-list" in line] == []


def test_plt_021_allow_list_is_only_the_llm_host() -> None:
    path = REPO_DIR / "config" / "defaults" / "egress-allow-list.txt"
    assert path.read_text(encoding="utf-8") == ALLOWED_HOST + "\n"
    config = _compose_config()
    configs = config["configs"]
    assert isinstance(configs, dict)
    assert sorted(configs) == ["egress_allow_list"]
    assert Path(configs["egress_allow_list"]["file"]).resolve() == path.resolve()
    services = config["services"]
    assert isinstance(services, dict)
    assert services["egress-proxy"]["configs"] == [
        {"source": "egress_allow_list", "target": "/etc/squid/allow-list.txt"}
    ]
    assert [n for n, s in services.items() if "configs" in s] == ["egress-proxy"]


def test_plt_021_no_proxy_lists_every_service() -> None:
    services = _compose_config()["services"]
    assert isinstance(services, dict)
    no_proxy = services["api"]["environment"]["NO_PROXY"].split(",")
    assert no_proxy[:2] == ["localhost", "127.0.0.1"]
    assert sorted(no_proxy[2:]) == sorted(services)
    proxied = [
        n for n, s in services.items() if "HTTPS_PROXY" in s.get("environment", {})
    ]
    assert proxied == ["api"]


PROBE = """\
import json, socket, sys
out = {}
try:
    socket.create_connection(("1.1.1.1", 443), timeout=5).close()
    out["direct"] = "connected"
except OSError:
    out["direct"] = "failed"
try:
    socket.getaddrinfo("example.com", 443)
    out["dns"] = "resolved"
except OSError:
    out["dns"] = "failed"
def via(request):
    with socket.create_connection(("egress-proxy", 3128), timeout=15) as s:
        s.sendall(request.encode())
        return s.recv(4096).decode("latin-1").split("\\r\\n", 1)[0]
def tunnel(host):
    return via(f"CONNECT {host}:443 HTTP/1.1\\r\\nHost: {host}:443\\r\\n\\r\\n")
out["allowed"] = tunnel(sys.argv[1])
out["denied"] = tunnel("example.com")
path, query = sys.argv[2], sys.argv[3]
out["plain"] = via(
    f"GET http://example.com/{path}?{query} HTTP/1.1\\r\\nHost: example.com\\r\\n\\r\\n"
)
print(json.dumps(out))
"""


def _squid_log(stack_up: Path) -> list[re.Match[str]]:
    from container import compose

    logs = compose(stack_up, "logs", "--no-color", "--no-log-prefix", "egress-proxy")
    assert logs.returncode == 0, logs.stderr
    return [m for m in map(LOG_LINE.match, logs.stdout.splitlines()) if m]


@pytest.mark.container
@pytest.mark.network
def test_plt_021_api_has_no_way_out_but_the_allow_list(stack_up: Path) -> None:
    from container import compose

    path, query = "p" + secrets.token_hex(8), "q" + secrets.token_hex(8)
    args = ("python", "-c", PROBE, ALLOWED_HOST, path, query)
    result = compose(stack_up, "exec", "-T", "api", *args)
    assert result.returncode == 0, result.stdout + result.stderr
    assert json.loads(result.stdout) == {
        "direct": "failed",
        "dns": "failed",
        "allowed": "HTTP/1.1 200 Connection established",
        "denied": "HTTP/1.1 403 Forbidden",
        "plain": "HTTP/1.1 403 Forbidden",
    }
    logged = [
        (m["method"], m["host"], m["status"], m["code"]) for m in _squid_log(stack_up)
    ]
    assert ("CONNECT", ALLOWED_HOST, "200", "TCP_TUNNEL") in logged
    assert ("CONNECT", "example.com", "403", "TCP_DENIED") in logged
    assert ("GET", "example.com", "403", "TCP_DENIED") in logged
    raw = compose(stack_up, "logs", "--no-color", "egress-proxy").stdout
    # Booleans only: the log never holds the probe's path or query.
    assert (path in raw, query in raw) == (False, False)


@pytest.mark.container
def test_plt_021_no_proxy_sends_services_direct(stack_up: Path) -> None:
    from container import compose

    services = ["api", "web", "egress-proxy", "proxy", "db", "migrate"]
    hosts = ["localhost", "127.0.0.1", *services]
    code = (
        "import json, sys, urllib.request as u; print(json.dumps([u.getproxies(), "
        "{h: bool(u.proxy_bypass(h)) for h in sys.argv[1:]}]))"
    )
    args = ("python", "-c", code, *hosts, ALLOWED_HOST)
    result = compose(stack_up, "exec", "-T", "api", *args)
    assert result.returncode == 0, result.stdout + result.stderr
    proxies, bypass = json.loads(result.stdout)
    assert proxies == {"https": "http://egress-proxy:3128", "no": ",".join(hosts)}
    assert bypass == {**dict.fromkeys(hosts, True), ALLOWED_HOST: False}
    # A real request: with HTTP_PROXY also set, egress-proxy would refuse it (403),
    # so 200 shows NO_PROXY sent it direct.
    code = (
        "import urllib.request as u; "
        "print(u.urlopen('http://web:3000/', timeout=30).status)"
    )
    direct = compose(
        stack_up,
        "exec",
        "-T",
        "-e",
        "HTTP_PROXY=http://egress-proxy:3128",
        "api",
        "python",
        "-c",
        code,
    )
    assert (direct.returncode, direct.stdout.strip()) == (0, "200"), direct.stderr
    assert [m["host"] for m in _squid_log(stack_up) if m["host"] in services] == []
