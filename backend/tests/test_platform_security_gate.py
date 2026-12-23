"""Tests for specs/platform/spec.md: PLT-013 scanner exceptions and the security gate.

Exceptions files are written to temporary copies, never to the real `config/`.
Suppression comments are built when the test runs, so this file does not hold one.
"""

import ast
import datetime as dt
import os
import re
import shutil
import sys
from pathlib import Path
from typing import Any

import pytest
import security_gate
import test_platform_sast
import verified_binary
import yaml
from hooked_repo import BACKEND_DIR, REPO_DIR

TODAY = dt.datetime.now(dt.UTC).date()
TOOLS_DIR = BACKEND_DIR / "tools"
GATE_FILE = TOOLS_DIR / "security_gate.py"
RUNNER_FILE = TOOLS_DIR / "verified_binary.py"
FIELDS = ("scanner", "id", "scope", "owner", "reason", "expires")
_RUNNER_EXCEPTION = {
    "scanner": "semgrep",
    "id": "dangerous-subprocess-use-audit",
    "scope": "backend/tools/verified_binary.py",
    "owner": "JG",
    "reason": (
        "Runs a checksum-verified release binary from an absolute path, "
        "with fixed arguments and no shell."
    ),
    "expires": dt.date(2027, 3, 21),
}
_MCP_REASON = (
    "Semgrep's MCP server and client code, which `semgrep scan` as CI runs it never"
    " starts (only `semgrep mcp` does); semgrep 1.189.0 to 1.190.0 pin mcp==1.29.0,"
    " so upgrading Semgrep does not fix it."
)
_WCMATCH_REASON = (
    "Slowdown only, for a pattern with several `*`; the rules at commit 42b26ef "
    "have path patterns with at most one `*` (worst case ~1.5 ms), guarded by "
    "test_plt_014_pinned_rules_path_patterns_have_at_most_one_star, and capped by "
    "the 30-minute job timeout. The fix, wcmatch 11.2, is outside Semgrep's ~=8.3."
)
_WCMATCH_GLOBSTAR_REASON = (
    "Slowdown only, for a pattern with three or more `**`; Semgrep adds at most two "
    "to the rules' path patterns, which have at most one `*` at commit 42b26ef "
    "(worst case ~2 ms), guarded by "
    "test_plt_014_pinned_rules_path_patterns_have_at_most_one_star, and capped by "
    "the 30-minute job timeout. The fix, wcmatch 13.0, is outside Semgrep's ~=8.3."
)
_PILLOW_REASON = (
    "ImageMath only (a crash in integer division); WeasyPrint needs Pillow, but the "
    "synthetic data generator opens no images and never loads ImageMath, guarded by "
    "test_syn_007_pdfs_never_load_the_vulnerable_pillow_module; not in any production "
    "image. No fixed release on 23 Dec 2026."
)
# (pip-audit id, osv-scanner id, package) for .github/semgrep/uv.lock (PLT-015).
_SEMGREP_LOCK_ADVISORIES = [
    ("CVE-2026-59951", "GHSA-84m7-p3x7-pcfv", "mcp"),
    ("CVE-2026-116684", "GHSA-w4fh-qvv9-3v23", "mcp"),
    ("CVE-2026-116685", "GHSA-5h93-6whr-6q8j", "mcp"),
    ("CVE-2026-116686", "GHSA-rwrf-2pqf-9j8j", "mcp"),
    ("CVE-2026-115563", "GHSA-qx49-fqc8-xw99", "mcp"),
    ("CVE-2026-132276", "GHSA-53pm-wgxf-c6qf", "wcmatch"),
]
THE_EXCEPTIONS = [
    _RUNNER_EXCEPTION,
    *[
        {
            "scanner": scanner,
            "id": ids[column],
            "scope": package,
            "owner": "JG",
            "reason": _MCP_REASON if package == "mcp" else _WCMATCH_REASON,
            "expires": dt.date(2027, 1, 21),
        }
        for scanner, column in (("pip-audit", 0), ("osv-scanner", 1))
        for *ids, package in _SEMGREP_LOCK_ADVISORIES
    ],
    *[
        {
            "scanner": scanner,
            "id": advisory,
            "scope": "wcmatch",
            "owner": "US",
            "reason": _WCMATCH_GLOBSTAR_REASON,
            "expires": dt.date(2027, 1, 21),
        }
        for scanner, advisory in (
            ("pip-audit", "CVE-2026-141598"),
            ("osv-scanner", "GHSA-5fhc-4v76-7q52"),
        )
    ],
    *[
        {
            "scanner": scanner,
            "id": advisory,
            "scope": "pillow",
            "owner": "US",
            "reason": _PILLOW_REASON,
            "expires": dt.date(2027, 1, 22),
        }
        for scanner, advisory in (
            ("pip-audit", "CVE-2026-137940"),
            ("osv-scanner", "GHSA-rr9w-vmjp-9cg9"),
        )
    ],
]
# Bandit's and Semgrep's suppression comments, in any spacing or case (PLT-013).
SUPPRESSION = re.compile(r"#\s*no\s*sec\b|no\s*semgrep\b", re.IGNORECASE)


