"""A real PostgreSQL for the tests: our own `db` image in a container (DB-012).

Testcontainers starts it with fresh random passwords in a temporary folder.
"""

import os
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

import sqlalchemy as sa
import stack
from alembic import command
from alembic.config import Config
from container import docker
from hooked_repo import BACKEND_DIR, REPO_DIR
from testcontainers.core.container import DockerContainer

from cva.adapters.database import engine as engines

IMAGE = "cva/db:test"
DATABASE = "cva"
ADMIN, MIGRATION, RUNTIME = "postgres", "cva_migration", "cva_runtime"
SECRETS = {
    ADMIN: "db_admin_password",
    MIGRATION: "db_migration_password",
    RUNTIME: "db_runtime_password",
}


@dataclass(frozen=True)
class Server:
    """A running server; one engine per role."""

    host: str
    port: int
    secrets: Path

    def environment(self, role: str) -> dict[str, str]:
        """The settings a service gets from Compose (PLT-016)."""
        address = f"{self.host}:{self.port}/{DATABASE}"
        return {
            "CVA_DATABASE_URL": f"postgresql+psycopg://{role}@{address}",
            "CVA_DATABASE_PASSWORD_SECRET": SECRETS[role],
            "CVA_SECRETS_DIR": str(self.secrets),
        }

    def engine(self, role: str) -> sa.Engine:
        return engines.from_environment(self.environment(role))

    @property
    def migration(self) -> sa.Engine:
        return _cached(self, MIGRATION)

    @property
    def runtime(self) -> sa.Engine:
        return _cached(self, RUNTIME)

    def alembic(self, action: str, revision: str) -> None:
        """`alembic <action> <revision>` with the migrate service's settings."""
        before = dict(os.environ)
        os.environ.update(self.environment(MIGRATION))
        try:
            run = {"upgrade": command.upgrade, "downgrade": command.downgrade}[action]
            run(config(), revision)
        finally:
            os.environ.clear()
            os.environ.update(before)


_ENGINES: dict[tuple[Server, str], sa.Engine] = {}


def _cached(server: Server, role: str) -> sa.Engine:
    if (server, role) not in _ENGINES:
        _ENGINES[server, role] = server.engine(role)
    return _ENGINES[server, role]


def config() -> Config:
    return Config(BACKEND_DIR / "alembic.ini")


def wait_until_ready(server: Server, seconds: int = 60) -> None:
    deadline = time.monotonic() + seconds
    engine = server.engine(ADMIN)
    while not engines.answers(engine):
        assert time.monotonic() < deadline, "PostgreSQL did not start"
        time.sleep(0.5)
    engine.dispose()


@contextmanager
def start(secrets: Path) -> Iterator[Server]:
    stack.generate(secrets, list(SECRETS.values()))
    built = docker(REPO_DIR, "build", "--quiet", "--tag", IMAGE, "deploy/db")
    assert built.returncode == 0, built.stdout + built.stderr
    container = DockerContainer(IMAGE).with_exposed_ports(5432)
    container.with_env("POSTGRES_DB", DATABASE)
    container.with_env("POSTGRES_PASSWORD_FILE", "/run/secrets/db_admin_password")
    for name in SECRETS.values():
        container.with_volume_mapping(str(secrets / name), f"/run/secrets/{name}")
    with container:
        server = Server(
            container.get_container_host_ip(),
            int(container.get_exposed_port(5432)),
            secrets,
        )
        wait_until_ready(server)
        yield server
