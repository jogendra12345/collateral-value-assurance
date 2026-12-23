"""Tests for specs/platform/spec.md: PLT-015 dependency scans (pip-audit, OSV-Scanner).

The known-vulnerable pin is locked in a temporary project, never installed.
"""

import hashlib
import shutil
import subprocess
import tomllib
from pathlib import Path
from typing import Any

import osv_release
import pytest
import security_gate
from hooked_repo import BACKEND_DIR, REPO_DIR
from test_platform_ci import _uses, _workflow, download_timeout, download_urls
from test_platform_sast import _except_all, _gate, _probe_root

# Each locked project gets a pin with published advisories, so a test sees both
# locks scanned: jinja2 2.10 in backend/, requests 2.19.1 in .github/semgrep/,
# mistune 0.8.4 in synthetic/.
SEMGREP_DIR = REPO_DIR / ".github" / "semgrep"
PROBE_PINS = {
    "backend": "jinja2==2.10",
    ".github/semgrep": "requests==2.19.1",
    "synthetic": "mistune==0.8.4",
}
# The npm lock gets lodash 4.17.15, which has published advisories; it is a
# hand-written lock file, never installed.
NPM_PROBE_LOCK = """{
  "name": "probe",
  "version": "0.0.0",
  "lockfileVersion": 3,
  "requires": true,
  "packages": {
    "": {"name": "probe", "version": "0.0.0", "dependencies": {"lodash": "4.17.15"}},
    "node_modules/lodash": {
      "version": "4.17.15",
      "resolved": "https://registry.npmjs.org/lodash/-/lodash-4.17.15.tgz"
    }
  }
}
"""
LOCKFILES = [
    "backend/uv.lock",
    ".github/semgrep/uv.lock",
    "synthetic/uv.lock",
    "frontend/package-lock.json",
]


def _probe_project(pin: str) -> str:
    return (
        '[project]\nname = "probe"\nversion = "0"\nrequires-python = "==3.12.*"\n'
        f'dependencies = ["{pin}"]\n\n[tool.uv]\npackage = false\n'
    )


def _osv_script() -> str:
    """The job's download step, built from the test helper's file name and URL."""
    name = osv_release.release_file_for("Linux", "x86_64")
    return "\n".join(
        [
            "set -euo pipefail",
            'cd "$RUNNER_TEMP"',
            "curl --fail --location --proto '=https' --proto-redir '=https' "
            + f"--output {name} {osv_release.RELEASE_URL}{name}",
            f"grep ' {name}$' "
            + '"$GITHUB_WORKSPACE/.github/osv-scanner/osv-scanner_SHA256SUMS" '
            + "| sha256sum --check --strict -",
            f"chmod +x {name}",
            "",
        ]
    )


DEPENDENCY_SCAN_JOB = {
    "name": "dependency-scan",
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
        {
            "name": "Cache uv",
            "uses": _uses("actions/cache"),
            "with": {
                "path": "${{ runner.temp }}/uv-cache",
                "key": "dependency-scan-${{ runner.os }}-"
                "${{ hashFiles('backend/uv.lock', '.github/semgrep/uv.lock') }}",
            },
        },
        {"name": "Install locked dependencies", "run": "uv sync --locked"},
        {
            "name": "Download OSV-Scanner and check its checksum",
            "shell": "bash",
            "run": _osv_script(),
        },
        {"name": "pip-audit", "run": "uv run python tools/security_gate.py pip-audit"},
        {
            "name": "OSV-Scanner",
            "run": "uv run python tools/security_gate.py osv-scanner "
            '--program "$RUNNER_TEMP/osv-scanner_linux_amd64"',
        },
    ],
}


@pytest.fixture(scope="module")
def _vulnerable_root(tmp_path_factory: pytest.TempPathFactory) -> Path:
    root = _probe_root(tmp_path_factory.mktemp("vulnerable"), {})
    for project, pin in PROBE_PINS.items():
        (root / project).mkdir(parents=True, exist_ok=True)
        (root / project / "pyproject.toml").write_text(
            _probe_project(pin), encoding="utf-8"
        )
        result = subprocess.run(
            ["uv", "lock", "--quiet"],
            cwd=root / project,
            capture_output=True,
            text=True,
            check=False,
        )
        assert result.returncode == 0, result.stderr
    (root / "frontend" / "package-lock.json").write_text(
        NPM_PROBE_LOCK, encoding="utf-8"
    )
    return root


@pytest.fixture
def vulnerable_root(_vulnerable_root: Path, online: None) -> Path:
    """A temporary root whose three locks hold PROBE_PINS, with no exceptions."""
    (_vulnerable_root / "config" / "security-exceptions.yaml").write_text(
        "exceptions: []\n", encoding="utf-8"
    )
    return _vulnerable_root