def _suppression(text: str) -> str:
    return "#" + text


SUPPRESSION_FORMS = [
    _suppression(" no" + "sec"),
    _suppression("no" + "sec B602"),
    _suppression(" NO" + "SEC"),
    _suppression(" no" + "semgrep"),
    _suppression(" no" + "semgrep: subprocess-shell-true"),
    _suppression("  No" + "Semgrep"),
]


def _entry(**changes: Any) -> dict[str, Any]:
    entry: dict[str, Any] = {
        "scanner": "bandit",
        "id": "B602",
        "scope": "backend/src/cva/adapters/probe.py",
        "owner": "JG",
        "reason": "Probe for the PLT-013 tests.",
        "expires": TODAY + dt.timedelta(days=30),
    }
    entry.update(changes)
    return entry


@pytest.fixture
def root(tmp_path: Path) -> Path:
    """A temporary repository root holding the two config files."""
    (tmp_path / "config" / "defaults").mkdir(parents=True)
    shutil.copy(
        REPO_DIR / "config" / "defaults" / "security-gate.yaml",
        tmp_path / "config" / "defaults" / "security-gate.yaml",
    )
    probe = tmp_path / "backend" / "src" / "cva" / "adapters" / "probe.py"
    probe.parent.mkdir(parents=True)
    probe.write_text("", encoding="utf-8")
    _write(tmp_path, [])
    return tmp_path


def _write(root: Path, entries: list[dict[str, Any]], **top: Any) -> None:
    data = {"exceptions": entries, **top}
    (root / "config" / "security-exceptions.yaml").write_text(
        yaml.safe_dump(data, sort_keys=False), encoding="utf-8"
    )


def _load(root: Path) -> list[security_gate.Entry]:
    return security_gate.load_entries(root, TODAY)


def _problem(root: Path) -> str:
    with pytest.raises(security_gate.GateError) as caught:
        _load(root)
    return str(caught.value)


def _finding(**changes: Any) -> security_gate.Finding:
    values: dict[str, Any] = {
        "scanner": "bandit",
        "id": "B602",
        "aliases": (),
        "location": "backend/src/cva/adapters/probe.py:3",
        "path": "backend/src/cva/adapters/probe.py",
        "package": "",
        "blocking": True,
    }
    values.update(changes)
    return security_gate.Finding(**values)


# --- the real files ---------------------------------------------------------


def test_plt_013_real_exceptions_file_holds_exactly_these_entries() -> None:
    text = (REPO_DIR / "config" / "security-exceptions.yaml").read_text("utf-8")
    assert yaml.safe_load(text) == {"exceptions": THE_EXCEPTIONS}
    assert security_gate.load_entries(REPO_DIR, TODAY) == [
        security_gate.Entry(**entry) for entry in THE_EXCEPTIONS
    ]


