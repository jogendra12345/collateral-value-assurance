"""Tests for specs/platform/spec.md: PLT-020 image scan and SBOM (Trivy).

Probe images are built from temporary folders; the fake secret and the known-
vulnerable package metadata are written only there, when the test runs.
"""

import datetime as dt
import json
import re
from pathlib import Path
from typing import Any

import pytest
import security_gate
import trivy_release
from hooked_repo import BACKEND_DIR, REPO_DIR
from test_platform_ci import _uses, _workflow, download_timeout, download_urls
from test_platform_sast import _exceptions, _gate, _probe_root

# A Python package's installed metadata is enough for Trivy to report it; jinja2
# 2.10 has published advisories with fixed versions.
PROBE_METADATA = "Metadata-Version: 2.1\nName: Jinja2\nVersion: 2.10\n"
PROBE_IMAGE = "cva/trivy-probe:local"
# The frontend's pinned run base (PLT-018), so the probe needs no other image.
PROBE_BASE = (
    "gcr.io/distroless/cc-debian13:nonroot@sha256:"
    "147226966a55b5d45e282d5c504872f2b0abcc2ef2a3a7eba44f8e175f872bdd"
)


def _fake_token() -> str:
    """A GitHub token shape built at run time, so no file holds one."""
    return "gh" + "p_" + "A1b2C3d4E5f6G7h8I9j0" + "K1l2M3n4O5p6Q7r8S9t0"[:16]


def _trivy_script() -> str:
    name = trivy_release.release_file_for("Linux", "x86_64")
    return "\n".join(
        [
            "set -euo pipefail",
            'cd "$RUNNER_TEMP"',
            "curl --fail --location --proto '=https' --proto-redir '=https' "
            + f"--output {name} {trivy_release.RELEASE_URL}{name}",
            f"grep ' {name}$' "
            + f'"$GITHUB_WORKSPACE/.github/trivy/{trivy_release.CHECKSUMS.name}" '
            + "| sha256sum --check --strict -",
            f"tar -xzf {name} trivy",
            "",
        ]
    )


GATE = "uv run python tools/security_gate.py"
TRIVY = '--program "$RUNNER_TEMP/trivy" --cache-dir "$RUNNER_TEMP/trivy-cache"'
# Every image the Compose file builds (PLT-020, PLT-021, PLT-023).
IMAGES = (
    "cva/api:local",
    "cva/web:local",
    "cva/egress-proxy:local",
    "cva/proxy:local",
    "cva/db:local",
)
IMAGE_ARGS = " ".join(f"--image {image}" for image in IMAGES)
IMAGES_JOB = {
    "name": "images",
    "runs-on": "ubuntu-latest",
    "timeout-minutes": 30,
    "defaults": {"run": {"working-directory": "backend"}},
    "steps": [
        {"name": "Check out the repository", "uses": _uses("actions/checkout")},
        {
            "name": "Install uv",
            "uses": _uses("astral-sh/setup-uv"),
            "with": {
                "version": "0.13.15",
                "enable-cache": False,
                "cache-local-path": "${{ runner.temp }}/uv-cache",
            },
        },
        {"name": "Install locked dependencies", "run": "uv sync --locked"},
        {
            "name": "Download Trivy and check its checksum",
            "shell": "bash",
            "run": _trivy_script(),
        },
        {
            "name": "Build the images",
            "run": "docker compose -f ../deploy/compose.yaml build",
        },
        {
            "name": "Trivy",
            "run": f"{GATE} trivy {TRIVY} {IMAGE_ARGS}",
        },
        {
            "name": "SBOM",
            "run": f'{GATE} sbom {TRIVY} --output "$RUNNER_TEMP/sbom" {IMAGE_ARGS}',
        },
        {
            "name": "Upload the SBOMs",
            "uses": _uses("actions/upload-artifact"),
            "with": {"name": "sbom", "path": "${{ runner.temp }}/sbom/"},
        },
    ],
}


def test_plt_020_images_job_matches_the_spec() -> None:
    assert _workflow()["jobs"]["images"] == IMAGES_JOB


def test_plt_020_every_compose_image_is_scanned() -> None:
    import stack
    from test_platform_secrets import _compose_config

    services = _compose_config()["services"]
    assert isinstance(services, dict)
    assert {s["image"] for s in services.values()} == set(IMAGES)
    assert sorted(stack.IMAGES) == sorted(IMAGES)


def test_plt_020_no_trivy_action_or_image_anywhere() -> None:
    banned = ("aquasecurity/trivy-action", "aquasecurity/setup-trivy", "aquasec/trivy")
    for path in sorted(REPO_DIR.glob(".github/**/*.y*ml")) + [
        REPO_DIR / "deploy" / "compose.yaml",
        REPO_DIR / "backend" / "Dockerfile",
        REPO_DIR / "frontend" / "Dockerfile",
        REPO_DIR / "Makefile",
    ]:
        text = path.read_text(encoding="utf-8")
        assert not [b for b in banned if b in text], path


