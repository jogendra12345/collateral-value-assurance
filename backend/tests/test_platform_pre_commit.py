"""Tests for specs/platform/spec.md: PLT-007 pre-commit hooks.

The commit tests run in the temporary git repository of `hooked_repo.py`, never in
the real repository.
"""

from pathlib import Path

import pytest
import yaml
from hooked_repo import CONFIG, REPO_DIR, commit, hook_line

HOOKS = {
    "ruff-check": ("ruff check", "uv run --directory backend ruff check"),
    "ruff-format": (
        "ruff format --check",
        "uv run --directory backend ruff format --check",
    ),
    "mypy": ("mypy", "uv run --directory backend mypy"),
    "lint-imports": ("lint-imports", "uv run --directory backend lint-imports"),
}
FRONTEND_HOOKS = {
    "frontend-eslint": ("frontend eslint", "npm --prefix frontend run lint"),
    "frontend-prettier": (
        "frontend prettier --check",
        "npm --prefix frontend run format:check",
    ),
    "frontend-typecheck": (
        "frontend typecheck",
        "npm --prefix frontend run typecheck",
    ),
}
SYNTHETIC_HOOKS = {
    "synthetic-ruff-check": (
        "synthetic ruff check",
        "uv run --directory synthetic ruff check",
    ),
    "synthetic-ruff-format": (
        "synthetic ruff format --check",
        "uv run --directory synthetic ruff format --check",
    ),
    "synthetic-mypy": (
        "synthetic mypy",
        "uv run --directory synthetic mypy",
    ),
}
FRONTEND_PROBE = "frontend/app/probe.ts"


def test_plt_007_config_has_exactly_the_local_hooks() -> None:
    config = yaml.safe_load((REPO_DIR / CONFIG).read_text(encoding="utf-8"))
    local = [repo for repo in config["repos"] if repo["repo"] == "local"]
    assert local == [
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
            ]
            + [
                {
                    "id": hook_id,
                    "name": name,
                    "entry": entry,
                    "language": "system",
                    "pass_filenames": False,
                    "files": "^frontend/",
                }
                for hook_id, (name, entry) in FRONTEND_HOOKS.items()
            ]
            + [
                {
                    "id": hook_id,
                    "name": name,
                    "entry": entry,
                    "language": "system",
                    "pass_filenames": False,
                    "files": "^synthetic/",
                }
                for hook_id, (name, entry) in SYNTHETIC_HOOKS.items()
            ],
        }
    ]


def test_plt_007_clean_commit_is_made(repo: Path) -> None:
    made, output = commit(
        repo, "backend/src/cva/domain/probe.py", '"""Probe."""\n\nx: int = 1\n'
    )
    assert made, output
    for name, _ in HOOKS.values():
        assert hook_line(output, name).endswith("Passed"), output
    for name, _ in FRONTEND_HOOKS.values():
        assert hook_line(output, name).endswith("Skipped"), output


def test_plt_007_clean_frontend_commit_runs_the_frontend_hooks(repo: Path) -> None:
    made, output = commit(repo, FRONTEND_PROBE, "export const x = 1;\n")
    assert made, output
    for name, _ in FRONTEND_HOOKS.values():
        assert hook_line(output, name).endswith("Passed"), output


@pytest.mark.parametrize(
    ("text", "failing", "passing"),
    [
        ("export const x: any = 1;\n", "frontend eslint", "frontend typecheck"),
        ("export const x=1;\n", "frontend prettier --check", "frontend eslint"),
        (
            'export const x: number = "one";\n',
            "frontend typecheck",
            "frontend prettier --check",
        ),
    ],
    ids=["lint-error", "format-error", "type-error"],
)
def test_plt_007_frontend_error_blocks_the_commit(
    repo: Path, text: str, failing: str, passing: str
) -> None:
    made, output = commit(repo, FRONTEND_PROBE, text)
    assert not made, output
    assert hook_line(output, failing).endswith("Failed"), output
    assert hook_line(output, passing).endswith("Passed"), output


def test_plt_007_lint_error_blocks_the_commit(repo: Path) -> None:
    made, output = commit(
        repo, "backend/src/cva/domain/probe.py", '"""Probe."""\n\nimport os\n'
    )
    assert not made, output
    assert hook_line(output, "ruff check").endswith("Failed"), output


def test_plt_007_type_error_in_domain_blocks_the_commit(repo: Path) -> None:
    made, output = commit(
        repo,
        "backend/src/cva/domain/probe.py",
        '"""Probe."""\n\nx: int = "not an int"\n',
    )
    assert not made, output
    assert hook_line(output, "mypy").endswith("Failed"), output
    assert hook_line(output, "ruff check").endswith("Passed"), output


def test_plt_007_format_error_blocks_the_commit(repo: Path) -> None:
    made, output = commit(
        repo, "backend/src/cva/domain/probe.py", '"""Probe."""\n\nx: int=1\n'
    )
    assert not made, output
    assert hook_line(output, "ruff format --check").endswith("Failed"), output
    assert hook_line(output, "ruff check").endswith("Passed"), output


def test_plt_007_forbidden_import_between_layers_blocks_the_commit(
    repo: Path,
) -> None:
    made, output = commit(
        repo,
        "backend/src/cva/domain/probe.py",
        '"""Probe."""\n\nimport cva.adapters\n\nNAME = cva.adapters.__name__\n',
    )
    assert not made, output
    assert hook_line(output, "lint-imports").endswith("Failed"), output
    assert hook_line(output, "ruff check").endswith("Passed"), output
    assert hook_line(output, "mypy").endswith("Passed"), output