def test_plt_013_wcmatch_reason_names_its_existing_guard_test() -> None:
    guard = "test_plt_014_pinned_rules_path_patterns_have_at_most_one_star"
    assert guard in _WCMATCH_REASON
    assert guard in _WCMATCH_GLOBSTAR_REASON
    assert callable(getattr(test_platform_sast, guard, None))


def test_plt_013_real_setting_is_90_days() -> None:
    text = (REPO_DIR / "config" / "defaults" / "security-gate.yaml").read_text("utf-8")
    assert yaml.safe_load(text) == {"exception_max_days_ahead": 90}
    assert security_gate.max_days_ahead(REPO_DIR) == 90


# --- validation -------------------------------------------------------------


def test_plt_013_valid_current_entry_is_loaded(root: Path) -> None:
    _write(root, [_entry()])
    assert _load(root) == [security_gate.Entry(**_entry())]


def test_plt_013_expired_entry_fails(root: Path) -> None:
    _write(root, [_entry(expires=TODAY - dt.timedelta(days=1))])
    assert "exception 1: expired on" in _problem(root)


def test_plt_013_entry_expiring_today_still_applies(root: Path) -> None:
    _write(root, [_entry(expires=TODAY)])
    assert len(_load(root)) == 1


def test_plt_013_entry_at_90_days_passes_and_beyond_fails(root: Path) -> None:
    _write(root, [_entry(expires=TODAY + dt.timedelta(days=90))])
    assert len(_load(root)) == 1
    _write(root, [_entry(expires=TODAY + dt.timedelta(days=91))])
    assert "more than 90 days ahead" in _problem(root)


@pytest.mark.parametrize("field", FIELDS)
def test_plt_013_missing_field_fails(root: Path, field: str) -> None:
    entry = _entry()
    del entry[field]
    _write(root, [entry])
    assert f"missing {field}" in _problem(root)


@pytest.mark.parametrize("field", FIELDS[:5])
@pytest.mark.parametrize("value", ["", "   ", None, 602])
def test_plt_013_empty_or_non_text_field_fails(
    root: Path, field: str, value: object
) -> None:
    _write(root, [_entry(**{field: value})])
    assert f"{field} must be non-empty text" in _problem(root)


@pytest.mark.parametrize(
    "value", ["2027-02-30", "soon", "", None, 20270101, "2027-01-01T00:00:00"]
)
def test_plt_013_invalid_date_fails(root: Path, value: object) -> None:
    _write(root, [_entry(expires=value)])
    assert "expires must be a date" in _problem(root)


def test_plt_013_date_with_a_time_fails(root: Path) -> None:
    _write(root, [_entry(expires=dt.datetime(2027, 1, 1, 12, 0))])
    assert "expires must be a date" in _problem(root)


def test_plt_013_quoted_iso_date_is_accepted(root: Path) -> None:
    _write(root, [_entry(expires=(TODAY + dt.timedelta(days=5)).isoformat())])
    assert _load(root)[0].expires == TODAY + dt.timedelta(days=5)


def test_plt_013_unknown_scanner_fails(root: Path) -> None:
    _write(root, [_entry(scanner="probe-scanner")])
    assert "unknown scanner" in _problem(root)


def test_plt_013_unknown_key_fails(root: Path) -> None:
    _write(root, [_entry(ticket="SEC-1")])
    assert "unknown ticket" in _problem(root)


def test_plt_013_duplicate_entry_fails(root: Path) -> None:
    _write(root, [_entry(), _entry(reason="Same finding again.")])
    assert "exception 2: same scanner, id and scope as exception 1" in _problem(root)


