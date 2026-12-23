"""Tests for specs/platform/spec.md: PLT-011 coverage measured, overall gate.

The gate runs on a temporary copy with its own small `src/cva` and tests, never on
the real tree. Pragma comments are built when the test runs, so this file does not
hold one.
"""

import re
import shlex
import shutil
import subprocess
import tomllib
from pathlib import Path

import pytest
import yaml
from conftest import pytest_collection_modifyitems
from hooked_repo import BACKEND_DIR, REPO_DIR, clean_env

NETWORK_MARKER = (
    "network: needs internet access (Semgrep rules, pip-audit, OSV-Scanner, Trivy); "
    'deselect offline with -m "not network"'
)
CONTAINER_MARKER = (
    "container: needs a running Docker engine (images, Compose stack); "
    'deselect locally with -m "not container"'
)
PYTEST_TABLE = {
    "ini_options": {
        "addopts": ["--cov", "--cov-report=term-missing", "--strict-markers"],
        "pythonpath": ["tools"],
        "markers": [NETWORK_MARKER, CONTAINER_MARKER],
    }
}
COVERAGE_TABLE = {
    "run": {
        "source_pkgs": [
            "cva",
            "security_gate",
            "verified_binary",
            "stack",
            "osv_release",
            "trivy_release",
            "completion_gate",
        ],
        "branch": True,
    },
    "report": {"fail_under": 80, "precision": 2},
}
OTHER_CONFIG_FILES = (
    ".coveragerc",
    "setup.cfg",
    "tox.ini",
    "pytest.ini",
    ".pytest.ini",
    "pytest.toml",
    ".pytest.toml",
)
# The exclusion comments coverage.py recognises by default, in any case.
PRAGMA = re.compile(r"#\s*pragma[:\s]?\s*no\s*(?:cover|branch)", re.IGNORECASE)


def _pragma(text: str) -> str:
    return "# " + "prag" + "ma" + text


PRAGMA_FORMS = [
    _pragma(": no cover"),
    _pragma(":no cover"),
    _pragma(" no cover"),
    _pragma(": nocover"),
    _pragma(": no branch"),
    "#" + "PRAG" + "MA: NO COVER",
    "#  " + "Prag" + "ma:  No  Branch",
]


def _pyproject() -> dict[str, object]:
    return tomllib.loads((BACKEND_DIR / "pyproject.toml").read_text(encoding="utf-8"))


def _files_with_pragmas(root: Path) -> list[str]:
    return sorted(
        path.relative_to(root).as_posix()
        for folder in (root / "src" / "cva", root / "tools")
        for path in folder.rglob("*.py")
        if PRAGMA.search(path.read_text(encoding="utf-8"))
    )


def _gate_config_is_exact(tool: dict[str, object]) -> bool:
    """The pytest and coverage tables hold exactly PLT-011's settings, nothing else."""
    return tool.get("pytest") == PYTEST_TABLE and tool.get("coverage") == COVERAGE_TABLE


def test_plt_011_coverage_is_configured_exactly_in_pyproject() -> None:
    tool = _pyproject()["tool"]
    assert isinstance(tool, dict)
    assert _gate_config_is_exact(tool)


@pytest.mark.parametrize(
    "setting",
    [
        ("report", "exclude_lines", ["x"]),
        ("report", "exclude_also", ["x"]),
        ("report", "partial_branches", ["x"]),
        ("run", "omit", ["src/cva/domain/*"]),
        ("report", "omit", ["src/cva/domain/*"]),
        ("run", "include", ["src/cva/ports/*"]),
    ],
)
def test_plt_011_any_exclusion_setting_is_rejected(
    setting: tuple[str, str, list[str]],
) -> None:
    table, key, value = setting
    coverage = {name: dict(values) for name, values in COVERAGE_TABLE.items()}
    coverage[table][key] = value
    tool: dict[str, object] = {"pytest": PYTEST_TABLE, "coverage": coverage}
    assert not _gate_config_is_exact(tool)


def test_plt_011_no_other_coverage_or_pytest_config_file() -> None:
    assert [name for name in OTHER_CONFIG_FILES if (BACKEND_DIR / name).exists()] == []


