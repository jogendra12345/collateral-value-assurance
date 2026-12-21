"""The official gitleaks release, checked against pinned checksums (PLT-010).

The checksum is checked before the archive is opened, and only the gitleaks program
is taken from it, written to a fixed file name in the given folder.
"""

import hashlib
import io
import platform
import socket
import subprocess
import tarfile
import urllib.request
import zipfile
from pathlib import Path

import verified_binary
from hooked_repo import REPO_DIR, clean_env

VERSION = "8.30.1"
CHECKSUMS = REPO_DIR / ".github" / "gitleaks" / f"gitleaks_{VERSION}_checksums.txt"
RELEASE_URL = f"https://github.com/gitleaks/gitleaks/releases/download/v{VERSION}/"
# A stuck download fails instead of hanging the run (PLT-010, PLT-015).
DOWNLOAD_TIMEOUT_SECONDS = 120

COMMAND = ("git", "--redact", "--verbose")
PLATFORMS = {
    ("Linux", "x86_64"): "linux_x64.tar.gz",
    ("Windows", "AMD64"): "windows_x64.zip",
}


def release_file_for(system: str, machine: str) -> str:
    suffix = PLATFORMS.get((system, machine))
    if suffix is None:
        raise RuntimeError(
            "The gitleaks release is pinned for Linux x86-64 and Windows x86-64 "
            f"only, not {system} {machine}."
        )
    return f"gitleaks_{VERSION}_{suffix}"


def program_for(name: str) -> str:
    return "gitleaks.exe" if name.endswith(".zip") else "gitleaks"


def pinned_sha256(name: str) -> str:
    for line in CHECKSUMS.read_text(encoding="ascii").splitlines():
        digest, file_name = line.split("  ")
        if file_name == name:
            return digest
    raise ValueError(f"No pinned checksum for {name}.")


def _read_member(data: bytes, name: str, program: str) -> bytes | None:
    if name.endswith(".zip"):
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            if program not in archive.namelist():
                return None
            return archive.read(program)
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as archive:
        try:
            member = archive.getmember(program)
        except KeyError:
            return None
        content = archive.extractfile(member) if member.isfile() else None
        return None if content is None else content.read()


def extract_program(data: bytes, name: str, dest: Path) -> Path:
    """Write the archive's top-level gitleaks program to `dest`, by a fixed name."""
    program = program_for(name)
    content = _read_member(data, name, program)
    if content is None:
        raise ValueError(f"{program} not found at the top of {name}.")
    target = dest / program
    target.write_bytes(content)
    target.chmod(0o755)
    return target


def install(data: bytes, name: str, dest: Path) -> Path:
    """Check the SHA-256 first; only a matching download is opened."""
    if hashlib.sha256(data).hexdigest() != pinned_sha256(name):
        raise ValueError(f"SHA-256 of {name} does not match the pinned checksum.")
    return extract_program(data, name, dest)


def _fetch(name: str) -> bytes:
    # urlopen gets only its literal URL (PLT-010), so the timeout is set here.
    socket.setdefaulttimeout(DOWNLOAD_TIMEOUT_SECONDS)
    if name.endswith(".zip"):
        with urllib.request.urlopen(
            "https://github.com/gitleaks/gitleaks/releases/download/v8.30.1/gitleaks_8.30.1_windows_x64.zip"
        ) as response:
            return bytes(response.read())
    with urllib.request.urlopen(
        "https://github.com/gitleaks/gitleaks/releases/download/v8.30.1/gitleaks_8.30.1_linux_x64.tar.gz"
    ) as response:
        return bytes(response.read())


def download(dest: Path) -> Path:
    name = release_file_for(platform.system(), platform.machine())
    return install(_fetch(name), name, dest)


def scan_env() -> dict[str, str]:
    """The environment without any GITLEAKS_ variable (PLT-010)."""
    return {
        key: value
        for key, value in clean_env().items()
        if not key.upper().startswith("GITLEAKS_")
    }


def scan(program: Path, repo: Path) -> subprocess.CompletedProcess[str]:
    """Run COMMAND in `repo` with no gitleaks settings from the environment."""
    return verified_binary.run(program.resolve(), COMMAND, cwd=repo, env=scan_env())
