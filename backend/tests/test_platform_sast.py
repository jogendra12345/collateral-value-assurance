"""Tests for specs/platform/spec.md: PLT-014 static analysis (Bandit, Semgrep CE).

Known-bad code is written only to temporary copies; it exists here as strings.
"""

import datetime as dt
import re
import shutil
import subprocess
import tomllib
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
import security_gate
import yaml
from hooked_repo import BACKEND_DIR, REPO_DIR, git
from test_platform_ci import _uses, _workflow

SEMGREP_DIR = REPO_DIR / ".github" / "semgrep"
RULES_COMMIT = "42b26ef1bb1f6335270e25cc27133deb16edd416"
SHELL_TRUE = (
    "import subprocess\n\n\ndef run(cmd: str) -> None:\n"
    "    subprocess.run(cmd, shell=True, check=True)\n"
)
EVAL_TEXT = "def run(text: str) -> object:\n    return eval(text)\n"
# Frontend probes: `eval-detected` is in the javascript/ rules (WARNING) and
# `useless-ternary` in the typescript/ rules (ERROR), so each folder is shown used.
TS_EVAL_TEXT = "export function run(text: string): unknown {\n  return eval(text);\n}\n"
TS_TERNARY_TEXT = "export function pick(a: boolean): number {\n  return a ? 1 : 1;\n}\n"
RULE_FOLDERS = ("python", "javascript", "typescript")
BLOCKING_LINE = re.compile(r"^blocking: (\S+) (\S+) (\S+)$", re.MULTILINE)
SAST_JOB = {
    "name": "sast",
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
                "key": "sast-${{ runner.os }}-${{ hashFiles('backend/uv.lock', "
                "'.github/semgrep/uv.lock') }}",
            },
        },
        {"name": "Install locked dependencies", "run": "uv sync --locked"},
        {
            "name": "Install Semgrep from its own lock",
            "run": "uv sync --locked --project ../.github/semgrep",
        },
        {
            "name": "Fetch the pinned Semgrep rules",
            "run": "uv run python tools/security_gate.py fetch-semgrep-rules "
            '"$RUNNER_TEMP/semgrep-rules"',
        },
        {"name": "Bandit", "run": "uv run python tools/security_gate.py bandit"},
        {
            "name": "Semgrep",
            "run": "uv run python tools/security_gate.py semgrep "
            '--rules "$RUNNER_TEMP/semgrep-rules"',
        },
    ],
}


def _probe_root(tmp_path: Path, files: dict[str, str]) -> Path:
    """A temporary root with the scanned folders, no exceptions and `files`."""
    for folder in ("src", "tests", "tools"):
        (tmp_path / "backend" / folder).mkdir(parents=True)
    for folder in ("src", "tests"):
        (tmp_path / "synthetic" / folder).mkdir(parents=True)
    (tmp_path / "frontend").mkdir()
    (tmp_path / "config" / "defaults").mkdir(parents=True)
    (tmp_path / "config" / "defaults" / "security-gate.yaml").write_text(
        "exception_max_days_ahead: 90\n", encoding="utf-8"
    )
    _exceptions(tmp_path, [])
    for relative, text in files.items():
        (tmp_path / relative).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / relative).write_text(text, encoding="utf-8")
    return tmp_path


def _exceptions(root: Path, entries: list[dict[str, Any]]) -> None:
    (root / "config" / "security-exceptions.yaml").write_text(
        yaml.safe_dump({"exceptions": entries}), encoding="utf-8"
    )


def _except_all(root: Path, output: str) -> None:
    """One exception for every blocking finding the gate printed."""
    expires = dt.datetime.now(dt.UTC).date() + dt.timedelta(days=30)
    entries = [
        {
            "scanner": scanner,
            "id": finding_id,
            "scope": _scope(location),
            "owner": "JG",
            "reason": "Probe for the PLT-014 tests.",
            "expires": expires,
        }
        for scanner, finding_id, location in set(BLOCKING_LINE.findall(output))
    ]
    _exceptions(root, entries)


def _scope(location: str) -> str:
    """The package name of `name==version`, or the path of `path:line`."""
    if "==" in location:
        return location.split("==")[0]
    return location.rsplit(":", 1)[0]


def _gate(capsys: pytest.CaptureFixture[str], *args: str) -> tuple[int, str]:
    code = security_gate.main(list(args))
    return code, capsys.readouterr().out


# --- configuration ----------------------------------------------------------


def test_plt_014_bandit_is_pinned_to_one_exact_version() -> None:
    pyproject = tomllib.loads((BACKEND_DIR / "pyproject.toml").read_text("utf-8"))
    dev = pyproject["dependency-groups"]["dev"]
    assert [r for r in dev if r.startswith("bandit")] == ["bandit==1.9.4"]