def test_plt_011_coverage_data_file_is_ignored() -> None:
    ignored = (REPO_DIR / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert ".coverage" in ignored


def test_plt_011_code_has_no_exclusion_pragmas() -> None:
    assert _files_with_pragmas(BACKEND_DIR) == []


@pytest.mark.parametrize("location", ["src/cva/domain/probe.py", "tools/probe.py"])
@pytest.mark.parametrize("comment", PRAGMA_FORMS)
def test_plt_011_each_pragma_form_is_detected(
    tmp_path: Path, comment: str, location: str
) -> None:
    (tmp_path / "src" / "cva" / "domain").mkdir(parents=True)
    (tmp_path / "tools").mkdir()
    (tmp_path / location).write_text(f"x = 1  {comment}\n", encoding="utf-8")
    assert _files_with_pragmas(tmp_path) == [location]


def _gate_env() -> dict[str, str]:
    """No coverage settings from the outer, measured run."""
    return {
        key: value
        for key, value in clean_env().items()
        if not key.upper().startswith(("COV_", "COVERAGE"))
    }


def _uv(copy: Path, *args: str) -> subprocess.CompletedProcess[str]:
    assert shutil.which("uv") is not None, "uv must be on PATH"
    return subprocess.run(
        ["uv", *args],
        cwd=copy,
        env=_gate_env(),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )


@pytest.fixture(scope="module")
def gate_copy(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """The real pyproject.toml and uv.lock with an empty `cva` package."""
    copy = tmp_path_factory.mktemp("coverage-gate")
    for name in ("pyproject.toml", "uv.lock", ".python-version"):
        shutil.copy(BACKEND_DIR / name, copy / name)
    (copy / "src" / "cva").mkdir(parents=True)
    (copy / "src" / "cva" / "__init__.py").write_text("", encoding="utf-8")
    (copy / "tests").mkdir()
    (copy / "tools").mkdir()
    result = _uv(copy, "sync", "--locked")
    assert result.returncode == 0, result.stderr
    return copy


def _lines_module(covered: int, missed: int) -> str:
    """`covered` statements run on import (the `def` is one), `missed` never run."""
    if missed == 0:
        return "".join(f"v{i} = {i}\n" for i in range(covered))
    body = [f"v{i} = {i}" for i in range(covered - 1)]
    body.append("def never_called():")
    body += [f"    w{i} = {i}" for i in range(missed)]
    return "\n".join(body) + "\n"


def _branches_module(blocks: int) -> str:
    """Every line runs; each `if` takes one of its two branches."""
    body = ["def half(flag):"]
    body += [f"    if flag:\n        x{i} = {i}" for i in range(blocks)]
    body.append("half(True)")
    return "\n".join(body) + "\n"


def _write_cva(
    copy: Path, modules: dict[str, str], tools: dict[str, str] | None = None
) -> None:
    """Replace the copy's `cva` package with `modules` and its `tools/` with
    `tools`, and a test importing each."""
    package = copy / "src" / "cva"
    shutil.rmtree(package)
    package.mkdir()
    (package / "__init__.py").write_text("", encoding="utf-8")
    shutil.rmtree(copy / "tools")
    (copy / "tools").mkdir()
    imports = []
    for name, text in (tools or {}).items():
        (copy / "tools" / name).write_text(text, encoding="utf-8")
        imports.append(f"    importlib.import_module({Path(name).stem!r})")
    for relative, text in modules.items():
        path = package / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        if path.name != "__init__.py":
            dotted = ".".join(("cva", *Path(relative).with_suffix("").parts))
            imports.append(f"    importlib.import_module({dotted!r})")
    (copy / "tests" / "test_probe.py").write_text(
        "import importlib\n\n\ndef test_probe() -> None:\n"
        + "\n".join(imports or ["    pass"])
        + "\n",
        encoding="utf-8",
    )


def _pytest(copy: Path) -> tuple[int, str]:
    result = _uv(copy, "run", "pytest", "-p", "no:cacheprovider")
    return result.returncode, result.stdout + result.stderr


def _run_gate(copy: Path, module: str) -> tuple[int, str]:
    _write_cva(copy, {"probe.py": module})
    return _pytest(copy)


@pytest.mark.parametrize(
    ("module", "total"),
    [
        (_lines_module(covered=2, missed=2), "50.00%"),
        (_lines_module(covered=39, missed=10), "79.59%"),
        # 10 blocks: lines 22/22, branches 10/20, total 32/42.
        (_branches_module(blocks=10), "76.19%"),
    ],
    ids=["lines-50", "lines-79.59", "branches-76.19"],
)
def test_plt_011_coverage_below_80_percent_fails(
    gate_copy: Path, module: str, total: str
) -> None:
    code, output = _run_gate(gate_copy, module)
    assert code != 0, output
    assert (
        f"FAIL Required test coverage of 80.0% not reached. Total coverage: {total}"
        in (output)
    )


@pytest.mark.parametrize(
    ("module", "total"),
    [
        (_lines_module(covered=8, missed=2), "80.00%"),
        (_lines_module(covered=9, missed=1), "90.00%"),
    ],
    ids=["lines-80", "lines-90"],
)
def test_plt_011_coverage_at_or_above_80_percent_passes(
    gate_copy: Path, module: str, total: str
) -> None:
    code, output = _run_gate(gate_copy, module)
    assert code == 0, output
    assert f"Required test coverage of 80.0% reached. Total coverage: {total}" in output


def test_plt_011_pytest_cov_has_a_lower_bound() -> None:
    dev = _pyproject()["dependency-groups"]
    assert isinstance(dev, dict)
    requirements = [r for r in dev["dev"] if r.startswith("pytest-cov")]
    assert len(requirements) == 1
    assert re.fullmatch(r"pytest-cov>=\d+(\.\d+)*", requirements[0])


# PLT-011 domain + application gate: the backend job's step 11, word for word.
LAYERS_GATE_COMMAND = (
    'uv run coverage report --include="src/cva/domain/*,src/cva/application/*" '
    "--fail-under=90"
)
# The same command, split as bash splits it, without `uv run`.
LAYERS_GATE = tuple(shlex.split(LAYERS_GATE_COMMAND)[2:])
# PLT-011 security tools gate: the backend job's step 12, word for word.
TOOLS_GATE_COMMAND = (
    "uv run coverage report "
    '--include="tools/security_gate.py,tools/verified_binary.py" --fail-under=90'
)
TOOLS_GATE = tuple(shlex.split(TOOLS_GATE_COMMAND)[2:])
EMPTY_LAYERS = {"domain/__init__.py": "", "application/__init__.py": ""}
# Fully covered code outside the two layers, so `uv run pytest` passes its 80% gate.
PORTS_COVERED = {"ports/__init__.py": "", "ports/probe.py": _lines_module(40, 0)}


def _run_layers_gate(copy: Path, modules: dict[str, str]) -> tuple[int, str, str]:
    """`uv run pytest`, which must pass, then the domain + application command."""
    _write_cva(copy, {**EMPTY_LAYERS, **PORTS_COVERED, **modules})
    code, output = _pytest(copy)
    assert code == 0, output
    result = _uv(copy, "run", *LAYERS_GATE)
    return result.returncode, result.stdout + result.stderr, output


def test_plt_011_layers_gate_is_the_backend_jobs_step_12() -> None:
    workflow = yaml.safe_load(
        (REPO_DIR / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    )
    steps = workflow["jobs"]["backend"]["steps"]
    assert steps[11] == {
        "name": "Coverage of domain and application",
        "run": LAYERS_GATE_COMMAND,
    }
    assert steps[10]["run"] == "uv run pytest"


@pytest.mark.parametrize(
    ("modules", "total"),
    [
        ({"domain/probe.py": _lines_module(covered=2, missed=2)}, "50.00"),
        ({"application/probe.py": _lines_module(covered=44, missed=5)}, "89.80"),
        (
            {
                "domain/benchmark/__init__.py": "",
                "domain/benchmark/probe.py": _lines_module(covered=2, missed=2),
            },
            "50.00",
        ),
    ],
    ids=["domain-50", "application-89.80", "domain-subpackage-50"],
)
def test_plt_011_layers_below_90_percent_fail(
    gate_copy: Path, modules: dict[str, str], total: str
) -> None:
    code, output, pytest_output = _run_layers_gate(gate_copy, modules)
    assert "Required test coverage of 80.0% reached." in pytest_output
    assert code != 0, output
    assert f"total of {total} is less than fail-under=90.00" in output


@pytest.mark.parametrize(
    ("modules", "total"),
    [
        ({}, "100.00%"),
        ({"application/probe.py": _lines_module(covered=9, missed=1)}, "90.00%"),
        (
            {
                "domain/probe.py": _lines_module(covered=10, missed=0),
                "application/probe.py": _lines_module(covered=8, missed=2),
            },
            "90.00%",
        ),
        ({"domain/probe.py": _lines_module(covered=19, missed=1)}, "95.00%"),
        (
            {
                "domain/benchmark/__init__.py": "",
                "domain/benchmark/probe.py": _lines_module(covered=9, missed=1),
            },
            "90.00%",
        ),
    ],
    ids=[
        "empty-layers",
        "application-90",
        "together-90",
        "domain-95",
        "domain-subpackage-90",
    ],
)
def test_plt_011_layers_at_or_above_90_percent_or_empty_pass(
    gate_copy: Path, modules: dict[str, str], total: str
) -> None:
    code, output, _ = _run_layers_gate(gate_copy, modules)
    assert code == 0, output
    assert re.search(rf"^TOTAL\s.*\s{re.escape(total)}$", output, re.MULTILINE), output


def test_plt_011_layers_gate_runs_the_ci_command() -> None:
    assert LAYERS_GATE == (
        "coverage",
        "report",
        "--include=src/cva/domain/*,src/cva/application/*",
        "--fail-under=90",
    )


def test_plt_011_layers_gate_fails_with_no_layer_packages(gate_copy: Path) -> None:
    _write_cva(gate_copy, PORTS_COVERED)
    code, output = _pytest(gate_copy)
    assert code == 0, output
    result = _uv(gate_copy, "run", *LAYERS_GATE)
    assert result.returncode != 0
    assert "No data to report." in result.stdout + result.stderr


# --- the security tools gate (step 12) ---------------------------------------


def _run_tools_gate(copy: Path, tools: dict[str, str]) -> tuple[int, str]:
    """`uv run pytest`, which must pass, then the security-tools command."""
    _write_cva(copy, PORTS_COVERED, tools)
    code, output = _pytest(copy)
    assert code == 0, output
    result = _uv(copy, "run", *TOOLS_GATE)
    return result.returncode, result.stdout + result.stderr


def test_plt_011_tools_gate_is_the_backend_jobs_step_13() -> None:
    workflow = yaml.safe_load(
        (REPO_DIR / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    )
    steps = workflow["jobs"]["backend"]["steps"]
    # Step 13; steps 14 to 16 are PLT-021's Linux proof (PLT-009).
    assert steps[12] == {
        "name": "Coverage of the security tools",
        "run": TOOLS_GATE_COMMAND,
    }
    assert TOOLS_GATE == (
        "coverage",
        "report",
        "--include=tools/security_gate.py,tools/verified_binary.py",
        "--fail-under=90",
    )


def test_plt_011_tools_below_90_percent_fail(gate_copy: Path) -> None:
    code, output = _run_tools_gate(
        gate_copy,
        {
            "security_gate.py": _lines_module(covered=8, missed=2),
            "verified_binary.py": _lines_module(covered=9, missed=1),
        },
    )
    assert code != 0, output
    assert "total of 85.00 is less than fail-under=90.00" in output


def test_plt_011_tools_at_90_percent_pass(gate_copy: Path) -> None:
    code, output = _run_tools_gate(
        gate_copy,
        {
            "security_gate.py": _lines_module(covered=9, missed=1),
            "verified_binary.py": _lines_module(covered=9, missed=1),
        },
    )
    assert code == 0, output
    assert re.search(r"^TOTAL\s.*\s90\.00%$", output, re.MULTILINE), output


# --- network tests run in CI every time --------------------------------------


def test_plt_011_ci_never_deselects_the_network_tests() -> None:
    text = (REPO_DIR / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    steps = yaml.safe_load(text)["jobs"]["backend"]["steps"]
    assert [s["run"] for s in steps if "pytest" in s.get("run", "")] == [
        "uv run pytest"
    ]
    assert "PYTEST_ADDOPTS" not in text
    addopts = PYTEST_TABLE["ini_options"]["addopts"]
    assert not {"-m", "-k", "--deselect", "--ignore"} & set(addopts)
    assert _tool_tables()["pytest"] == PYTEST_TABLE


def _tool_tables() -> dict[str, object]:
    tool = _pyproject()["tool"]
    assert isinstance(tool, dict)
    return tool


SKIP_WORDS = ("skip" + "if", "pytest." + "skip(", "importor" + "skip", "mark." + "skip")


def test_plt_011_no_test_is_skipped() -> None:
    found = [
        path.name
        for path in sorted((BACKEND_DIR / "tests").glob("*.py"))
        if any(word in path.read_text(encoding="utf-8") for word in SKIP_WORDS)
    ]
    assert found == []


class _Item:
    def __init__(self, fixtures: tuple[str, ...], marked: tuple[str, ...]) -> None:
        self.nodeid = "probe"
        self.fixturenames = fixtures
        self._marked = marked

    def get_closest_marker(self, name: str) -> object:
        return object() if name in self._marked else None


@pytest.mark.parametrize(
    "fixture", ["semgrep_rules", "osv_program", "trivy_program", "online"]
)
def test_plt_011_network_test_without_the_marker_is_refused(fixture: str) -> None:
    pytest_collection_modifyitems([_Item((fixture,), marked=("network", "container"))])
    with pytest.raises(pytest.UsageError, match="network"):
        pytest_collection_modifyitems([_Item((fixture,), marked=("container",))])


@pytest.mark.parametrize("fixture", ["stack_up", "built_images"])
def test_plt_018_container_test_without_the_marker_is_refused(fixture: str) -> None:
    pytest_collection_modifyitems([_Item((fixture,), marked=("network", "container"))])
    with pytest.raises(pytest.UsageError, match="container"):
        pytest_collection_modifyitems([_Item((fixture,), marked=("network",))])


def test_plt_018_ci_never_deselects_the_container_tests() -> None:
    """The backend job's only pytest run has no -m, -k or deselection (as above)."""
    test_plt_011_ci_never_deselects_the_network_tests()
    assert CONTAINER_MARKER in PYTEST_TABLE["ini_options"]["markers"]