def test_plt_013_duplicate_dependency_scope_spelt_differently_fails(
    root: Path,
) -> None:
    dependency = {"scanner": "pip-audit", "id": "PYSEC-2019-217"}
    _write(
        root,
        [_entry(**dependency, scope="Jinja2"), _entry(**dependency, scope="jinja2")],
    )
    assert "exception 2: same scanner, id and scope as exception 1" in _problem(root)


@pytest.mark.parametrize(
    "scope",
    [
        "backend/src/cva/adapters/*.py",
        "backend/src/cva/adapters/prob?.py",
        "backend/src/cva/adapters/[p]robe.py",
        "*",
        "backend/**",
    ],
)
def test_plt_013_sast_glob_scope_fails(root: Path, scope: str) -> None:
    _write(root, [_entry(scope=scope)])
    assert "exception 1: scope must be an exact file path" in _problem(root)


@pytest.mark.parametrize(
    "scope",
    [
        "/backend/src/cva/adapters/probe.py",
        "backend\\src\\cva\\adapters\\probe.py",
        "backend/src/../src/cva/adapters/probe.py",
        "./backend/src/cva/adapters/probe.py",
        "backend//src/cva/adapters/probe.py",
        "backend/src/./cva/adapters/probe.py",
        "backend/src/cva/adapters/probe.py/",
    ],
    ids=[
        "leading-slash",
        "backslashes",
        "dot-dot",
        "leading-dot",
        "double-slash",
        "inner-dot",
        "trailing-slash",
    ],
)
def test_plt_013_sast_scope_not_from_the_root_fails(root: Path, scope: str) -> None:
    _write(root, [_entry(scope=scope)])
    assert "exception 1: scope must be an exact file path" in _problem(root)


def test_plt_013_sast_scope_absolute_path_fails(root: Path) -> None:
    probe = root / "backend" / "src" / "cva" / "adapters" / "probe.py"
    _write(root, [_entry(scope=probe.as_posix())])
    assert "exception 1: scope must be an exact file path" in _problem(root)


@pytest.mark.parametrize(
    "scope", ["backend/src/cva/adapters/missing.py", "backend/src/cva/adapters"]
)
def test_plt_013_sast_scope_that_is_not_a_file_fails(root: Path, scope: str) -> None:
    _write(root, [_entry(scope=scope)])
    assert f"exception 1: scope {scope} is not a file" in _problem(root)


def test_plt_013_dependency_scope_is_not_a_path(root: Path) -> None:
    _write(root, [_entry(scanner="osv-scanner", id="PYSEC-2019-217", scope="Jinja2")])
    assert _load(root)[0].scope == "Jinja2"


def test_plt_013_every_problem_is_reported_with_its_position(root: Path) -> None:
    _write(root, [_entry(), _entry(scanner="x", id="B101"), _entry(owner="")])
    problem = _problem(root)
    assert "exception 2: unknown scanner" in problem
    assert "exception 3: owner must be non-empty text" in problem


@pytest.mark.parametrize(
    "text",
    [
        "exceptions: {}\n",
        "exceptions:\n  - just text\n",
        "[]\n",
        "exceptions: []\nextra: 1\n",
        "exceptions: [\n",
        "",
    ],
    ids=[
        "not-a-list",
        "entry-not-a-mapping",
        "top-not-a-mapping",
        "extra-key",
        "bad-yaml",
        "empty-file",
    ],
)
def test_plt_013_malformed_exceptions_file_fails(root: Path, text: str) -> None:
    (root / "config" / "security-exceptions.yaml").write_text(text, encoding="utf-8")
    assert "security-exceptions.yaml" in _problem(root)


def test_plt_013_missing_exceptions_file_fails(root: Path) -> None:
    (root / "config" / "security-exceptions.yaml").unlink()
    assert "security-exceptions.yaml" in _problem(root)