# --- configuration -----------------------------------------------------------


def test_plt_015_pip_audit_is_pinned_to_one_exact_version() -> None:
    pyproject = tomllib.loads((BACKEND_DIR / "pyproject.toml").read_text("utf-8"))
    dev = pyproject["dependency-groups"]["dev"]
    assert [r for r in dev if r.startswith("pip-audit")] == ["pip-audit==2.10.1"]


def test_plt_015_commands_match_the_spec() -> None:
    assert security_gate.EXPORT_ARGS == (
        "export",
        "--locked",
        "--all-groups",
        "--no-emit-project",
        "--format",
        "requirements-txt",
    )
    assert security_gate.PIP_AUDIT_ARGS == (
        "--require-hashes",
        "--disable-pip",
        "--strict",
        "-f",
        "json",
    )
    assert security_gate.OSV_ARGS == osv_release.COMMAND


def test_plt_015_checksums_file_is_the_published_one() -> None:
    data = osv_release.CHECKSUMS.read_bytes()
    assert hashlib.sha256(data).hexdigest() == osv_release.CHECKSUMS_SHA256
    assert osv_release.pinned_sha256(osv_release.LINUX_FILE)
    assert osv_release.pinned_sha256(osv_release.WINDOWS_FILE)


def test_plt_015_download_has_a_timeout_before_any_request() -> None:
    assert download_timeout(Path(osv_release.__file__)) == 120


def test_plt_015_download_urls_are_the_release_files() -> None:
    assert download_urls(Path(osv_release.__file__)) == {
        osv_release.RELEASE_URL + osv_release.LINUX_FILE,
        osv_release.RELEASE_URL + osv_release.WINDOWS_FILE,
    }
    assert osv_release.release_file_for("Windows", "AMD64") == osv_release.WINDOWS_FILE
    with pytest.raises(RuntimeError):
        osv_release.release_file_for("Darwin", "arm64")


def test_plt_015_tampered_download_is_refused(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="does not match"):
        osv_release.install(b"not the release", osv_release.LINUX_FILE, tmp_path)
    assert list(tmp_path.iterdir()) == []


def test_plt_015_dependency_scan_job_matches_the_spec() -> None:
    assert _workflow()["jobs"]["dependency-scan"] == DEPENDENCY_SCAN_JOB


def test_plt_015_job_checks_the_checksum_before_it_runs() -> None:
    lines = _workflow()["jobs"]["dependency-scan"]["steps"][4]["run"].splitlines()
    order = ["curl ", "grep ", "chmod "]
    starts = [
        next(i for i, line in enumerate(lines) if line.startswith(o)) for o in order
    ]
    assert starts == sorted(starts)


# --- pip-audit and OSV-Scanner JSON ------------------------------------------


def test_plt_015_pip_audit_findings_are_per_advisory_and_deduplicated() -> None:
    vuln = {"id": "PYSEC-1", "aliases": ["CVE-1"]}
    data = {
        "dependencies": [
            {"name": "Jinja2", "version": "2.10", "vulns": [vuln, vuln]},
            {"name": "markupsafe", "version": "3.0.4", "vulns": []},
        ],
        "fixes": [],
    }
    [finding] = security_gate.pip_audit_findings(data)
    assert (finding.id, finding.aliases, finding.package, finding.location) == (
        "PYSEC-1",
        ("CVE-1",),
        "jinja2",
        "jinja2==2.10",
    )
    assert finding.blocking


def test_plt_015_osv_findings_are_per_advisory() -> None:
    data = {
        "results": [
            {
                "packages": [
                    {
                        "package": {"name": "Jinja2", "version": "2.10"},
                        "vulnerabilities": [{"id": "GHSA-1", "aliases": ["CVE-1"]}],
                    }
                ]
            }
        ]
    }
    [finding] = security_gate.osv_findings(data)
    assert (finding.id, finding.package, finding.blocking) == ("GHSA-1", "jinja2", True)


def test_plt_015_osv_no_results_is_clean() -> None:
    assert security_gate.osv_findings({"results": []}) == []


@pytest.mark.parametrize(
    "data",
    [
        {"dependencies": [{"name": "x", "skip_reason": "not on PyPI"}]},
        {"dependencies": [{"name": "x", "version": "1", "vulns": [{"id": 1}]}]},
        {"fixes": []},
        [],
    ],
    ids=["skipped-package", "vuln-shape", "no-dependencies", "not-a-mapping"],
)
def test_plt_015_bad_pip_audit_output_fails(data: Any) -> None:
    with pytest.raises(security_gate.GateError):
        security_gate.pip_audit_findings(data)


