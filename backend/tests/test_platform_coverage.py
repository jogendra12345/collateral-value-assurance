"""Tests for specs/platform/spec.md: PLT-011 coverage measured, overall gate.

The gate runs on a temporary copy with its own small `src/cva` and tests, never on
the real tree. Pragma comments are built when the test runs, so this file does not
hold one.
"""

import re
import shutil
import subprocess
import tomllib
from pathlib import Path

import pytest
from hooked_repo import BACKEND_DIR, REPO_DIR, clean_env

PYTEST_TABLE = {"ini_options": {"addopts": ["--cov", "--cov-report=term-missing"]}}
COVERAGE_TABLE = {
    "run": {"source_pkgs": ["cva"], "branch": True},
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
        for path in (root / "src" / "cva").rglob("*.py")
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


@pytest.mark.parametrize("comment", PRAGMA_FORMS)
def test_plt_011_each_pragma_form_is_detected(tmp_path: Path, comment: str) -> None:
    probe = tmp_path / "src" / "cva" / "domain" / "probe.py"
    probe.parent.mkdir(parents=True)
    probe.write_text(f"x = 1  {comment}\n", encoding="utf-8")
    assert _files_with_pragmas(tmp_path) == ["src/cva/domain/probe.py"]


def _gate_env() -> dict[str, str]:
    """No coverage settings from the outer, measured run."""
    return {
        key: value
        for key, value in clean_env().items()
        if not key.upper().startswith(("COV_", "COVERAGE"))
    }


def _uv(copy: Path, *args: str) -> subprocess.CompletedProcess[str]:
    uv = shutil.which("uv")
    assert uv is not None, "uv must be on PATH"
    return subprocess.run(
        [uv, *args],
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
    result = _uv(copy, "sync", "--locked")
    assert result.returncode == 0, result.stderr
    return copy


def _lines_module(covered: int, missed: int) -> str:
    """`covered` statements run on import (the `def` is one), `missed` never run."""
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


def _run_gate(copy: Path, module: str) -> tuple[int, str]:
    (copy / "src" / "cva" / "probe.py").write_text(module, encoding="utf-8")
    (copy / "tests" / "test_probe.py").write_text(
        "def test_probe() -> None:\n    import cva.probe\n\n    assert cva.probe\n",
        encoding="utf-8",
    )
    result = _uv(copy, "run", "pytest", "-p", "no:cacheprovider")
    return result.returncode, result.stdout + result.stderr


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
