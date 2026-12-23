"""Tests for specs/platform/spec.md: PLT-029 metrics (NFR-9, ADR-0019)."""

import re
from pathlib import Path

import httpx2
import pytest
from api_app import client, planted
from hooked_repo import BACKEND_DIR
from import_rules import outside_imports
from prometheus_client import Histogram

METRIC = "cva_http_request_duration_seconds"


def test_plt_029_metrics_are_in_the_prometheus_text_format(tmp_path: Path) -> None:
    api = client(tmp_path)
    api.get("/healthz")
    response = api.get("/metrics")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/plain; version=")
    assert (
        f'{METRIC}_count{{method="GET",route="/healthz",status="200"}} 1.0'
        in response.text
    )


def test_plt_029_unmatched_path_is_counted_without_its_path(tmp_path: Path) -> None:
    token = planted()
    api = client(tmp_path)
    api.get(f"/{token}")
    text = api.get("/metrics").text
    assert f'{METRIC}_count{{method="GET",route="unmatched",status="404"}} 1.0' in text
    assert token not in text


def test_plt_029_planted_method_is_counted_as_other(tmp_path: Path) -> None:
    token = planted()
    api = client(tmp_path)
    api.request(token, "/healthz")
    text = api.get("/metrics").text
    assert 'method="OTHER",route="/healthz",status="405"' in text
    assert token not in text


def test_plt_029_histogram_uses_the_default_buckets(tmp_path: Path) -> None:
    api = client(tmp_path)
    api.get("/healthz")
    text = api.get("/metrics").text
    bounds = re.findall(
        r'_bucket{le="([^"]+)",method="GET",route="/healthz",status="200"}', text
    )
    assert [float(b) for b in bounds] == list(Histogram.DEFAULT_BUCKETS)


def test_plt_029_prometheus_client_is_used_only_in_interfaces() -> None:
    source = BACKEND_DIR / "src" / "cva"
    users = sorted(
        path.relative_to(source).as_posix()
        for path in source.rglob("*.py")
        if "prometheus_client" in outside_imports(path)
    )
    assert users
    assert all(user.startswith("interfaces/") for user in users)


def test_plt_029_each_app_has_its_own_metrics(tmp_path: Path) -> None:
    first, second = client(tmp_path), client(tmp_path)
    first.get("/healthz")
    assert 'route="/healthz"' not in second.get("/metrics").text


@pytest.mark.container
def test_plt_029_metrics_answer_inside_the_stack_only(stack_up: Path) -> None:
    from container import compose

    code = (
        "import urllib.request; r = urllib.request.urlopen("
        "'http://api:8000/metrics', timeout=30); "
        "print(r.status); print(r.read().decode())"
    )
    inside = compose(stack_up, "exec", "-T", "api", "python", "-c", code)
    assert inside.returncode == 0, inside.stdout + inside.stderr
    assert inside.stdout.startswith("200")
    assert METRIC in inside.stdout
    # Literal URLs only (PLT-010).
    for response in (
        httpx2.get("http://127.0.0.1:8080/metrics", timeout=30),
        httpx2.get("http://127.0.0.1:8080/api/v1/metrics", timeout=30),
    ):
        assert METRIC not in response.text
        assert response.status_code != 200 or "# HELP" not in response.text
