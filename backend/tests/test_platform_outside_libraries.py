"""Tests for specs/platform/spec.md: PLT-004 layer import rules.

The outside-library rules (D-21), checked by the import check in `import_rules.py`.

Tests that add an import work on a temporary copy of `src/cva`, never on the real tree.
"""

import shutil
from pathlib import Path

import pytest
from import_rules import LAYERS, forbidden_outside_imports_in_tree

CVA_DIR = Path(__file__).resolve().parents[1] / "src" / "cva"


@pytest.fixture
def cva_copy(tmp_path: Path) -> Path:
    """A temporary copy of `backend/src/cva`."""
    copy = tmp_path / "cva"
    shutil.copytree(CVA_DIR, copy, ignore=shutil.ignore_patterns("__pycache__"))
    return copy


def _add_module(cva_root: Path, relative_path: str, source: str) -> None:
    module = cva_root / relative_path
    module.parent.mkdir(parents=True, exist_ok=True)
    module.write_text(source, encoding="utf-8")


def test_plt_004_current_tree_imports_only_allowed_outside_libraries() -> None:
    assert forbidden_outside_imports_in_tree(CVA_DIR) == set()


def test_plt_004_unchanged_copy_imports_only_allowed_outside_libraries(
    cva_copy: Path,
) -> None:
    assert forbidden_outside_imports_in_tree(cva_copy) == set()


def test_plt_004_every_layer_has_a_rule() -> None:
    assert set(LAYERS) == {"domain", "ports", "application", "adapters", "interfaces"}


@pytest.mark.parametrize(
    ("relative_path", "source", "library"),
    [
        ("domain/probe.py", "import pydantic\n", "pydantic"),
        ("domain/benchmark/probe.py", "from fastapi import APIRouter\n", "fastapi"),
        (
            "domain/probe.py",
            "def f() -> None:\n    import sqlalchemy.orm\n",
            "sqlalchemy",
        ),
        ("ports/probe.py", "import pydantic\n", "pydantic"),
        ("ports/probe.py", "from sqlalchemy import select\n", "sqlalchemy"),
        (
            "ports/probe.py",
            "from typing import TYPE_CHECKING\nif TYPE_CHECKING:\n    import fastapi\n",
            "fastapi",
        ),
        ("application/probe.py", "import fastapi\n", "fastapi"),
        ("application/probe.py", "from sqlalchemy.orm import Session\n", "sqlalchemy"),
        ("application/probe.py", "import celery\n", "celery"),
        ("application/review/probe.py", "from boto3 import client\n", "boto3"),
    ],
)
def test_plt_004_forbidden_outside_library_is_caught(
    cva_copy: Path, relative_path: str, source: str, library: str
) -> None:
    _add_module(cva_copy, relative_path, source)
    module = (cva_copy / relative_path).relative_to(cva_copy).as_posix()
    assert forbidden_outside_imports_in_tree(cva_copy) == {(module, library)}


@pytest.mark.parametrize(
    ("relative_path", "source"),
    [
        ("application/probe.py", "from pydantic import BaseModel\n"),
        ("adapters/probe.py", "import fastapi\nfrom sqlalchemy import select\n"),
        (
            "interfaces/probe.py",
            "from fastapi import APIRouter\nimport sqlalchemy.orm\n",
        ),
        ("domain/probe.py", "from __future__ import annotations\nimport decimal\n"),
        ("ports/probe.py", "from cva.domain import x\nfrom . import clock\n"),
        ("application/probe.py", "import cva.ports\nfrom .. import domain\n"),
    ],
)
def test_plt_004_allowed_outside_library_passes(
    cva_copy: Path, relative_path: str, source: str
) -> None:
    _add_module(cva_copy, relative_path, source)
    assert forbidden_outside_imports_in_tree(cva_copy) == set()
