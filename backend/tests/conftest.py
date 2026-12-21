"""Shared fixtures for the backend tests."""

from collections.abc import Iterator
from pathlib import Path

import hooked_repo as hooks
import pytest


@pytest.fixture(scope="session")
def hooked_repo(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """One temporary git repository with the hooks installed (PLT-007, PLT-008)."""
    repo = tmp_path_factory.mktemp("repo")
    hooks.build(repo)
    return repo


@pytest.fixture
def repo(hooked_repo: Path) -> Iterator[Path]:
    """The hooked repository, reset to its last commit after each test."""
    yield hooked_repo
    hooks.reset(hooked_repo)
