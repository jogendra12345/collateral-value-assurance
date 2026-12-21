"""Tests for specs/platform/spec.md: PLT-001 backend project, PLT-002 layer packages."""

import importlib
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]
CVA_DIR = BACKEND_DIR / "src" / "cva"
LAYERS = ("domain", "application", "ports", "adapters", "interfaces")


def test_plt_001_tests_run_on_python_3_12() -> None:
    assert sys.version_info[:2] == (3, 12)


def test_plt_001_pyproject_pins_python_3_12() -> None:
    pyproject = tomllib.loads((BACKEND_DIR / "pyproject.toml").read_text(encoding="utf-8"))
    assert pyproject["project"]["name"] == "cva"
    assert pyproject["project"]["requires-python"] == "==3.12.*"
    assert pyproject["project"]["dependencies"] == []
    dev_dependencies = pyproject["dependency-groups"]["dev"]
    assert [requirement.split(">")[0].split("=")[0] for requirement in dev_dependencies] == ["pytest"]
    python_version = (BACKEND_DIR / ".python-version").read_text(encoding="utf-8").strip()
    assert python_version == "3.12"


def test_plt_001_lock_file_is_up_to_date() -> None:
    uv = shutil.which("uv")
    assert uv is not None, "uv must be on PATH (run the tests with `uv run pytest`)"
    assert (BACKEND_DIR / "uv.lock").is_file()
    result = subprocess.run(
        [uv, "lock", "--check"],
        cwd=BACKEND_DIR,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("layer", LAYERS)
def test_plt_002_every_layer_package_imports(layer: str) -> None:
    module = importlib.import_module(f"cva.{layer}")
    assert module.__name__ == f"cva.{layer}"


def _packages_directly_under(root: Path) -> set[str]:
    return {path.name for path in root.iterdir() if path.is_dir() and path.name != "__pycache__"}


def _make_cva_tree(root: Path) -> None:
    (root / "__init__.py").write_text("", encoding="utf-8")
    for layer in LAYERS:
        (root / layer).mkdir()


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