@pytest.mark.parametrize(
    "text",
    [
        "exception_max_days_ahead: 0\n",
        "exception_max_days_ahead: true\n",
        "exception_max_days_ahead: '90'\n",
        "exception_max_days_ahead: 90\nother: 1\n",
        "{}\n",
    ],
)
def test_plt_013_invalid_setting_fails(root: Path, text: str) -> None:
    setting = root / "config" / "defaults" / "security-gate.yaml"
    setting.write_text(text, encoding="utf-8")
    assert "security-gate.yaml" in _problem(root)


def test_plt_013_invalid_file_fails_the_gate_before_any_scan(
    root: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _write(root, [_entry(expires=TODAY - dt.timedelta(days=1))])
    code = security_gate.main(["--root", str(root), "bandit"])
    output = capsys.readouterr().out
    assert code == 1
    assert "exception 1: expired on" in output
    assert "bandit:" not in output


# --- matching ---------------------------------------------------------------


def test_plt_013_entry_removes_exactly_its_finding() -> None:
    entry = security_gate.Entry(**_entry())
    covered = _finding()
    others = [
        _finding(id="B605"),
        _finding(scanner="semgrep"),
        _finding(path="backend/src/cva/adapters/other.py"),
    ]
    blocking, excepted, unused = security_gate.split([covered, *others], [entry])
    assert excepted == [covered]
    assert blocking == others
    assert unused == []


def test_plt_013_sast_scope_covers_exactly_its_file() -> None:
    entry = security_gate.Entry(**_entry())
    assert security_gate.covers(entry, _finding())
    for other in (
        "backend/src/cva/adapters/probe.pyc",
        "backend/src/cva/adapters/sub/backend/src/cva/adapters/probe.py",
        "backend/src/cva/adapters/PROBE.py",
    ):
        assert not security_gate.covers(entry, _finding(path=other))


def test_plt_013_dependency_scope_is_the_package_name_by_id_or_alias() -> None:
    entry = security_gate.Entry(
        **_entry(scanner="pip-audit", id="CVE-2019-10906", scope="Jinja2")
    )
    finding = _finding(
        scanner="pip-audit",
        id="PYSEC-2019-217",
        aliases=("GHSA-462w-v97r-4m45", "CVE-2019-10906"),
        path="",
        package="jinja2",
        location="jinja2==2.10",
    )
    assert security_gate.covers(entry, finding)
    assert not security_gate.covers(
        entry, _finding(scanner="pip-audit", path="", package="markupsafe")
    )


@pytest.mark.parametrize(
    ("name", "normalised"),
    [("Jinja2", "jinja2"), ("ruamel.yaml", "ruamel-yaml"), ("A__b-.C", "a-b-c")],
)
def test_plt_013_package_names_are_normalised(name: str, normalised: str) -> None:
    assert security_gate.normalise(name) == normalised


def test_plt_013_unused_exception_is_listed_not_failed() -> None:
    entry = security_gate.Entry(**_entry(id="B105"))
    blocking, excepted, unused = security_gate.split([], [entry])
    assert (blocking, excepted, unused) == ([], [], [entry])
    lines = security_gate.report("bandit", blocking, excepted, unused)
    assert any(line.startswith("unused exception: bandit B105") for line in lines)


def test_plt_013_report_never_prints_the_matched_code() -> None:
    data = {
        "results": [
            {
                "check_id": "python.lang.security.audit.eval-detected.eval-detected",
                "path": "backend/src/cva/probe.py",
                "start": {"line": 4},
                "extra": {
                    "severity": "WARNING",
                    "lines": "PROBE_CODE_TEXT",
                    "message": "PROBE_MESSAGE_TEXT",
                },
            }
        ],
        "errors": [],
    }
    findings = security_gate.semgrep_findings(data)
    text = "\n".join(security_gate.report("semgrep", findings, [], []))
    assert "blocking: semgrep eval-detected backend/src/cva/probe.py:4" in text
    assert "PROBE_CODE_TEXT" not in text
    assert "PROBE_MESSAGE_TEXT" not in text


# --- no suppression outside the file -----------------------------------------


def _files_with_suppressions(backend: Path) -> list[str]:
    return sorted(
        path.relative_to(backend).as_posix()
        for directory in ("src", "tests", "tools")
        for path in (backend / directory).rglob("*.py")
        if SUPPRESSION.search(path.read_text(encoding="utf-8"))
    )


def test_plt_013_code_has_no_suppression_comments() -> None:
    assert _files_with_suppressions(BACKEND_DIR) == []


@pytest.mark.parametrize("comment", SUPPRESSION_FORMS)
def test_plt_013_each_suppression_form_is_detected(
    tmp_path: Path, comment: str
) -> None:
    for directory in ("src", "tests", "tools"):
        (tmp_path / directory).mkdir()
    (tmp_path / "tools" / "probe.py").write_text(f"x = 1  {comment}\n", "utf-8")
    assert _files_with_suppressions(tmp_path) == ["tools/probe.py"]


SCANNER_CONFIG_NAMES = {
    ".bandit",
    "bandit.yaml",
    "bandit.yml",
    ".semgrep.yml",
    ".semgrep.yaml",
    ".semgrepignore",
}


def _scanner_config_files(root: Path) -> list[str]:
    """Scanner configuration files anywhere in the tree, except the root .semgrepignore.

    Bandit reads a `.bandit` in any folder it scans; Semgrep reads `.semgrepignore`.
    """
    skip = {".git", ".venv", "node_modules", ".mypy_cache", ".ruff_cache"}
    found = []
    for folder, folders, files in os.walk(root):
        folders[:] = [name for name in folders if name not in skip]
        for name in SCANNER_CONFIG_NAMES & set(files):
            path = (Path(folder) / name).relative_to(root).as_posix()
            if path != ".semgrepignore":
                found.append(path)
    return sorted(found)


def test_plt_013_scanner_configuration_in_a_subfolder_is_detected(
    tmp_path: Path,
) -> None:
    for relative in ("backend/src/cva/.bandit", "backend/tests/.semgrepignore"):
        (tmp_path / relative).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / relative).write_text("", encoding="utf-8")
    (tmp_path / ".semgrepignore").write_text("# root\n", encoding="utf-8")
    assert _scanner_config_files(tmp_path) == [
        "backend/src/cva/.bandit",
        "backend/tests/.semgrepignore",
    ]


