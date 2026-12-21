"""Tests for specs/platform/spec.md: PLT-004 layer import rules.

The rules between `cva` layers, checked by the import-linter contracts.

Tests that add an import work on a temporary copy of `src/cva`, never on the real tree.
"""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]
WIRING = Path("interfaces") / "platform" / "wiring.py"


def _lint_imports(cwd: Path, src_dir: Path) -> subprocess.CompletedProcess[str]:
    lint_imports = shutil.which("lint-imports")
    assert lint_imports is not None, (
        "lint-imports must be on PATH (run the tests with `uv run pytest`)"
    )
    env = {**os.environ, "PYTHONPATH": str(src_dir)}
    return subprocess.run(
        [lint_imports, "--no-cache", "--no-logo", str(cwd / "pyproject.toml")],
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.fixture
def tree_copy(tmp_path: Path) -> Path:
    """A temporary copy of `backend/pyproject.toml` and `backend/src/cva`."""
    shutil.copy(BACKEND_DIR / "pyproject.toml", tmp_path / "pyproject.toml")
    shutil.copytree(
        BACKEND_DIR / "src" / "cva",
        tmp_path / "src" / "cva",
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    return tmp_path


def _add_module(tree: Path, relative_path: Path, import_line: str) -> None:
    path = tree / "src" / "cva" / relative_path
    text = path.read_text(encoding="utf-8") if path.exists() else '"""Test module."""\n'
    path.write_text(f"{text}{import_line}\n", encoding="utf-8")


def test_plt_004_current_tree_keeps_every_contract() -> None:
    result = _lint_imports(BACKEND_DIR, BACKEND_DIR / "src")
    assert result.returncode == 0, result.stdout + result.stderr
    assert "Contracts: 5 kept, 0 broken." in result.stdout


def test_plt_004_unchanged_copy_keeps_every_contract(tree_copy: Path) -> None:
    result = _lint_imports(tree_copy, tree_copy / "src")
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize(
    ("module", "import_line"),
    [
        (Path("domain") / "bad.py", "import cva.ports"),
        (Path("domain") / "bad.py", "import cva.application"),
        (Path("domain") / "bad.py", "import cva.adapters"),
        (Path("domain") / "bad.py", "import cva.interfaces"),
        (Path("ports") / "bad.py", "import cva.application"),
        (Path("ports") / "bad.py", "import cva.adapters"),
        (Path("ports") / "bad.py", "import cva.interfaces"),
        (Path("application") / "bad.py", "import cva.adapters"),
        (Path("application") / "bad.py", "import cva.interfaces"),
        (Path("adapters") / "bad.py", "import cva.application"),
        (Path("adapters") / "bad.py", "import cva.interfaces"),
        (Path("interfaces") / "bad.py", "import cva.adapters"),
        (
            Path("interfaces") / "platform" / "other.py",
            "from cva.adapters import __name__ as _",
        ),
    ],
)
def test_plt_004_forbidden_import_between_layers_is_caught(
    tree_copy: Path, module: Path, import_line: str
) -> None:
    _add_module(tree_copy, module, import_line)
    result = _lint_imports(tree_copy, tree_copy / "src")
    assert result.returncode != 0, result.stdout
    assert "BROKEN" in result.stdout


def test_plt_004_wiring_may_import_adapters(tree_copy: Path) -> None:
    _add_module(tree_copy, WIRING, "import cva.adapters")
    result = _lint_imports(tree_copy, tree_copy / "src")
    assert result.returncode == 0, result.stdout + result.stderr


def test_plt_004_wiring_may_import_an_adapters_submodule(tree_copy: Path) -> None:
    _add_module(tree_copy, Path("adapters") / "simulated_example.py", "")
    _add_module(tree_copy, WIRING, "import cva.adapters.simulated_example")
    result = _lint_imports(tree_copy, tree_copy / "src")
    assert result.returncode == 0, result.stdout + result.stderr


def test_plt_004_platform_package_init_may_not_import_adapters(tree_copy: Path) -> None:
    _add_module(
        tree_copy,
        Path("interfaces") / "platform" / "__init__.py",
        "import cva.adapters",
    )
    result = _lint_imports(tree_copy, tree_copy / "src")
    assert result.returncode != 0, result.stdout
    assert "BROKEN" in result.stdout


def test_plt_004_allowed_imports_between_layers_keep_the_contracts(
    tree_copy: Path,
) -> None:
    _add_module(tree_copy, Path("ports") / "ok.py", "import cva.domain")
    _add_module(
        tree_copy, Path("application") / "ok.py", "import cva.domain\nimport cva.ports"
    )
    _add_module(
        tree_copy, Path("adapters") / "ok.py", "import cva.domain\nimport cva.ports"
    )
    _add_module(
        tree_copy,
        Path("interfaces") / "ok.py",
        "import cva.application\nimport cva.domain\nimport cva.ports",
    )
    result = _lint_imports(tree_copy, tree_copy / "src")
    assert result.returncode == 0, result.stdout + result.stderr
