"""Shared fixtures for the backend tests."""

import io
import logging
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path

import database_server
import hooked_repo as hooks
import osv_release
import pytest
import security_gate
import stack
import trivy_release
from container import SMOKE_PROJECT, compose, copy_repository, docker, make

# PLT-011: a test that uses one of these fixtures needs the network and must carry
# the `network` marker, so it can be deselected offline (never in CI).
NETWORK_FIXTURES = {"semgrep_rules", "osv_program", "trivy_program", "online"}
# PLT-018: a test that uses one of these fixtures needs a running Docker engine and
# must carry the `container` marker, so it can be deselected locally (never in CI).
CONTAINER_FIXTURES = {"stack_up", "built_images", "db_server", "migrated"}
MARKER_FIXTURES = {"network": NETWORK_FIXTURES, "container": CONTAINER_FIXTURES}


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    for marker, fixtures in MARKER_FIXTURES.items():
        unmarked = [
            item.nodeid
            for item in items
            if fixtures & set(getattr(item, "fixturenames", ()))
            and item.get_closest_marker(marker) is None
        ]
        if unmarked:
            raise pytest.UsageError(
                f"Tests that need these fixtures must carry @pytest.mark.{marker}: "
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


@pytest.fixture(scope="session")
def _trivy_program_once(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return trivy_release.download(tmp_path_factory.mktemp("trivy"))


@pytest.fixture
def trivy_program(_trivy_program_once: Path) -> Path:
    """The checksum-verified Trivy release, downloaded once (PLT-020)."""
    return _trivy_program_once


@pytest.fixture(scope="session")
def built_images() -> list[str]:
    """The real images, built from the working tree (PLT-018, PLT-020)."""
    result = docker(hooks.REPO_DIR, "compose", "-f", "deploy/compose.yaml", "build")
    assert result.returncode == 0, result.stdout + result.stderr
    return list(stack.IMAGES)


@pytest.fixture(scope="session")
def stack_up(
    tmp_path_factory: pytest.TempPathFactory, built_images: list[str]
) -> Iterator[Path]:
    """`make secrets` and `make up` in a temporary copy, then `make down` (PLT-018)."""
    copy = tmp_path_factory.mktemp("stack")
    copy_repository(copy)
    try:
        for target in ("secrets", "up"):
            result = make(target, cwd=copy, project=SMOKE_PROJECT)
            assert result.returncode == 0, result.stdout + result.stderr
        yield copy
    finally:
        down = make("down", cwd=copy, project=SMOKE_PROJECT)
        # `make down` keeps db_data (DB-001); the next run has other passwords.
        volumes = compose(copy, "down", "--volumes")
        assert down.returncode == 0, down.stdout + down.stderr
        assert volumes.returncode == 0, volumes.stdout + volumes.stderr


@pytest.fixture(scope="session")
def db_server(
    tmp_path_factory: pytest.TempPathFactory,
) -> Iterator[database_server.Server]:
    """An empty PostgreSQL from our own image, with its two roles (DB-012)."""
    with database_server.start(tmp_path_factory.mktemp("db-secrets")) as server:
        yield server


@pytest.fixture(scope="session")
def migrated(db_server: database_server.Server) -> database_server.Server:
    """The same server after `alembic upgrade head` (DB-003)."""
    db_server.alembic("upgrade", "head")
    return db_server


LOG_TIME = datetime(2026, 12, 23, 9, 30, tzinfo=UTC)


@pytest.fixture
def log_lines() -> Iterator[io.StringIO]:
    """PLT-025's JSON logs written to a buffer at a fixed time; logging restored."""
    from cva.adapters.clock import FixedClock
    from cva.interfaces.platform import logs

    loggers = [logging.getLogger(name) for name in ("", "cva", "uvicorn")]
    saved = [(logger.handlers[:], logger.level) for logger in loggers]
    stream = io.StringIO()
    logs.configure(FixedClock(LOG_TIME), stream=stream)
    try:
        yield stream
    finally:
        for logger, (handlers, level) in zip(loggers, saved, strict=True):
            logger.handlers[:] = handlers
            logger.setLevel(level)
