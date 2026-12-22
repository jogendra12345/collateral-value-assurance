"""A temporary git repository with the pre-commit hooks installed (PLT-007, PLT-008).

It holds a copy of `.pre-commit-config.yaml`, `.gitignore`, `backend/` and the
frontend's own files, with the frontend installed from its lock file; never the real
repository.
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_DIR = BACKEND_DIR.parent
CONFIG = ".pre-commit-config.yaml"
BACKEND_ITEMS = (
    "pyproject.toml",
    "uv.lock",
    ".python-version",
    "src",
    "tests",
    "tools",
)
IGNORE = shutil.ignore_patterns(
    "__pycache__", ".pytest_cache", ".mypy_cache", ".import_linter_cache", ".venv"
)
# Generated or installed in the copy, never copied (PLT-007).
FRONTEND_IGNORE = shutil.ignore_patterns(
    "node_modules", ".next", "coverage", "next-env.d.ts", "*.tsbuildinfo"
)


def clean_env() -> dict[str, str]:
    """The environment without the outer venv or git variables of a running hook."""
    return {
        key: value
        for key, value in os.environ.items()
        if key != "VIRTUAL_ENV" and not key.startswith("GIT_")
    }


def _options(repo: Path) -> dict[str, Any]:
    return {
        "cwd": repo,
        "env": clean_env(),
        "capture_output": True,
        "text": True,
        "encoding": "utf-8",
        "errors": "replace",
        "check": False,
    }


def git(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", *args], **_options(repo))


def uv(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["uv", *args], **_options(repo))


def npm_ci(repo: Path) -> subprocess.CompletedProcess[str]:
    """`npm ci` in the copy's frontend/ (npm is a .cmd script on Windows)."""
    options = {**_options(repo), "cwd": repo / "frontend"}
    if sys.platform == "win32":
        return subprocess.run(["cmd", "/c", "npm", "ci", "--prefer-offline"], **options)
    return subprocess.run(["npm", "ci", "--prefer-offline"], **options)


def head(repo: Path) -> str:
    return git(repo, "rev-parse", "HEAD").stdout.strip()


def build(repo: Path) -> None:
    """Copy the files, install the hooks and make one base commit."""
    assert shutil.which("uv") is not None, "uv must be on PATH"
    shutil.copy(REPO_DIR / CONFIG, repo / CONFIG)
    shutil.copy(REPO_DIR / ".gitignore", repo / ".gitignore")
    (repo / "backend").mkdir()
    for item in BACKEND_ITEMS:
        source = BACKEND_DIR / item
        if source.is_dir():
            shutil.copytree(source, repo / "backend" / item, ignore=IGNORE)
        else:
            shutil.copy(source, repo / "backend" / item)
    shutil.copytree(REPO_DIR / "frontend", repo / "frontend", ignore=FRONTEND_IGNORE)
    installed = npm_ci(repo)
    assert installed.returncode == 0, installed.stdout + installed.stderr
    for args in (
        ("init", "--quiet"),
        ("config", "user.name", "Hook test"),
        ("config", "user.email", "hook-test@example.invalid"),
        ("config", "core.autocrlf", "false"),
    ):
        assert git(repo, *args).returncode == 0
    for command in (
        ("sync", "--directory", "backend", "--locked", "--quiet"),
        ("run", "--directory", "backend", "pre-commit", "install"),
    ):
        result = uv(repo, *command)
        assert result.returncode == 0, result.stdout + result.stderr
    assert git(repo, "add", "-A").returncode == 0
    base = git(repo, "commit", "--quiet", "--no-verify", "-m", "base")
    assert base.returncode == 0, base.stdout + base.stderr


def reset(repo: Path) -> None:
    git(repo, "reset", "--quiet", "--hard", "HEAD")
    git(repo, "clean", "--quiet", "-fd")


def commit(repo: Path, relative_path: str, content: str) -> tuple[bool, str]:
    """Stage one new file and commit; returns (commit made, hook output)."""
    path = repo / relative_path
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8", newline="\n")
    assert git(repo, "add", relative_path).returncode == 0
    before = head(repo)
    result = git(repo, "commit", "-m", f"add {relative_path}")
    return head(repo) != before, result.stdout + result.stderr


def hook_line(output: str, name: str) -> str:
    return next(line for line in output.splitlines() if line.startswith(name + "."))