def test_plt_013_scanners_have_no_configuration_skips_or_exclusions() -> None:
    assert _scanner_config_files(REPO_DIR) == []
    assert "[tool.bandit]" not in (BACKEND_DIR / "pyproject.toml").read_text("utf-8")
    assert not {"-s", "--skip", "-c", "--configfile", "-b", "--baseline"} & set(
        security_gate.BANDIT_ARGS
    )
    assert not any(
        arg.startswith(("--exclude", "--include", "--severity"))
        for arg in security_gate.SEMGREP_ARGS
    )


# --- YAML is read only with yaml.safe_load ------------------------------------


def _unsafe_yaml_use(source: str) -> list[str]:
    """Every use of PyYAML other than `yaml.safe_load` and `yaml.YAMLError`."""
    tree = ast.parse(source)
    attribute_bases = {
        id(node.value) for node in ast.walk(tree) if isinstance(node, ast.Attribute)
    }
    found = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module == "yaml":
            found.append("from yaml import")
        if isinstance(node, ast.Import) and any(
            alias.name == "yaml" and alias.asname for alias in node.names
        ):
            found.append("import yaml as")
        if (
            isinstance(node, ast.Name)
            and node.id == "yaml"
            and id(node) not in attribute_bases
        ):
            found.append("yaml used as a value")
        if (
            isinstance(node, ast.Attribute)
            and isinstance(node.value, ast.Name)
            and node.value.id == "yaml"
            and node.attr not in {"safe_load", "YAMLError"}
        ):
            found.append(f"yaml.{node.attr}")
        if isinstance(node, ast.keyword) and node.arg == "Loader":
            found.append("Loader=")
    return found