def test_plt_020_trivy_release_is_pinned() -> None:
    assert trivy_release.VERSION == "0.77.0"
    assert trivy_release.RELEASE_URL == (
        "https://github.com/aquasecurity/trivy/releases/download/v0.77.0/"
    )
    assert trivy_release.CHECKSUMS == (
        REPO_DIR / ".github" / "trivy" / "trivy_0.77.0_checksums.txt"
    )
    assert trivy_release.release_file_for("Linux", "x86_64") == (
        "trivy_0.77.0_Linux-64bit.tar.gz"
    )
    assert trivy_release.release_file_for("Windows", "AMD64") == (
        "trivy_0.77.0_windows-64bit.zip"
    )
    assert dt.date(2026, 12, 1) + dt.timedelta(days=7) <= dt.date(2026, 12, 22)


def test_plt_020_download_urls_and_timeout() -> None:
    path = BACKEND_DIR / "tools" / "trivy_release.py"
    assert download_urls(path) == {
        trivy_release.RELEASE_URL + trivy_release.LINUX_FILE,
        trivy_release.RELEASE_URL + trivy_release.WINDOWS_FILE,
    }
    assert download_timeout(path) == 120


def test_plt_020_tampered_download_is_refused(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="SHA-256"):
        trivy_release.install(b"tampered", trivy_release.LINUX_FILE, tmp_path)
    assert list(tmp_path.iterdir()) == []


def test_plt_020_checksums_file_is_the_published_one() -> None:
    import hashlib

    data = trivy_release.CHECKSUMS.read_bytes()
    assert hashlib.sha256(data).hexdigest() == trivy_release.CHECKSUMS_SHA256


def _vuln(severity: str, fixed: str) -> dict[str, Any]:
    return {
        "VulnerabilityID": "CVE-2099-0001",
        "PkgName": "Probe_Pkg",
        "InstalledVersion": "1.0",
        "FixedVersion": fixed,
        "Severity": severity,
    }


def _report(
    vulns: list[dict[str, Any]], secrets: list[dict[str, Any]]
) -> dict[str, Any]:
    return {
        "ArtifactName": "cva/probe:local",
        "Results": [
            {"Target": "debian", "Class": "os-pkgs", "Vulnerabilities": vulns},
            {"Target": "/app/key.txt", "Class": "secret", "Secrets": secrets},
        ],
    }


@pytest.mark.parametrize(
    ("severity", "fixed", "blocking"),
    [
        ("CRITICAL", "1.1", True),
        ("HIGH", "1.1", True),
        ("HIGH", "", False),
        ("CRITICAL", "", False),
        ("MEDIUM", "1.1", False),
        ("LOW", "1.1", False),
        ("UNKNOWN", "1.1", True),
        ("UNKNOWN", "", False),
        ("NEW", "", False),
        ("NEW", "1.1", True),
        ("MEDIUM", "", False),
        ("high", "1.1", True),
    ],
    ids=[
        "critical-fixed",
        "high-fixed",
        "high-unfixed",
        "critical-unfixed",
        "medium",
        "low",
        "trivy-unknown",
        "trivy-unknown-unfixed",
        "new-severity-unfixed",
        "new-severity-fixed",
        "medium-unfixed",
        "lower-case",
    ],
)
def test_plt_020_severity_and_fix_decide_blocking(
    severity: str, fixed: str, blocking: bool
) -> None:
    [finding] = security_gate.trivy_findings([_report([_vuln(severity, fixed)], [])])
    assert finding.blocking is blocking
    assert finding.id == "CVE-2099-0001"
    assert finding.package == "probe-pkg"
    assert finding.location == "cva/probe:local probe-pkg==1.0"


def test_plt_020_secret_always_blocks() -> None:
    secret = {"RuleID": "github-pat", "StartLine": 3}
    [finding] = security_gate.trivy_findings([_report([], [secret])])
    assert finding.blocking is True
    assert (finding.id, finding.path) == ("github-pat", "/app/key.txt")
    assert finding.location == "cva/probe:local /app/key.txt:3"


def test_plt_020_unfixed_findings_are_counted_not_hidden() -> None:
    data = [_report([_vuln("HIGH", ""), _vuln("CRITICAL", "")], [])]
    findings = security_gate.trivy_findings(data)
    blocking, _, _ = security_gate.split(findings, [])
    lines = security_gate.report(
        "trivy", blocking, [], [], [f for f in findings if not f.blocking]
    )
    assert blocking == []
    assert lines[-1] == "trivy: 0 blocking, 0 excepted, 2 not blocking"


