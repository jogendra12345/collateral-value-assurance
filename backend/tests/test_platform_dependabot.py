"""Tests for specs/platform/spec.md: PLT-012 dependency updates (Dependabot)."""

import yaml
from hooked_repo import REPO_DIR

DEPENDABOT = REPO_DIR / ".github" / "dependabot.yml"
LABELS = ["no-spec-change", "dependencies"]


def _update(
    ecosystem: str, directory: str, ignore: list[dict[str, object]] | None = None
) -> dict[str, object]:
    update: dict[str, object] = {
        "package-ecosystem": ecosystem,
        "directory": directory,
        "schedule": {"interval": "weekly"},
        "cooldown": {"default-days": 7},
        "labels": LABELS,
    }
    if ignore is not None:
        update["ignore"] = ignore
    return update


# PLT-012 (product owner, 22 Dec 2026): Python 3.12 patches only; the uv image moves
# by hand with CI's uv and uv_build; no Node.js major versions.
BACKEND_IGNORE = [
    {"dependency-name": "python", "versions": [">= 3.13"]},
    {"dependency-name": "*astral-sh/uv"},
]
FRONTEND_IGNORE = [
    {"dependency-name": "node", "update-types": ["version-update:semver-major"]}
]

# DB-001: PostgreSQL stays on version 16 (ADR-0003).
DB_IGNORE = [{"dependency-name": "postgres", "versions": [">= 17"]}]


def test_plt_012_dependabot_config_matches_the_spec() -> None:
    config = yaml.safe_load(DEPENDABOT.read_text(encoding="utf-8"))
    assert config == {
        "version": 2,
        "updates": [
            _update("uv", "/backend"),
            _update("uv", "/.github/semgrep"),
            _update("uv", "/synthetic"),
            _update("npm", "/frontend"),
            _update("docker", "/backend", BACKEND_IGNORE),
            _update("docker", "/synthetic", BACKEND_IGNORE),
            _update("docker", "/frontend", FRONTEND_IGNORE),
            _update("docker", "/deploy/egress-proxy"),
            _update("docker", "/deploy/proxy"),
            _update("docker", "/deploy/db", DB_IGNORE),
            _update("github-actions", "/"),
        ],
    }


def test_plt_012_dependabot_config_is_the_only_one() -> None:
    github = REPO_DIR / ".github"
    assert sorted(p.name for p in github.glob("dependabot.*")) == ["dependabot.yml"]
