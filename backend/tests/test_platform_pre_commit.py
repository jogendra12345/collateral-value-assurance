"""Tests for specs/platform/spec.md: PLT-007 pre-commit hooks.

The commit tests run in the temporary git repository of `hooked_repo.py`, never in
the real repository.
"""

from pathlib import Path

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


def test_plt_007_config_has_exactly_the_four_backend_hooks() -> None:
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