@pytest.mark.parametrize(
    "data",
    [[{"Results": "x"}], [{"ArtifactName": "a", "Results": [{"Class": "secret"}]}], {}],
    ids=["results-shape", "secret-shape", "not-a-list"],
)
def test_plt_020_bad_trivy_output_fails(data: object) -> None:
    with pytest.raises(security_gate.GateError):
        security_gate.trivy_findings(data)


TRIVY_LINE = re.compile(r"^blocking: trivy (\S+) \S+ (\S+)$", re.MULTILINE)


def _except_trivy(root: Path, output: str) -> None:
    """One exception per blocking Trivy finding: its package or its file path."""
    expires = dt.datetime.now(dt.UTC).date() + dt.timedelta(days=30)
    entries = [
        {
            "scanner": "trivy",
            "id": finding_id,
            "scope": where.split("==")[0] if "==" in where else where.rsplit(":", 1)[0],
            "owner": "JG",
            "reason": "Probe for the PLT-020 tests.",
            "expires": expires,
        }
        for finding_id, where in set(TRIVY_LINE.findall(output))
    ]
    _exceptions(root, entries)


def _probe_dir(tmp_path: Path) -> Path:
    folder = tmp_path / "probe"
    meta = folder / "usr/lib/python3/site-packages/Jinja2-2.10.dist-info"
    meta.mkdir(parents=True)
    (meta / "METADATA").write_text(PROBE_METADATA, encoding="utf-8")
    (folder / "app").mkdir()
    (folder / "app" / "key.txt").write_text(
        f"token = {_fake_token()}\n", encoding="utf-8"
    )
    (folder / "Dockerfile").write_text(
        f"FROM {PROBE_BASE}\nCOPY usr /usr\nCOPY app /app\n", encoding="utf-8"
    )
    return folder


@pytest.mark.network
@pytest.mark.container
def test_plt_016_plt_020_gate_catches_a_vulnerable_package_and_a_secret(
    tmp_path: Path, trivy_program: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    from container import docker

    folder = _probe_dir(tmp_path)
    built = docker(folder, "build", "--quiet", "--tag", PROBE_IMAGE, ".")
    assert built.returncode == 0, built.stderr
    root = _probe_root(tmp_path / "root", {})
    args = (
        "--root",
        str(root),
        "trivy",
        "--program",
        str(trivy_program),
        "--cache-dir",
        str(trivy_program.parent / "cache"),
        "--image",
        PROBE_IMAGE,
    )
    code, output = _gate(capsys, *args)
    assert code == 1, output
    assert f"blocking: trivy github-pat {PROBE_IMAGE} /app/key.txt:1" in output
    vulnerable = rf"^blocking: trivy \S+ {re.escape(PROBE_IMAGE)} jinja2==2\.10$"
    assert re.search(vulnerable, output, re.MULTILINE), output
    _except_trivy(root, output)
    code, output = _gate(capsys, *args)
    assert code == 0, output


@pytest.mark.network
@pytest.mark.container
def test_plt_016_plt_020_real_images_pass_and_get_an_sbom(
    built_images: list[str],
    trivy_program: Path,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    cache = str(trivy_program.parent / "cache")
    images = [arg for image in built_images for arg in ("--image", image)]
    common = ("--program", str(trivy_program), "--cache-dir", cache)
    code, output = _gate(capsys, "trivy", *common, *images)
    assert code == 0, output
    assert [line for line in output.splitlines() if line.startswith("blocking:")] == []
    code, output = _gate(capsys, "sbom", *common, "--output", str(tmp_path), *images)
    assert code == 0, output
    for image in built_images:
        sbom = json.loads(
            (tmp_path / security_gate.sbom_file(image)).read_text(encoding="utf-8")
        )
        assert sbom["bomFormat"] == "CycloneDX"
        assert sbom["components"], image


def _entry(finding_id: str, scope: str) -> security_gate.Entry:
    return security_gate.Entry(
        scanner="trivy",
        id=finding_id,
        scope=scope,
        owner="JG",
        reason="Probe for the PLT-020 tests.",
        expires=dt.date(2027, 1, 1),
    )


def test_plt_020_exception_scope_is_package_or_image_path() -> None:
    vulnerable = _report([_vuln("HIGH", "1.1")], [])
    secret = _report([], [{"RuleID": "github-pat", "StartLine": 3}])
    [vuln_finding] = security_gate.trivy_findings([vulnerable])
    [secret_finding] = security_gate.trivy_findings([secret])
    assert security_gate.covers(_entry("CVE-2099-0001", "probe.pkg"), vuln_finding)
    assert not security_gate.covers(_entry("CVE-2099-0001", "other"), vuln_finding)
    assert security_gate.covers(_entry("github-pat", "/app/key.txt"), secret_finding)
    # An image path is compared exactly, never normalised like a package name.
    assert not security_gate.covers(
        _entry("github-pat", "/app/key-txt"), secret_finding
    )
    assert not security_gate.covers(
        _entry("github-pat", "/APP/key.txt"), secret_finding
    )
