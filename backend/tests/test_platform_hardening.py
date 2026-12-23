"""Tests for specs/platform/spec.md: PLT-022 container hardening (SEC-64).

Checked twice: in the rendered Compose file, and on the running smoke stack with
`docker inspect` (PLT-018).
"""

from pathlib import Path

import pytest
from test_platform_secrets import _compose_config

MIB = 1024 * 1024
# Writable paths, limits and users of PLT-022; the limits are a starting size.
TMPFS = {
    "api": ["/tmp"],
    "web": ["/tmp", "/app/.next/cache"],
    "egress-proxy": ["/var/spool/squid", "/var/log/squid", "/run", "/tmp"],
    "proxy": ["/tmp"],
    "db": ["/var/run/postgresql", "/tmp"],
    "migrate": ["/tmp"],
}
LIMITS = {
    "api": (1.0, 512 * MIB, 256),
    "web": (1.0, 512 * MIB, 256),
    "egress-proxy": (0.5, 256 * MIB, 128),
    "proxy": (0.5, 256 * MIB, 128),
    "db": (1.0, 1024 * MIB, 256),
    "migrate": (0.5, 256 * MIB, 128),
}
USERS = {
    "api": "10001",
    "web": "65532",
    "egress-proxy": "13",
    "proxy": "33",
    "db": "999",
    "migrate": "10001",
}
ONE_OFF = "migrate"  # runs once: no health check, it must exit with code 0


def _bytes(size: str) -> int:
    """A Compose size such as "512m" (the Compose file is read uninterpolated)."""
    units = {"m": MIB, "g": 1024 * MIB}
    return int(size[:-1]) * units[size[-1]] if size[-1] in units else int(size)


def test_plt_022_compose_hardens_every_service() -> None:
    services = _compose_config()["services"]
    assert isinstance(services, dict)
    assert sorted(services) == sorted(TMPFS)
    for name, service in services.items():
        assert service["read_only"] is True, name
        assert service["cap_drop"] == ["ALL"], name
        assert "cap_add" not in service, name
        assert service["security_opt"] == ["no-new-privileges:true"], name
        assert not service.get("privileged", False), name
        assert service["tmpfs"] == TMPFS[name], name
        limits = (
            float(service["cpus"]),
            _bytes(service["mem_limit"]),
            service["pids_limit"],
        )
        assert limits == LIMITS[name], name
        assert ("healthcheck" in service) is (name != ONE_OFF), name
        assert "user" not in service, name  # the image's own non-root user


INSPECT = (
    "{{json .HostConfig.ReadonlyRootfs}}|{{json .HostConfig.CapDrop}}|"
    "{{json .HostConfig.CapAdd}}|{{json .HostConfig.SecurityOpt}}|"
    "{{json .HostConfig.Privileged}}|{{.HostConfig.NanoCpus}}|"
    "{{.HostConfig.Memory}}|{{json .HostConfig.PidsLimit}}|{{.Config.User}}|"
)
HEALTH = "{{.State.Health.Status}}"
EXIT = "{{.State.Status}} {{.State.ExitCode}}"


@pytest.mark.container
def test_plt_022_running_containers_are_hardened(stack_up: Path) -> None:
    from container import compose, docker

    seen = {}
    for service in TMPFS:
        ids = compose(stack_up, "ps", "--all", "--quiet", service).stdout.split()
        assert len(ids) == 1, service
        wanted = INSPECT + (EXIT if service == ONE_OFF else HEALTH)
        result = docker(stack_up, "inspect", "--format", wanted, ids[0])
        assert result.returncode == 0, result.stderr
        seen[service] = result.stdout.strip().split("|")
    cpus = {n: str(int(c * 1e9)) for n, (c, _, _) in LIMITS.items()}
    expected = {
        name: [
            "true",
            '["ALL"]',
            "null",
            '["no-new-privileges:true"]',
            "false",
            cpus[name],
            str(LIMITS[name][1]),
            str(LIMITS[name][2]),
            USERS[name],
            "exited 0" if name == ONE_OFF else "healthy",
        ]
        for name in TMPFS
    }
    assert seen == expected


@pytest.mark.container
def test_plt_022_root_filesystem_is_read_only(stack_up: Path) -> None:
    from container import compose

    code = "open('/probe', 'w')"
    result = compose(stack_up, "exec", "-T", "api", "python", "-c", code)
    assert result.returncode == 1
    assert "Read-only file system" in result.stderr
