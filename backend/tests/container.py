"""Runs make, docker and docker compose for the container tests (PLT-016 to PLT-020).

Programs are called by their literal names, with no shell.
"""

import os
import subprocess
from pathlib import Path

from hooked_repo import REPO_DIR, clean_env

SMOKE_PROJECT = "cva-smoke"


# A run under `make check` must not pass make's own state to the tests' make.
OUTER_MAKE = ("MAKELEVEL", "MAKEFLAGS", "MFLAGS", "MAKEOVERRIDES")


def _env(project: str | None = None) -> dict[str, str]:
    env = {k: v for k, v in clean_env().items() if k not in OUTER_MAKE}
    if project is not None:
        env["COMPOSE_PROJECT_NAME"] = project
    return env


def make(
    *args: str, cwd: Path = REPO_DIR, project: str | None = None
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["make", *args],
        cwd=cwd,
        env=_env(project),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )


def docker(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["docker", *args],
        cwd=cwd,
        env=_env(),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )


def compose(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["docker", "compose", "-f", "deploy/compose.yaml", *args],
        cwd=cwd,
        env=_env(SMOKE_PROJECT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )


def copy_repository(dest: Path) -> None:
    """The repository's tracked and new files, without ignored ones (no secrets)."""
    listed = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
        cwd=REPO_DIR,
        capture_output=True,
        check=True,
    ).stdout.decode("utf-8")
    for relative in filter(None, listed.split("\0")):
        source = REPO_DIR / relative
        if not source.is_file():
            continue
        target = dest / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(source.read_bytes())
        if os.access(source, os.X_OK):
            target.chmod(0o755)
