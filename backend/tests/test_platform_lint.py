"""Tests for specs/platform/spec.md: PLT-005 lint, format and complexity (ruff).

Tests that add code work on a temporary copy, never on the real tree.
"""

import re
import shutil
import subprocess
import tomllib
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]
CODE_DIRS = ("src", "tests", "tools")
# Any suppression comment: per line, and per file with a `ruff:` or `flake8:`
# prefix. Ruff applies each of them.
NOQA = re.compile(r"#[^\n]*\bnoqa\b", re.IGNORECASE)
# Formatter suppressions that ruff format honours (fmt and yapf comments).
FORMAT_SUPPRESSION = re.compile(
    r"#\s*(?:fmt\s*:\s*(?:off|on|skip)|yapf\s*:\s*(?:disable|enable))\b",
    re.IGNORECASE,
)
RUFF_CONFIG_NAMES = ("ruff.toml", ".ruff.toml")


def _ruff(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    assert shutil.which("ruff") is not None, (
        "ruff must be on PATH (run the tests with `uv run pytest`)"
    )
    return subprocess.run(
        ["ruff", *args, "--no-cache"],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
    )


def _function_with_complexity(complexity: int) -> str:
    """A lint-clean function whose cyclomatic complexity is `complexity`."""
    branches = "".join(
        f"    if x == {n}:\n        return {n}\n" for n in range(1, complexity)
    )
    return f'"""Probe."""\n\n\ndef probe(x: int) -> int:\n{branches}    return 0\n'


def test_plt_005_ruff_configuration_matches_the_spec() -> None:
    pyproject = tomllib.loads(
        (BACKEND_DIR / "pyproject.toml").read_text(encoding="utf-8")
    )
    assert pyproject["tool"]["ruff"] == {
        "target-version": "py312",
        "lint": {
            "select": ["E", "W", "F", "I", "B", "UP", "C90"],
            "mccabe": {"max-complexity": 10},
            "flake8-bugbear": {"extend-immutable-calls": ["fastapi.Depends"]},
        },
    }


def test_plt_005_ruff_is_pinned_to_one_exact_version() -> None:
    pyproject = tomllib.loads(
        (BACKEND_DIR / "pyproject.toml").read_text(encoding="utf-8")
    )
    ruff = [r for r in pyproject["dependency-groups"]["dev"] if r.startswith("ruff")]
    assert len(ruff) == 1
    assert re.fullmatch(r"ruff==\d+\.\d+\.\d+", ruff[0])


def _files_matching(backend: Path, pattern: re.Pattern[str]) -> list[str]:
    return [
        path.relative_to(backend).as_posix()
        for directory in CODE_DIRS
        for path in sorted((backend / directory).rglob("*.py"))
        if pattern.search(path.read_text(encoding="utf-8"))
    ]


def _other_ruff_configs(backend: Path) -> list[str]:
    """Config files that would override `[tool.ruff]` in `backend/pyproject.toml`."""
    found = [backend / name for name in RUFF_CONFIG_NAMES]
    for directory in CODE_DIRS:
        for name in (*RUFF_CONFIG_NAMES, "pyproject.toml"):
            found.extend((backend / directory).rglob(name))
    return sorted(p.relative_to(backend).as_posix() for p in found if p.is_file())


def test_plt_005_code_has_no_noqa_comments() -> None:
    assert _files_matching(BACKEND_DIR, NOQA) == []


def test_plt_005_code_has_no_formatter_suppressions() -> None:
    assert _files_matching(BACKEND_DIR, FORMAT_SUPPRESSION) == []


def test_plt_005_ruff_is_configured_only_in_backend_pyproject() -> None:
    assert _other_ruff_configs(BACKEND_DIR) == []


def test_plt_005_current_tree_passes_ruff_check() -> None:
    result = _ruff(BACKEND_DIR, "check")
    assert result.returncode == 0, result.stdout + result.stderr


def test_plt_005_current_tree_passes_ruff_format_check() -> None:
    result = _ruff(BACKEND_DIR, "format", "--check")
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.fixture
def backend_copy(tmp_path: Path) -> Path:
    """A temporary copy of `pyproject.toml`, `src`, `tests` and `tools`."""
    shutil.copy(BACKEND_DIR / "pyproject.toml", tmp_path / "pyproject.toml")
    for directory in CODE_DIRS:
        shutil.copytree(
            BACKEND_DIR / directory,
            tmp_path / directory,
            ignore=shutil.ignore_patterns("__pycache__"),
        )
    return tmp_path


DEPENDS_DEFAULT = (
    '"""Probe."""\n\nfrom fastapi import Depends\n\n\n'
    "def get_thing() -> int:\n    return 1\n\n\n"
    "def route(thing: int = Depends(get_thing)) -> int:\n    return thing\n"
)
CALL_DEFAULT = (
    '"""Probe."""\n\n\nclass Thing:\n    pass\n\n\n'
    "def make() -> Thing:\n    return Thing()\n\n\n"
    "def route(thing: Thing = make()) -> Thing:\n    return thing\n"
)


def test_plt_005_fastapi_depends_default_passes(backend_copy: Path) -> None:
    (backend_copy / "src/cva/interfaces/probe.py").write_text(
        DEPENDS_DEFAULT, encoding="utf-8"
    )
    result = _ruff(backend_copy, "check", *CODE_DIRS)
    assert result.returncode == 0, result.stdout + result.stderr


def test_plt_005_other_call_in_a_default_is_caught(backend_copy: Path) -> None:
    (backend_copy / "src/cva/interfaces/probe.py").write_text(
        CALL_DEFAULT, encoding="utf-8"
    )
    result = _ruff(backend_copy, "check", *CODE_DIRS)
    assert result.returncode != 0
    assert "B008" in result.stdout


@pytest.mark.parametrize(
    "location", ["src/cva/domain/probe.py", "tests/probe.py", "tools/probe.py"]
)
def test_plt_005_complexity_11_is_caught(backend_copy: Path, location: str) -> None:
    (backend_copy / location).write_text(
        _function_with_complexity(11), encoding="utf-8"
    )
    result = _ruff(backend_copy, "check", *CODE_DIRS)
    assert result.returncode != 0
    assert "C901" in result.stdout


@pytest.mark.parametrize(
    "location", ["src/cva/domain/probe.py", "tests/probe.py", "tools/probe.py"]
)
def test_plt_005_complexity_10_passes(backend_copy: Path, location: str) -> None:
    (backend_copy / location).write_text(
        _function_with_complexity(10), encoding="utf-8"
    )
    result = _ruff(backend_copy, "check", *CODE_DIRS)
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize(
    "comment",
    [
        "# no" + "qa",
        "# no" + "qa: C901",
        "# ruff: no" + "qa",
        "# ruff: no" + "qa: C901",
        "# flake8: no" + "qa",
    ],
)
def test_plt_005_noqa_comment_is_detected(backend_copy: Path, comment: str) -> None:
    (backend_copy / "src/cva/domain/probe.py").write_text(
        f'"""Probe."""\n\nx = 1  {comment}\n', encoding="utf-8"
    )
    assert _files_matching(backend_copy, NOQA) == ["src/cva/domain/probe.py"]


@pytest.mark.parametrize(
    "comment",
    [
        "# fm" + "t: off",
        "# fm" + "t: on",
        "# fm" + "t: skip",
        "# ya" + "pf: disable",
        "# ya" + "pf: enable",
    ],
)
def test_plt_005_formatter_suppression_is_detected(
    backend_copy: Path, comment: str
) -> None:
    (backend_copy / "src/cva/domain/probe.py").write_text(
        f'"""Probe."""\n\nx = 1  {comment}\n', encoding="utf-8"
    )
    found = _files_matching(backend_copy, FORMAT_SUPPRESSION)
    assert found == ["src/cva/domain/probe.py"]


@pytest.mark.parametrize(
    "location",
    [
        "ruff.toml",
        ".ruff.toml",
        "src/cva/domain/ruff.toml",
        "tests/pyproject.toml",
        "tools/ruff.toml",
    ],
)
def test_plt_005_other_ruff_config_is_detected(
    backend_copy: Path, location: str
) -> None:
    (backend_copy / location).write_text("line-length = 120\n", encoding="utf-8")
    assert _other_ruff_configs(backend_copy) == [location]