@pytest.mark.parametrize(
    "data",
    [{"results": [{"packages": [{"package": {}}]}]}, {}, []],
    ids=["package-shape", "no-results", "not-a-mapping"],
)
def test_plt_015_bad_osv_output_fails(data: Any) -> None:
    with pytest.raises(security_gate.GateError):
        security_gate.osv_findings(data)


@pytest.mark.parametrize(
    ("scanner", "code", "stdout"),
    [
        ("osv-scanner", 128, "{}"),
        ("pip-audit", 2, "{}"),
        ("bandit", 0, "not json"),
        ("semgrep", 0, ""),
    ],
)
def test_plt_015_unexpected_exit_code_or_output_fails(
    scanner: str, code: int, stdout: str
) -> None:
    with pytest.raises(security_gate.GateError):
        security_gate.read_output(scanner, code, stdout)


# --- the gates ---------------------------------------------------------------


@pytest.mark.network
def test_plt_015_pip_audit_gate_catches_a_vulnerable_pin(
    vulnerable_root: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    args = ("--root", str(vulnerable_root), "pip-audit")
    code, output = _gate(capsys, *args)
    assert code == 1, output
    assert "blocking: pip-audit " in output
    assert " jinja2==2.10" in output
    assert " requests==2.19.1" in output
    assert " mistune==0.8.4" in output
    _except_all(vulnerable_root, output)
    code, output = _gate(capsys, *args)
    assert code == 0, output


@pytest.mark.network
def test_plt_015_osv_scanner_gate_catches_a_vulnerable_pin(
    vulnerable_root: Path, osv_program: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    args = (
        "--root",
        str(vulnerable_root),
        "osv-scanner",
        "--program",
        str(osv_program),
    )
    code, output = _gate(capsys, *args)
    assert code == 1, output
    assert "blocking: osv-scanner " in output
    assert " jinja2==2.10" in output
    assert " requests==2.19.1" in output
    assert " mistune==0.8.4" in output
    assert " lodash==4.17.15" in output
    _except_all(vulnerable_root, output)
    code, output = _gate(capsys, *args)
    assert code == 0, output


@pytest.mark.network
def test_plt_015_missing_npm_lock_fails_the_osv_scanner_gate(
    vulnerable_root: Path, osv_program: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    lock = vulnerable_root / "frontend" / "package-lock.json"
    lock.unlink()
    try:
        args = ("--root", str(vulnerable_root), "osv-scanner")
        code, output = _gate(capsys, *args, "--program", str(osv_program))
    finally:
        lock.write_text(NPM_PROBE_LOCK, encoding="utf-8")
    assert code != 0, output
    assert "blocking: osv-scanner " not in output
    # OSV-Scanner exits with 127 when a lockfile it was given does not exist.
    assert "osv-scanner exited with code 127" in output


@pytest.mark.network
def test_plt_015_pip_audit_gate_passes_on_the_current_lock(
    online: None, capsys: pytest.CaptureFixture[str]
) -> None:
    code, output = _gate(capsys, "pip-audit")
    assert code == 0, output


@pytest.mark.network
def test_plt_015_osv_scanner_gate_passes_on_the_current_lock(
    osv_program: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code, output = _gate(capsys, "osv-scanner", "--program", str(osv_program))
    assert code == 0, output


def test_plt_015_scans_exactly_the_locks() -> None:
    """pip-audit reads the three uv.lock files; OSV-Scanner also the npm lock."""
    assert security_gate.LOCKED_PROJECTS == (
        "backend",
        ".github/semgrep",
        "synthetic",
    )
    lockfiles = [
        security_gate.OSV_ARGS[i + 1]
        for i, arg in enumerate(security_gate.OSV_ARGS)
        if arg == "--lockfile"
    ]
    assert lockfiles == LOCKFILES
    assert lockfiles[:3] == [f"{p}/uv.lock" for p in security_gate.LOCKED_PROJECTS]


def test_plt_015_missing_semgrep_lock_fails_the_pip_audit_gate(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _probe_root(tmp_path, {})
    for name in ("pyproject.toml", "uv.lock", ".python-version"):
        shutil.copy(BACKEND_DIR / name, root / "backend" / name)
    semgrep = root / ".github" / "semgrep"
    semgrep.mkdir(parents=True)
    for name in ("pyproject.toml", ".python-version"):
        shutil.copy(SEMGREP_DIR / name, semgrep / name)
    code, output = _gate(capsys, "--root", str(root), "pip-audit")
    assert code == 1, output
    assert "uv export of .github/semgrep exited with code" in output


def test_plt_015_osv_program_must_be_absolute(
    capsys: pytest.CaptureFixture[str],
) -> None:
    code, output = _gate(capsys, "osv-scanner", "--program", "osv-scanner")
    assert code == 1
    assert "absolute" in output
