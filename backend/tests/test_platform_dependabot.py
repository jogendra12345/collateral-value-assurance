"""Tests for specs/platform/spec.md: PLT-012 dependency updates (Dependabot)."""

import yaml
from hooked_repo import REPO_DIR

DEPENDABOT = REPO_DIR / ".github" / "dependabot.yml"
LABELS = ["no-spec-change", "dependencies"]


def _update(ecosystem: str, directory: str) -> dict[str, object]:
    return {
        "package-ecosystem": ecosystem,
        "directory": directory,
        "schedule": {"interval": "weekly"},
        "cooldown": {"default-days": 7},
        "labels": LABELS,
    }


def test_plt_012_dependabot_config_matches_the_spec() -> None:
    config = yaml.safe_load(DEPENDABOT.read_text(encoding="utf-8"))
    assert config == {
        "version": 2,
        "updates": [
            _update("uv", "/backend"),
            _update("uv", "/.github/semgrep"),
            _update("npm", "/frontend"),
            _update("docker", "/backend"),
            _update("docker", "/frontend"),
            _update("github-actions", "/"),
        ],
    }


def test_plt_012_dependabot_config_is_the_only_one() -> None:
    github = REPO_DIR / ".github"
    assert sorted(p.name for p in github.glob("dependabot.*")) == ["dependabot.yml"]
