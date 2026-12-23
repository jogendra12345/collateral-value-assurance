"""Tests for specs/platform/spec.md: PLT-016 local secrets.

The generator writes only into temporary folders; the real `secrets/` is never
touched.
"""

import os
import stat
import subprocess
from pathlib import Path

import pytest
import stack
import yaml
from hooked_repo import REPO_DIR, git

NAMES = [
    "app_secret_key",
    "db_admin_password",
    "db_migration_password",
    "db_runtime_password",
]
# Each service mounts only the secrets it uses.
MOUNTED = {
    "api": ["app_secret_key", "db_runtime_password"],
    "db": ["db_admin_password", "db_migration_password", "db_runtime_password"],
    "migrate": ["db_migration_password"],
}
DOCKERIGNORE = (
    ".env*\nsecrets/\n.git/\nnode_modules/\n.next/\n.venv/\ncoverage/\n"
    "**/__pycache__/\n.pytest_cache/\n.mypy_cache/\n.ruff_cache/\n"
    ".import_linter_cache/\n.coverage\n"
)


def test_plt_016_secrets_list_is_exactly_the_spec() -> None:
    data = yaml.safe_load(
        (REPO_DIR / "config" / "defaults" / "secrets.yaml").read_text("utf-8")
    )
    assert data == {"secrets": NAMES}
    assert stack.secret_names(REPO_DIR) == NAMES


def test_plt_016_generator_creates_random_files_and_prints_only_names(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    names = ["first_key", "second_key"]
    stack.generate(tmp_path, names)
    first = {n: (tmp_path / n).read_text(encoding="utf-8") for n in names}
    out = capsys.readouterr().out
    assert out.splitlines() == ["created: first_key", "created: second_key"]
    # Booleans only, so a failure never prints a generated value.
    shapes = [
        (v.endswith("\n"), len(v.strip()) == 64, v.strip() not in out)
        for v in first.values()
    ]
    assert shapes == [(True, True, True)] * 2
    different = first["first_key"] != first["second_key"]
    assert different
    if os.name == "posix":
        modes = [stat.S_IMODE((tmp_path / n).stat().st_mode) for n in names]
        assert modes == [0o644, 0o644]
        assert stat.S_IMODE(tmp_path.stat().st_mode) == 0o700
    stack.generate(tmp_path, names)
    assert capsys.readouterr().out.splitlines() == [
        "kept: first_key",
        "kept: second_key",
    ]
    unchanged = all(
        (tmp_path / n).read_text(encoding="utf-8") == first[n] for n in names
    )
    assert unchanged


def test_plt_016_secret_files_end_with_a_plain_newline(tmp_path: Path) -> None:
    """Also on Windows: PostgreSQL would take a carriage return as password text."""
    stack.generate(tmp_path, ["first_key"])
    content = (tmp_path / "first_key").read_bytes()
    # Booleans only, so a failure never prints a generated value.
    shape = (b"\r" in content, content.endswith(b"\n"), len(content) == 65)
    assert shape == (False, True, True)


@pytest.mark.parametrize("name", ["Upper", "with-dash", "../escape", "", "a/b"])
def test_plt_016_bad_secret_name_is_refused(tmp_path: Path, name: str) -> None:
    with pytest.raises(ValueError, match="secret name"):
        stack.generate(tmp_path, [name])
    assert list(tmp_path.iterdir()) == []


def test_plt_016_secrets_folder_is_git_ignored() -> None:
    result = git(REPO_DIR, "check-ignore", "--quiet", "secrets/app_secret_key")
    assert result.returncode == 0
    tracked = git(REPO_DIR, "ls-files", "secrets")
    assert tracked.stdout == ""


def test_plt_016_missing_secret_stops_make_up(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert stack.check_secrets(tmp_path, NAMES) == 1
    assert "make secrets" in capsys.readouterr().out
    stack.generate(tmp_path, NAMES)
    assert stack.check_secrets(tmp_path, NAMES) == 0


@pytest.mark.parametrize(
    "folder",
    ["backend", "frontend", "deploy/egress-proxy", "deploy/proxy", "deploy/db"],
)
def test_plt_016_dockerignore_leaves_secrets_out(folder: str) -> None:
    assert (REPO_DIR / folder / ".dockerignore").read_text("utf-8") == DOCKERIGNORE


def _compose_config() -> dict[str, object]:
    result = subprocess.run(
        [
            "docker",
            "compose",
            "-f",
            "deploy/compose.yaml",
            "config",
            "--format",
            "json",
            "--no-interpolate",
        ],
        cwd=REPO_DIR,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    loaded: dict[str, object] = yaml.safe_load(result.stdout)
    return loaded


def test_plt_016_environment_allow_list_is_exactly_the_spec() -> None:
    assert stack.ENVIRONMENT_ALLOW_LIST == {
        "APP_ENV",
        "CVA_SECRETS_DIR",
        "CVA_REQUIRED_SECRETS",
        "HTTPS_PROXY",
        "NO_PROXY",
        "NEXT_TELEMETRY_DISABLED",
        "HOSTNAME",
        "PORT",
        "CVA_DATABASE_URL",
        "CVA_DATABASE_PASSWORD_SECRET",
        "POSTGRES_DB",
        "POSTGRES_PASSWORD_FILE",
    }


def test_plt_016_compose_passes_secrets_only_as_files() -> None:
    config = _compose_config()
    secrets = config["secrets"]
    assert isinstance(secrets, dict)
    assert sorted(secrets) == NAMES
    for name, entry in secrets.items():
        assert Path(entry["file"]).as_posix().endswith(f"/secrets/{name}")
    services = config["services"]
    assert isinstance(services, dict)
    mounted = {
        n: [s["source"] for s in service["secrets"]]
        for n, service in services.items()
        if "secrets" in service
    }
    assert mounted == MOUNTED
    for name, service in services.items():
        env = service.get("environment") or {}
        assert set(env) <= stack.ENVIRONMENT_ALLOW_LIST, name
        assert "env_file" not in service, name
        assert "build" not in service or "args" not in service["build"], name
