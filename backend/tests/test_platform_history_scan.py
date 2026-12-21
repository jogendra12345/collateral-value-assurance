"""Tests for specs/platform/spec.md: PLT-010 full-history secret scan.

The history tests use a new git repository in a temporary folder, never the real
repository. The fake secret is built when the test runs.
"""

import io
import re
import secrets
import string
import tarfile
import zipfile
from pathlib import Path

import pytest
from gitleaks_release import (
    CHECKSUMS,
    COMMAND,
    download,
    extract_program,
    install,
    program_for,
    release_file_for,
    scan,
)
from hooked_repo import CONFIG, REPO_DIR, git

PUBLISHED_LINES = [
    "551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb"
    + "  gitleaks_8.30.1_linux_x64.tar.gz",
    "d29144deff3a68aa93ced33dddf84b7fdc26070add4aa0f4513094c8332afc4e"
    + "  gitleaks_8.30.1_windows_x64.zip",
]
ANSI = re.compile(r"\x1b\[[0-9;]*m")


def _fake_github_token() -> str:
    alphabet = string.ascii_letters + string.digits
    return "gh" + "p_" + "".join(secrets.choice(alphabet) for _ in range(36))


@pytest.fixture(scope="session")
def gitleaks(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return download(tmp_path_factory.mktemp("gitleaks"))


def _repo(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir()
    for args in (
        ("init", "-q"),
        ("config", "user.name", "Test"),
        ("config", "user.email", "test@example.invalid"),
        ("config", "core.autocrlf", "false"),
    ):
        assert git(repo, *args).returncode == 0
    return repo


def _commit(repo: Path, name: str, content: str | None) -> str:
    path = repo / name
    if content is None:
        assert git(repo, "rm", "-q", name).returncode == 0
    else:
        path.write_text(content, encoding="utf-8", newline="\n")
        assert git(repo, "add", name).returncode == 0
    result = git(repo, "commit", "-q", "--no-verify", "-m", f"change {name}")
    assert result.returncode == 0, result.stderr
    return git(repo, "rev-parse", "HEAD").stdout.strip()


def _scan(program: Path, repo: Path) -> tuple[int, str]:
    result = scan(program, repo)
    return result.returncode, ANSI.sub("", result.stdout + result.stderr)


def test_plt_010_checksums_file_is_the_published_lines_for_plt_008s_version() -> None:
    assert CHECKSUMS.name == "gitleaks_8.30.1_checksums.txt"
    assert CHECKSUMS.parent == REPO_DIR / ".github" / "gitleaks"
    text = CHECKSUMS.read_bytes().decode("ascii")
    assert text == "".join(f"{line}\n" for line in PUBLISHED_LINES)
    config = (REPO_DIR / CONFIG).read_text(encoding="utf-8")
    assert "# frozen: v8.30.1" in config


def test_plt_010_command_matches_the_spec() -> None:
    assert COMMAND == ("git", "--redact", "--verbose")


@pytest.mark.parametrize(
    ("system", "machine", "expected"),
    [
        ("Linux", "x86_64", "gitleaks_8.30.1_linux_x64.tar.gz"),
        ("Windows", "AMD64", "gitleaks_8.30.1_windows_x64.zip"),
    ],
)
def test_plt_010_release_file_for_supported_platforms(
    system: str, machine: str, expected: str
) -> None:
    assert release_file_for(system, machine) == expected


@pytest.mark.parametrize(
    ("system", "machine"), [("Darwin", "arm64"), ("Linux", "aarch64")]
)
def test_plt_010_unsupported_platform_stops(system: str, machine: str) -> None:
    with pytest.raises(RuntimeError, match="Linux x86-64 and Windows x86-64"):
        release_file_for(system, machine)


def _archive(name: str, *members: str) -> bytes:
    buffer = io.BytesIO()
    if name.endswith(".zip"):
        with zipfile.ZipFile(buffer, "w") as archive:
            for member in members:
                archive.writestr(member, b"payload")
    else:
        with tarfile.open(fileobj=buffer, mode="w:gz") as archive:
            for member in members:
                info = tarfile.TarInfo(member)
                info.size = len(b"payload")
                archive.addfile(info, io.BytesIO(b"payload"))
    return buffer.getvalue()


@pytest.mark.parametrize(
    "name", ["gitleaks_8.30.1_linux_x64.tar.gz", "gitleaks_8.30.1_windows_x64.zip"]
)
def test_plt_010_tampered_download_is_refused_before_extraction(
    tmp_path: Path, name: str
) -> None:
    # A well-formed archive holding the program, but not the pinned release.
    tampered = _archive(name, program_for(name))
    with pytest.raises(ValueError, match="SHA-256"):
        install(tampered, name, tmp_path)
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize(
    "name", ["gitleaks_8.30.1_linux_x64.tar.gz", "gitleaks_8.30.1_windows_x64.zip"]
)
def test_plt_010_member_with_another_path_is_not_used(
    tmp_path: Path, name: str
) -> None:
    dest = tmp_path / "dest"
    dest.mkdir()
    member = "../" + program_for(name)
    with pytest.raises(ValueError, match="not found"):
        extract_program(_archive(name, member), name, dest)
    assert list(tmp_path.rglob("*")) == [dest]


@pytest.mark.parametrize(
    "name", ["gitleaks_8.30.1_linux_x64.tar.gz", "gitleaks_8.30.1_windows_x64.zip"]
)
def test_plt_010_program_is_written_to_a_fixed_name(tmp_path: Path, name: str) -> None:
    archive = _archive(name, "LICENSE", program_for(name), "README.md")
    program = extract_program(archive, name, tmp_path)
    assert program == tmp_path / program_for(name)
    assert program.read_bytes() == b"payload"
    assert list(tmp_path.iterdir()) == [program]


def test_plt_010_secret_deleted_later_is_found_in_history(
    gitleaks: Path, tmp_path: Path
) -> None:
    repo = _repo(tmp_path)
    _commit(repo, "README.md", "clean\n")
    token = _fake_github_token()
    earlier = _commit(repo, "settings.txt", f'token = "{token}"\n')
    _commit(repo, "settings.txt", None)
    assert not (repo / "settings.txt").exists()
    code, output = _scan(gitleaks, repo)
    assert code == 1, output
    assert re.search(r"^RuleID:\s+github-pat$", output, re.MULTILINE), output
    assert re.search(rf"^Commit:\s+{earlier}$", output, re.MULTILINE), output
    assert "REDACTED" in output
    assert token not in output


def test_plt_010_clean_history_passes(gitleaks: Path, tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    _commit(repo, "README.md", "clean\n")
    _commit(repo, "notes.txt", "nothing secret here\n")
    _commit(repo, "notes.txt", None)
    code, output = _scan(gitleaks, repo)
    assert code == 0, output
    assert "no leaks found" in output


def test_plt_010_gitleaks_variables_from_the_environment_are_not_used(
    gitleaks: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    allow_everything = tmp_path / "allow-everything.toml"
    allow_everything.write_text("[allowlist]\npaths = ['.*']\n", encoding="utf-8")
    monkeypatch.setenv("GITLEAKS_CONFIG", str(allow_everything))
    monkeypatch.setenv("GITLEAKS_CONFIG_TOML", allow_everything.read_text())
    repo = _repo(tmp_path)
    _commit(repo, "settings.txt", f'token = "{_fake_github_token()}"\n')
    _commit(repo, "settings.txt", None)
    code, output = _scan(gitleaks, repo)
    assert code == 1, output
    assert re.search(r"^RuleID:\s+github-pat$", output, re.MULTILINE), output
