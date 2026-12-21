"""Tests for specs/platform/spec.md: PLT-008 secret scan before commit (gitleaks).

The commit tests run in the temporary git repository of `hooked_repo.py`, never in
the real repository. The fake secret is generated at run time and never written in
this file.
"""

import re
import secrets
import string
from pathlib import Path

import pytest
import yaml
from hooked_repo import CONFIG, REPO_DIR, commit, git, hook_line

GITLEAKS = {
    "repo": "https://github.com/gitleaks/gitleaks",
    "rev": "83d9cd684c87d95d656c1458ef04895a7f1cbd8e",
    "hooks": [{"id": "gitleaks", "language_version": "1.24.11"}],
}
TAG_COMMENT = "# frozen: v8.30.1"
# The only other hook repository, the workflow check (PLT-009).
ACTIONLINT_REPO = "https://github.com/rhysd/actionlint"
HOOK_NAME = "Detect hardcoded secrets"
ALLOWLIST_FILES = (".gitleaks.toml", ".gitleaksignore")
# gitleaks' inline allow comment, built from pieces so this file does not hold it.
INLINE_ALLOW = re.compile("gitleaks" + r"\s*:\s*" + "allow", re.IGNORECASE)


def _fake_github_token() -> str:
    alphabet = string.ascii_letters + string.digits
    return "gh" + "p_" + "".join(secrets.choice(alphabet) for _ in range(36))


def _allowlist_findings(repo: Path) -> list[str]:
    """Allowlist files and inline allow comments in tracked or new files."""
    listed = git(repo, "ls-files", "--cached", "--others", "--exclude-standard")
    # gitleaks reads its config and ignore file from the scan root even if git
    # ignores them, so check the root directly as well.
    found = [name for name in ALLOWLIST_FILES if (repo / name).exists()]
    for name in sorted(set(listed.stdout.splitlines()) - set(found)):
        path = repo / name
        if path.name in ALLOWLIST_FILES:
            found.append(name)
        elif path.is_file():
            text = path.read_bytes().decode("utf-8", errors="ignore")
            if INLINE_ALLOW.search(text):
                found.append(name)
    return found


def test_plt_008_config_has_the_pinned_gitleaks_hook() -> None:
    text = (REPO_DIR / CONFIG).read_text(encoding="utf-8")
    config = yaml.safe_load(text)
    # No top-level keys such as `exclude` or `files` that could hide files from it.
    assert set(config) == {"repos"}
    assert [repo["repo"] for repo in config["repos"]] == [
        "local",
        GITLEAKS["repo"],
        ACTIONLINT_REPO,
    ]
    assert config["repos"][1] == GITLEAKS
    assert f"rev: {GITLEAKS['rev']}  {TAG_COMMENT}" in text


def test_plt_008_repository_has_no_allowlist() -> None:
    assert _allowlist_findings(REPO_DIR) == []


@pytest.mark.parametrize(
    ("relative_path", "content"),
    [
        (".gitleaks.toml", "title = 'probe'\n"),
        ("backend/.gitleaksignore", "probe\n"),
        ("notes/probe.txt", "token = x  # " + "gitleaks" + ":allow\n"),
    ],
    ids=["gitleaks-toml", "gitleaksignore", "inline-allow-comment"],
)
def test_plt_008_allowlist_is_detected(
    repo: Path, relative_path: str, content: str
) -> None:
    path = repo / relative_path
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    assert _allowlist_findings(repo) == [relative_path]


def test_plt_008_ignored_allowlist_file_at_the_root_is_detected(repo: Path) -> None:
    (repo / ".gitignore").write_text(
        (repo / ".gitignore").read_text(encoding="utf-8") + ".gitleaksignore\n",
        encoding="utf-8",
    )
    (repo / ".gitleaksignore").write_text("probe\n", encoding="utf-8")
    assert _allowlist_findings(repo) == [".gitleaksignore"]


def test_plt_008_secret_blocks_the_commit(repo: Path) -> None:
    token = _fake_github_token()
    made, output = commit(repo, "notes/probe.txt", f"token = {token}\n")
    assert not made, output
    assert hook_line(output, HOOK_NAME).endswith("Failed"), output
    assert "REDACTED" in output
    assert token not in output


def test_plt_008_clean_commit_passes_the_secret_scan(repo: Path) -> None:
    made, output = commit(repo, "notes/probe.txt", "nothing secret here\n")
    assert made, output
    assert hook_line(output, HOOK_NAME).endswith("Passed"), output
