"""Tests for specs/platform/spec.md: PLT-001 backend project, PLT-002 layer packages."""

import ast
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

import cva.adapters
import cva.application
import cva.domain
import cva.interfaces
import cva.ports

BACKEND_DIR = Path(__file__).resolve().parents[1]
CVA_DIR = BACKEND_DIR / "src" / "cva"
LAYERS = ("domain", "application", "ports", "adapters", "interfaces")
# Literal imports (PLT-014: no import by a computed name); checked against the folders.
LAYER_MODULES = {
    "domain": cva.domain,
    "application": cva.application,
    "ports": cva.ports,
    "adapters": cva.adapters,
    "interfaces": cva.interfaces,
}


def test_plt_001_tests_run_on_python_3_12() -> None:
    assert sys.version_info[:2] == (3, 12)


def test_plt_001_pyproject_pins_python_3_12() -> None:
    pyproject = tomllib.loads(
        (BACKEND_DIR / "pyproject.toml").read_text(encoding="utf-8")
    )
    assert pyproject["project"]["name"] == "cva"
    assert pyproject["project"]["requires-python"] == "==3.12.*"
    assert pyproject["project"]["dependencies"] == [
        "alembic==1.20.1",
        "fastapi==0.168.1",
        "prometheus-client==0.27.0",
        "psycopg[binary]==3.3.10",
        "pydantic==2.14.4",
        "sqlalchemy==2.0.59",
        "uvicorn==0.57.0",
    ]
    dev_dependencies = pyproject["dependency-groups"]["dev"]
    assert [
        requirement.split(">")[0].split("=")[0] for requirement in dev_dependencies
    ] == [
        "bandit",
        "httpx2",
        "import-linter",
        "mypy",
        "pip-audit",
        "pre-commit",
        "pytest",
        "pytest-cov",
        "pyyaml",
        "ruff",
        "testcontainers",
        "types-pyyaml",
    ]
    python_version = (
        (BACKEND_DIR / ".python-version").read_text(encoding="utf-8").strip()
    )
    assert python_version == "3.12"


def test_plt_001_lock_file_is_up_to_date() -> None:
    assert shutil.which("uv") is not None, (
        "uv must be on PATH (run the tests with `uv run pytest`)"
    )
    assert (BACKEND_DIR / "uv.lock").is_file()
    result = subprocess.run(
        ["uv", "lock", "--check"],
        cwd=BACKEND_DIR,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("layer", LAYERS)
def test_plt_002_every_layer_package_imports(layer: str) -> None:
    assert LAYER_MODULES[layer].__name__ == f"cva.{layer}"


def test_plt_002_literal_imports_match_the_layer_folders() -> None:
    assert set(LAYER_MODULES) == set(LAYERS) == _packages_directly_under(CVA_DIR)


def _packages_directly_under(root: Path) -> set[str]:
    return {
        path.name
        for path in root.iterdir()
        if path.is_dir() and path.name != "__pycache__"
    }


def _make_cva_tree(root: Path) -> None:
    (root / "__init__.py").write_text("", encoding="utf-8")
    for layer in LAYERS:
        (root / layer).mkdir()


def _python_modules_directly_under(root: Path) -> set[str]:
    return {path.name for path in root.glob("*.py") if path.name != "__init__.py"}


def _holds_only_a_docstring(path: Path) -> bool:
    body = ast.parse(path.read_text(encoding="utf-8")).body
    return (
        len(body) == 1
        and isinstance(body[0], ast.Expr)
        and isinstance(body[0].value, ast.Constant)
        and isinstance(body[0].value.value, str)
    )


@pytest.fixture
def cva_copy(tmp_path: Path) -> Path:
    """A temporary copy of `backend/src/cva`."""
    copy = tmp_path / "cva"
    shutil.copytree(CVA_DIR, copy, ignore=shutil.ignore_patterns("__pycache__"))
    return copy


def test_plt_002_no_python_module_directly_under_cva() -> None:
    assert _python_modules_directly_under(CVA_DIR) == set()


def test_plt_002_cva_init_holds_only_a_docstring() -> None:
    assert _holds_only_a_docstring(CVA_DIR / "__init__.py")


def test_plt_002_module_directly_under_cva_is_detected(cva_copy: Path) -> None:
    (cva_copy / "main.py").write_text(
        '"""Entry point."""\nimport cva.adapters\n', encoding="utf-8"
    )
    assert _python_modules_directly_under(cva_copy) == {"main.py"}


def test_plt_002_code_in_cva_init_is_detected(cva_copy: Path) -> None:
    init = cva_copy / "__init__.py"
    init.write_text(
        init.read_text(encoding="utf-8") + "import cva.adapters\n", encoding="utf-8"
    )
    assert not _holds_only_a_docstring(init)


def test_plt_002_plain_file_under_cva_is_allowed(cva_copy: Path) -> None:
    (cva_copy / "py.typed").write_text("", encoding="utf-8")
    assert _python_modules_directly_under(cva_copy) == set()
    assert _packages_directly_under(cva_copy) == set(LAYERS)
    assert _holds_only_a_docstring(cva_copy / "__init__.py")


def test_plt_002_cva_contains_exactly_the_five_layers() -> None:
    assert _packages_directly_under(CVA_DIR) == set(LAYERS)


def test_plt_002_plain_file_under_cva_is_not_a_package(tmp_path: Path) -> None:
    _make_cva_tree(tmp_path)
    (tmp_path / "py.typed").write_text("", encoding="utf-8")
    assert _packages_directly_under(tmp_path) == set(LAYERS)


def test_plt_002_extra_package_under_cva_is_detected(tmp_path: Path) -> None:
    _make_cva_tree(tmp_path)
    (tmp_path / "benchmark").mkdir()
    assert _packages_directly_under(tmp_path) != set(LAYERS)


@pytest.mark.parametrize("layer", LAYERS)
def test_plt_002_every_layer_has_a_readme(layer: str) -> None:
    readme = CVA_DIR / layer / "README.md"
    assert readme.is_file()
    assert readme.read_text(encoding="utf-8").strip()