def test_plt_014_bandit_command_matches_the_spec() -> None:
    assert security_gate.BANDIT_ARGS == (
        "-r",
        "src",
        "tests",
        "tools",
        "../synthetic/src",
        "../synthetic/tests",
        "--severity-level",
        "high",
        "-f",
        "json",
        "-q",
    )


def test_plt_014_semgrep_has_its_own_locked_project() -> None:
    pyproject = tomllib.loads((SEMGREP_DIR / "pyproject.toml").read_text("utf-8"))
    assert pyproject["project"]["dependencies"] == ["semgrep==1.189.0"]
    assert pyproject["project"]["requires-python"] == "==3.12.*"
    assert pyproject["tool"]["uv"] == {"package": False}
    assert (SEMGREP_DIR / ".python-version").read_text("utf-8") == (
        BACKEND_DIR / ".python-version"
    ).read_text("utf-8")
    result = subprocess.run(
        ["uv", "lock", "--check", "--project", str(SEMGREP_DIR)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr


def test_plt_014_semgrep_command_and_rules_commit_match_the_spec() -> None:
    assert (
        security_gate.SEMGREP_RULES_REPO == "https://github.com/semgrep/semgrep-rules"
    )
    assert security_gate.SEMGREP_RULES_COMMIT == RULES_COMMIT
    assert security_gate.SEMGREP_ARGS == (
        "--metrics=off",
        "--json",
        "backend/src",
        "backend/tests",
        "backend/tools",
        "synthetic/src",
        "synthetic/tests",
        "frontend",
    )
    assert security_gate.SEMGREP_RULE_FOLDERS == RULE_FOLDERS
    assert security_gate.SEMGREP_NOT_BLOCKING == {"INFO", "LOW"}


def test_plt_014_semgrep_runs_without_version_check_or_outer_venv(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The environment of the call that runs Semgrep, not only the helper's."""
    calls: list[tuple[list[str], dict[str, Any]]] = []

    def fake_run(command: list[str], **options: Any) -> SimpleNamespace:
        calls.append((command, options))
        return SimpleNamespace(returncode=0, stdout='{"results": [], "errors": []}')

    monkeypatch.setenv("VIRTUAL_ENV", str(BACKEND_DIR / ".venv"))
    monkeypatch.setattr(security_gate.subprocess, "run", fake_run)
    for folder in RULE_FOLDERS:
        (tmp_path / folder).mkdir()
    security_gate.run_semgrep(REPO_DIR, tmp_path)
    [(command, options)] = calls
    assert command[0] == "uv" and "semgrep" in command
    configs = [command[i + 1] for i, arg in enumerate(command) if arg == "--config"]
    assert configs == [str(tmp_path / folder) for folder in RULE_FOLDERS]
    assert options["env"]["SEMGREP_ENABLE_VERSION_CHECK"] == "0"
    assert "VIRTUAL_ENV" not in options["env"]


def test_plt_014_semgrepignore_holds_only_comments() -> None:
    lines = (REPO_DIR / ".semgrepignore").read_text(encoding="utf-8").splitlines()
    assert lines
    assert all(line.startswith("#") for line in lines)
    assert any("tests/" in line for line in lines)


def test_plt_014_sast_job_matches_the_spec() -> None:
    assert _workflow()["jobs"]["sast"] == SAST_JOB


# --- Semgrep JSON ----------------------------------------------------------------


def _semgrep_result(severity: str) -> dict[str, Any]:
    return {
        "check_id": "python.lang.probe.probe-rule",
        "path": "backend\\src\\cva\\probe.py",
        "start": {"line": 2},
        "extra": {"severity": severity},
    }


@pytest.mark.parametrize(
    ("severity", "blocking"),
    [
        ("INFO", False),
        ("LOW", False),
        ("WARNING", True),
        ("ERROR", True),
        ("MEDIUM", True),
        ("HIGH", True),
        ("CRITICAL", True),
        ("NEW", True),
        ("warning", True),
        ("info", False),
        ("low", False),
    ],
    ids=[
        "info",
        "low",
        "warning",
        "error",
        "medium",
        "high",
        "critical",
        "unknown-fails-closed",
        "lower-warning",
        "lower-info",
        "lower-low",
    ],
)
def test_plt_014_semgrep_severity_decides_blocking(
    severity: str, blocking: bool
) -> None:
    data = {"results": [_semgrep_result(severity)], "errors": []}
    [finding] = security_gate.semgrep_findings(data)
    assert finding.blocking is blocking
    assert finding.id == "probe-rule"
    assert finding.path == "backend/src/cva/probe.py"


def test_plt_014_info_result_alone_passes() -> None:
    data = {"results": [_semgrep_result("INFO")], "errors": []}
    blocking, _, _ = security_gate.split(security_gate.semgrep_findings(data), [])
    assert blocking == []


@pytest.mark.parametrize(
    "data",
    [
        {"results": [], "errors": [{"type": "Rule parse error"}]},
        {"results": []},
        {"results": [{"check_id": "x"}], "errors": []},
        [],
    ],
    ids=["semgrep-error", "no-errors-key", "result-shape", "not-a-mapping"],
)
def test_plt_014_semgrep_errors_or_bad_output_fail(data: object) -> None:
    with pytest.raises(security_gate.GateError):
        security_gate.semgrep_findings(data)


# --- Bandit JSON -------------------------------------------------------------------


def test_plt_014_bandit_findings_keep_only_high() -> None:
    data = {
        "results": [
            {
                "test_id": "B602",
                "filename": "src\\probe.py",
                "line_number": 5,
                "issue_severity": "HIGH",
            },
            {
                "test_id": "B101",
                "filename": "./tests/x.py",
                "line_number": 1,
                "issue_severity": "LOW",
            },
        ],
        "errors": [],
    }
    findings = security_gate.bandit_findings(data)
    assert [(f.id, f.path, f.blocking) for f in findings] == [
        ("B602", "backend/src/probe.py", True),
        ("B101", "backend/tests/x.py", False),
    ]


@pytest.mark.parametrize(
    "data",
    [
        {"results": [], "errors": [{"filename": "src/x.py", "reason": "syntax"}]},
        {"errors": []},
        {"results": [{"test_id": "B602"}], "errors": []},
    ],
    ids=["bandit-error", "no-results-key", "result-shape"],
)
def test_plt_014_bandit_errors_or_bad_output_fail(data: object) -> None:
    with pytest.raises(security_gate.GateError):
        security_gate.bandit_findings(data)


# --- the gates on temporary copies ------------------------------------------------


def test_plt_014_bandit_gate_catches_shell_true(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _probe_root(tmp_path, {"backend/src/probe.py": SHELL_TRUE})
    code, output = _gate(capsys, "--root", str(root), "bandit")
    assert code == 1, output
    assert "blocking: bandit B602 backend/src/probe.py:5" in output
    _except_all(root, output)
    code, output = _gate(capsys, "--root", str(root), "bandit")
    assert code == 0, output


def test_plt_014_bandit_gate_passes_on_the_current_tree(
    capsys: pytest.CaptureFixture[str],
) -> None:
    code, output = _gate(capsys, "bandit")
    assert code == 0, output


def rule_path_patterns(rules: Path) -> list[tuple[str, str]]:
    """(rule file, pattern) for every `paths` include and exclude in the rules."""
    found = []
    for path in sorted(rules.rglob("*")):
        if path.suffix not in (".yaml", ".yml"):
            continue
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        rules_list = data.get("rules", []) if isinstance(data, dict) else []
        for rule in rules_list:
            paths = rule.get("paths") or {}
            for key in ("include", "exclude"):
                patterns = paths.get(key, [])
                # Fail closed on a shape the guard does not understand.
                assert isinstance(patterns, list), (path, key)
                for pattern in patterns:
                    assert isinstance(pattern, str), (path, key)
                    found.append((path.relative_to(rules).as_posix(), pattern))
    return found


def _multi_star(patterns: list[tuple[str, str]]) -> list[tuple[str, str]]:
    return [(file, pattern) for file, pattern in patterns if pattern.count("*") > 1]


def test_plt_014_rule_path_pattern_with_several_stars_is_detected(
    tmp_path: Path,
) -> None:
    (tmp_path / "probe.yaml").write_text(
        yaml.safe_dump(
            {
                "rules": [
                    {"id": "one", "paths": {"include": ["*.py"]}},
                    {"id": "two", "paths": {"exclude": ["*_*.py", "tests/**"]}},
                ]
            }
        ),
        encoding="utf-8",
    )
    assert _multi_star(rule_path_patterns(tmp_path)) == [
        ("probe.yaml", "*_*.py"),
        ("probe.yaml", "tests/**"),
    ]


def test_plt_014_rule_path_pattern_of_unknown_shape_fails(tmp_path: Path) -> None:
    (tmp_path / "probe.yaml").write_text(
        yaml.safe_dump({"rules": [{"id": "x", "paths": {"include": "**/*_*.py"}}]}),
        encoding="utf-8",
    )
    with pytest.raises(AssertionError):
        rule_path_patterns(tmp_path)


@pytest.mark.network
def test_plt_014_pinned_rules_path_patterns_have_at_most_one_star(
    semgrep_rules: Path,
) -> None:
    """Guards the wcmatch exceptions (PLT-013): their slow cases need several `*`."""
    patterns = [
        pattern
        for folder in RULE_FOLDERS
        for pattern in rule_path_patterns(semgrep_rules / folder)
    ]
    assert patterns, "the pinned rules have no path patterns: the test checks nothing"
    assert _multi_star(patterns) == []


@pytest.mark.network
def test_plt_014_rules_are_fetched_at_the_pinned_commit(semgrep_rules: Path) -> None:
    head = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=semgrep_rules,
        capture_output=True,
        text=True,
        check=True,
    )
    assert head.stdout.strip() == RULES_COMMIT
    for folder in RULE_FOLDERS:
        assert (semgrep_rules / folder).is_dir(), folder


@pytest.mark.network
@pytest.mark.parametrize(
    ("text", "rule"),
    [(SHELL_TRUE, "subprocess-shell-true"), (EVAL_TEXT, "eval-detected")],
    ids=["shell-true-error", "eval-warning"],
)
def test_plt_014_semgrep_gate_catches_known_bad_code(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    semgrep_rules: Path,
    text: str,
    rule: str,
) -> None:
    root = _probe_root(tmp_path, {"backend/src/probe.py": text})
    args = ("--root", str(root), "semgrep", "--rules", str(semgrep_rules))
    code, output = _gate(capsys, *args)
    assert code == 1, output
    assert f"blocking: semgrep {rule} backend/src/probe.py:" in output
    _except_all(root, output)
    code, output = _gate(capsys, *args)
    assert code == 0, output


@pytest.mark.parametrize("folder", RULE_FOLDERS)
def test_plt_014_missing_rules_folder_fails(tmp_path: Path, folder: str) -> None:
    for name in RULE_FOLDERS:
        if name != folder:
            (tmp_path / name).mkdir()
    with pytest.raises(security_gate.GateError, match=f"no {folder}/ folder"):
        security_gate.run_semgrep(REPO_DIR, tmp_path)


@pytest.mark.network
@pytest.mark.parametrize(
    ("text", "rule"),
    [(TS_EVAL_TEXT, "eval-detected"), (TS_TERNARY_TEXT, "useless-ternary")],
    ids=["javascript-rules", "typescript-rules"],
)
def test_plt_014_semgrep_gate_catches_known_bad_frontend_code(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    semgrep_rules: Path,
    text: str,
    rule: str,
) -> None:
    root = _probe_root(tmp_path, {"frontend/app/probe.ts": text})
    args = ("--root", str(root), "semgrep", "--rules", str(semgrep_rules))
    code, output = _gate(capsys, *args)
    assert code == 1, output
    assert f"blocking: semgrep {rule} frontend/app/probe.ts:" in output


@pytest.mark.network
def test_plt_014_semgrep_skips_git_ignored_frontend_folders(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], semgrep_rules: Path
) -> None:
    ignored = ("node_modules/x/index.js", ".next/server/x.js", "coverage/x.js")
    files = {f"frontend/{path}": TS_EVAL_TEXT for path in ignored}
    root = _probe_root(tmp_path, {**files, "frontend/app/probe.ts": TS_EVAL_TEXT})
    shutil.copy(REPO_DIR / ".gitignore", root / ".gitignore")
    shutil.copy(REPO_DIR / ".semgrepignore", root / ".semgrepignore")
    git(root, "init", "--quiet")
    args = ("--root", str(root), "semgrep", "--rules", str(semgrep_rules))
    code, output = _gate(capsys, *args)
    assert code == 1, output
    assert "blocking: semgrep eval-detected frontend/app/probe.ts:" in output
    for path in ignored:
        assert f"frontend/{path}" not in output


@pytest.mark.network
def test_plt_014_semgrep_scans_backend_tests_only_with_the_semgrepignore(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], semgrep_rules: Path
) -> None:
    # Semgrep applies its built-in ignore list only inside a git repository, as
    # CI's checkout is.
    root = _probe_root(tmp_path, {"backend/tests/test_probe.py": EVAL_TEXT})
    git(root, "init", "--quiet")
    args = ("--root", str(root), "semgrep", "--rules", str(semgrep_rules))
    code, output = _gate(capsys, *args)
    assert code == 0, output
    assert "backend/tests/test_probe.py" not in output
    shutil.copy(REPO_DIR / ".semgrepignore", root / ".semgrepignore")
    code, output = _gate(capsys, *args)
    assert code == 1, output
    assert "blocking: semgrep eval-detected backend/tests/test_probe.py:" in output


@pytest.mark.network
def test_plt_014_semgrep_gate_passes_on_the_current_tree(
    capsys: pytest.CaptureFixture[str], semgrep_rules: Path
) -> None:
    code, output = _gate(capsys, "semgrep", "--rules", str(semgrep_rules))
    assert code == 0, output
    assert (
        "excepted: semgrep dangerous-subprocess-use-audit "
        "backend/tools/verified_binary.py:" in output
    )