def test_plt_013_gate_reads_yaml_only_with_safe_load() -> None:
    source = GATE_FILE.read_text(encoding="utf-8")
    assert "yaml.safe_load" in source
    assert _unsafe_yaml_use(source) == []


@pytest.mark.parametrize(
    "line",
    [
        "data = yaml.load(text, Loader=yaml.SafeLoader)",
        "data = yaml.full_load(text)",
        "data = yaml.unsafe_load(text)",
        "data = yaml.load_all(text)",
        "data = yaml.safe_load(text, Loader=None)",
        "data = getattr(yaml, 'load')(text)",
        "import yaml as y",
        "loader = yaml",
    ],
)
def test_plt_013_other_yaml_loader_is_detected(tmp_path: Path, line: str) -> None:
    copy = tmp_path / "security_gate.py"
    copy.write_text(
        GATE_FILE.read_text(encoding="utf-8") + f"\n\ndef _probe(text: str) -> None:\n"
        f"    {line}\n",
        encoding="utf-8",
    )
    assert _unsafe_yaml_use(copy.read_text(encoding="utf-8")) != []


# --- the verified-binary runner ---------------------------------------------


def test_plt_013_runner_runs_an_absolute_program_without_a_shell() -> None:
    program = Path(sys.executable).resolve()
    result = verified_binary.run(
        program, ["-c", "print('ran')"], cwd=BACKEND_DIR, env=dict(os.environ)
    )
    assert result.returncode == 0
    assert result.stdout.strip() == "ran"


def test_plt_013_runner_refuses_a_relative_path() -> None:
    with pytest.raises(ValueError, match="absolute"):
        verified_binary.run(Path("osv-scanner"), [], cwd=BACKEND_DIR, env={})


def test_plt_013_runner_refuses_a_missing_file(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="not a file"):
        verified_binary.run(tmp_path / "missing", [], cwd=BACKEND_DIR, env={})


def _top_level_definitions(path: Path) -> list[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names = []
    for node in tree.body:
        if isinstance(node, ast.Import | ast.ImportFrom):
            continue
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant):
            continue
        names.append(getattr(node, "name", type(node).__name__))
    return names


def test_plt_013_runner_file_defines_nothing_but_its_runner() -> None:
    assert _top_level_definitions(RUNNER_FILE) == ["run"]


def test_plt_013_extra_code_in_runner_file_is_detected(tmp_path: Path) -> None:
    copy = tmp_path / "verified_binary.py"
    copy.write_text(
        RUNNER_FILE.read_text(encoding="utf-8") + "\n\nTIMEOUT = 5\n", "utf-8"
    )
    assert _top_level_definitions(copy) == ["run", "Assign"]


def test_plt_013_only_the_runner_runs_a_program_from_a_variable_path() -> None:
    """Every `subprocess` call in tools and tests names its program literally,
    except the one in the runner (the scope of the one exception)."""
    variable_calls = []
    for directory in (BACKEND_DIR / "tools", BACKEND_DIR / "tests"):
        for path in sorted(directory.glob("*.py")):
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                if _is_subprocess_call(node) and not _literal_program(node):
                    variable_calls.append(path.relative_to(BACKEND_DIR).as_posix())
    assert variable_calls == ["tools/verified_binary.py"]


def _is_subprocess_call(node: ast.AST) -> bool:
    return (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and isinstance(node.func.value, ast.Name)
        and node.func.value.id == "subprocess"
        and node.func.attr in {"run", "call", "check_call", "check_output", "Popen"}
    )


def _literal_program(node: ast.AST) -> bool:
    assert isinstance(node, ast.Call)
    first = node.args[0] if node.args else None
    return (
        isinstance(first, ast.List)
        and bool(first.elts)
        and isinstance(first.elts[0], ast.Constant)
        and isinstance(first.elts[0].value, str)
    )
