"""The official OSV-Scanner release, checked against its checksums file (PLT-015).

The checksum is checked before the file is written, and the program is written to a
fixed file name in the given folder.
"""

import hashlib
import platform
import socket
import urllib.request
from pathlib import Path

REPO_DIR = Path(__file__).resolve().parents[2]
VERSION = "2.7.1"
CHECKSUMS = REPO_DIR / ".github" / "osv-scanner" / "osv-scanner_SHA256SUMS"
# SHA-256 of the checksums file as published with the release (GitHub's digest).
CHECKSUMS_SHA256 = "f7d6b86d974ad856e2e944e3556d58033d76b7bb7126c76731129f1f1a12fd89"
RELEASE_URL = f"https://github.com/google/osv-scanner/releases/download/v{VERSION}/"
LINUX_FILE = "osv-scanner_linux_amd64"
WINDOWS_FILE = "osv-scanner_windows_amd64.exe"
# A stuck download fails instead of hanging the run (PLT-010, PLT-015).
DOWNLOAD_TIMEOUT_SECONDS = 120

COMMAND = (
    "scan",
    "source",
    "--lockfile",
    "backend/uv.lock",
    "--lockfile",
    ".github/semgrep/uv.lock",
    "--lockfile",
    "synthetic/uv.lock",
    "--lockfile",
    "frontend/package-lock.json",
    "--format",
    "json",
)


def release_file_for(system: str, machine: str) -> str:
    if (system, machine) == ("Linux", "x86_64"):
        return LINUX_FILE
    if (system, machine) == ("Windows", "AMD64"):
        return WINDOWS_FILE
    raise RuntimeError(
        "The OSV-Scanner release is pinned for Linux x86-64 and Windows x86-64 "
        f"only, not {system} {machine}."
    )


def pinned_sha256(name: str) -> str:
    for line in CHECKSUMS.read_text(encoding="ascii").splitlines():
        digest, file_name = line.split("  ")
        if file_name == name:
            return digest
    raise ValueError(f"No pinned checksum for {name}.")


def install(data: bytes, name: str, dest: Path) -> Path:
    """Check the SHA-256 first; only a matching download is written."""
    if hashlib.sha256(data).hexdigest() != pinned_sha256(name):
        raise ValueError(f"SHA-256 of {name} does not match the pinned checksum.")
    target = dest / name
    target.write_bytes(data)
    target.chmod(0o755)
    return target


def _fetch(name: str) -> bytes:
    # urlopen gets only its literal URL (PLT-010), so the timeout is set here.
    socket.setdefaulttimeout(DOWNLOAD_TIMEOUT_SECONDS)
    if name == WINDOWS_FILE:
        with urllib.request.urlopen(
            "https://github.com/google/osv-scanner/releases/download/v2.7.1/osv-scanner_windows_amd64.exe"
        ) as response:
            return bytes(response.read())
    with urllib.request.urlopen(
        "https://github.com/google/osv-scanner/releases/download/v2.7.1/osv-scanner_linux_amd64"
    ) as response:
        return bytes(response.read())


def download(dest: Path) -> Path:
    name = release_file_for(platform.system(), platform.machine())
    return install(_fetch(name), name, dest)
