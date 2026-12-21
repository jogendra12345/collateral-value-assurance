"""Shared fixtures for the backend tests."""

from collections.abc import Iterator
from pathlib import Path

import hooked_repo as hooks
import osv_release
import pytest
import security_gate

# PLT-011: a test that uses one of these fixtures needs the network and must carry
# the `network` marker, so it can be deselected offline (never in CI).
NETWORK_FIXTURES = {"semgrep_rules", "osv_program", "online"}


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    unmarked = [
        item.nodeid
        for item in items
        if NETWORK_FIXTURES & set(getattr(item, "fixturenames", ()))
        and item.get_closest_marker("network") is None
    ]
    if unmarked:
        raise pytest.UsageError(
            "Tests that need the network must carry @pytest.mark.network: "
            + ", ".join(unmarked)
        )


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


@pytest.fixture
def online() -> None:
    """Marks a test that reaches an online service (checked at collection)."""


@pytest.fixture(scope="session")
def _semgrep_rules_once(tmp_path_factory: pytest.TempPathFactory) -> Path:
    folder = tmp_path_factory.mktemp("semgrep-rules")
    security_gate.fetch_semgrep_rules(folder)
    return folder


@pytest.fixture
def semgrep_rules(_semgrep_rules_once: Path) -> Path:
    """The pinned Semgrep rules, fetched once per session (PLT-014)."""
    return _semgrep_rules_once


@pytest.fixture(scope="session")
def _osv_program_once(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return osv_release.download(tmp_path_factory.mktemp("osv-scanner"))


@pytest.fixture
def osv_program(_osv_program_once: Path) -> Path:
    """The checksum-verified OSV-Scanner release, downloaded once (PLT-015)."""
    return _osv_program_once
