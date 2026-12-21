"""Tests for specs/platform/spec.md: PLT-007 pre-commit hooks.

The commit tests run in a temporary git repository holding a copy of
`.pre-commit-config.yaml` and `backend/`, never in the real repository.
"""

import os
import shutil
import subprocess
from collections.abc import Iterator
from pathlib import Path

import pytest
import yaml

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_DIR = BACKEND_DIR.parent
CONFIG = ".pre-commit-config.yaml"
HOOKS = {
    "ruff-check": ("ruff check", "uv run --directory backend ruff check"),
    "ruff-format": (
        "ruff format --check",
        "uv run --directory backend ruff format --check",
    ),
    "mypy": ("mypy", "uv run --directory backend mypy"),
    "lint-imports": ("lint-imports", "uv run --directory backend lint-imports"),
}
BACKEND_ITEMS = ("pyproject.toml", "uv.lock", ".python-version", "src", "tests")
IGNORE = shutil.ignore_patterns(
    "__pycache__", ".pytest_cache", ".mypy_cache", ".import_linter_cache", ".venv"
)


def test_plt_007_config_has_exactly_the_four_backend_hooks() -> None:
    config = yaml.safe_load((REPO_DIR / CONFIG).read_text(encoding="utf-8"))
    assert config == {
        "repos": [
            {
                "repo": "local",
                "hooks": [
                    {
                        "id": hook_id,
                        "name": name,
                        "entry": entry,
                        "language": "system",
                        "pass_filenames": False,
                        "always_run": True,
                    }
                    for hook_id, (name, entry) in HOOKS.items()
                ],
            }
        ]
    }


def _clean_env() -> dict[str, str]:
    """The environment without the outer venv or git variables of a running hook."""
    return {
        key: value
        for key, value in os.environ.items()
        if key != "VIRTUAL_ENV" and not key.startswith("GIT_")
    }


def _run(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        list(args),
        cwd=repo,
        env=_clean_env(),
        capture_output=True,
        text=True,
        check=False,
    )


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    git = shutil.which("git")
    assert git is not None
    result = _run(repo, git, *args)
    return result


def _head(repo: Path) -> str:
    return _git(repo, "rev-parse", "HEAD").stdout.strip()


@pytest.fixture(scope="module")
def hooked_repo(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A temporary git repository with the hooks installed and one base commit."""
    uv = shutil.which("uv")
    assert uv is not None, "uv must be on PATH"
    repo = tmp_path_factory.mktemp("repo")
    shutil.copy(REPO_DIR / CONFIG, repo / CONFIG)
    shutil.copy(REPO_DIR / ".gitignore", repo / ".gitignore")
    (repo / "backend").mkdir()
    for item in BACKEND_ITEMS:
        source = BACKEND_DIR / item
        if source.is_dir():
            shutil.copytree(source, repo / "backend" / item, ignore=IGNORE)
        else:
            shutil.copy(source, repo / "backend" / item)
    for args in (
        ("init", "--quiet"),
        ("config", "user.name", "PLT-007 test"),
        ("config", "user.email", "plt-007@example.invalid"),
        ("config", "core.autocrlf", "false"),
    ):
        assert _git(repo, *args).returncode == 0
    for command in (
        (uv, "sync", "--directory", "backend", "--locked", "--quiet"),
        (uv, "run", "--directory", "backend", "pre-commit", "install"),
    ):
        result = _run(repo, *command)
        assert result.returncode == 0, result.stdout + result.stderr
    assert _git(repo, "add", "-A").returncode == 0
    base = _git(repo, "commit", "--quiet", "--no-verify", "-m", "base")
    assert base.returncode == 0, base.stdout + base.stderr
    return repo


@pytest.fixture
def repo(hooked_repo: Path) -> Iterator[Path]:
    """The hooked repository, reset to its last commit after each test."""
    yield hooked_repo
    _git(hooked_repo, "reset", "--quiet", "--hard", "HEAD")
    _git(hooked_repo, "clean", "--quiet", "-fd")


def _commit(repo: Path, relative_path: str, source: str) -> tuple[bool, str]:
    """Stage one new file and commit; returns (commit made, hook output)."""
    path = repo / relative_path
    path.write_text(source, encoding="utf-8", newline="\n")
    assert _git(repo, "add", relative_path).returncode == 0
    before = _head(repo)
    result = _git(repo, "commit", "-m", f"add {relative_path}")
    return _head(repo) != before, result.stdout + result.stderr


def _hook_line(output: str, name: str) -> str:
    return next(line for line in output.splitlines() if line.startswith(name + "."))


def test_plt_007_clean_commit_is_made(repo: Path) -> None:
    made, output = _commit(
        repo, "backend/src/cva/domain/probe.py", '"""Probe."""\n\nx: int = 1\n'
    )
    assert made, output
    for name, _ in HOOKS.values():
        assert _hook_line(output, name).endswith("Passed"), output


def test_plt_007_lint_error_blocks_the_commit(repo: Path) -> None:
    made, output = _commit(
        repo, "backend/src/cva/domain/probe.py", '"""Probe."""\n\nimport os\n'
    )
    assert not made, output
    assert _hook_line(output, "ruff check").endswith("Failed"), output


def test_plt_007_type_error_in_domain_blocks_the_commit(repo: Path) -> None:
    made, output = _commit(
        repo,
        "backend/src/cva/domain/probe.py",
        '"""Probe."""\n\nx: int = "not an int"\n',
    )
    assert not made, output
    assert _hook_line(output, "mypy").endswith("Failed"), output
    assert _hook_line(output, "ruff check").endswith("Passed"), output


def test_plt_007_format_error_blocks_the_commit(repo: Path) -> None:
    made, output = _commit(
        repo, "backend/src/cva/domain/probe.py", '"""Probe."""\n\nx: int=1\n'
    )
    assert not made, output
    assert _hook_line(output, "ruff format --check").endswith("Failed"), output
    assert _hook_line(output, "ruff check").endswith("Passed"), output


def test_plt_007_forbidden_import_between_layers_blocks_the_commit(
    repo: Path,
) -> None:
    made, output = _commit(
        repo,
        "backend/src/cva/domain/probe.py",
        '"""Probe."""\n\nimport cva.adapters\n\nNAME = cva.adapters.__name__\n',
    )
    assert not made, output
    assert _hook_line(output, "lint-imports").endswith("Failed"), output
    assert _hook_line(output, "ruff check").endswith("Passed"), output
    assert _hook_line(output, "mypy").endswith("Passed"), output
