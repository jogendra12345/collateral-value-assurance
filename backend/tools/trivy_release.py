"""The official Trivy release, checked against its checksums file (PLT-020).

Only the release binary from GitHub is used, never a Trivy action or container
image. The archive's checksum is checked before anything is extracted, and the
program is written to a fixed file name in the given folder.
"""

import hashlib
import io
import platform
import socket
import tarfile
import urllib.request
import zipfile
from pathlib import Path

REPO_DIR = Path(__file__).resolve().parents[2]
VERSION = "0.77.0"
CHECKSUMS = REPO_DIR / ".github" / "trivy" / f"trivy_{VERSION}_checksums.txt"
# SHA-256 of the checksums file as published with the release (GitHub's digest).
CHECKSUMS_SHA256 = "8bae635124385ea8e63dfbf5308ea30df8de6326a01be38368360b67de65977a"
RELEASE_URL = f"https://github.com/aquasecurity/trivy/releases/download/v{VERSION}/"
LINUX_FILE = f"trivy_{VERSION}_Linux-64bit.tar.gz"
WINDOWS_FILE = f"trivy_{VERSION}_windows-64bit.zip"
# A stuck download fails instead of hanging the run (PLT-010, PLT-020).
DOWNLOAD_TIMEOUT_SECONDS = 120


def release_file_for(system: str, machine: str) -> str:
    if (system, machine) == ("Linux", "x86_64"):
        return LINUX_FILE
    if (system, machine) == ("Windows", "AMD64"):
        return WINDOWS_FILE
    raise RuntimeError(
        "The Trivy release is pinned for Linux x86-64 and Windows x86-64 "
        f"only, not {system} {machine}."
    )


def program_name(archive: str) -> str:
    return "trivy.exe" if archive == WINDOWS_FILE else "trivy"


def pinned_sha256(name: str) -> str:
    for line in CHECKSUMS.read_text(encoding="ascii").splitlines():
        digest, file_name = line.split("  ")
        if file_name == name:
            return digest
    raise ValueError(f"No pinned checksum for {name}.")


def _member(data: bytes, archive: str) -> bytes:
    """The program's bytes from the release archive."""
    program = program_name(archive)
    if archive == WINDOWS_FILE:
        with zipfile.ZipFile(io.BytesIO(data)) as zipped:
            return zipped.read(program)
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tarred:
        member = tarred.extractfile(program)
        if member is None:
            raise ValueError(f"{program} is not a file in {archive}.")
        return member.read()


def install(data: bytes, archive: str, dest: Path) -> Path:
    """Check the archive's SHA-256 first; only then extract the program."""
    if hashlib.sha256(data).hexdigest() != pinned_sha256(archive):
        raise ValueError(f"SHA-256 of {archive} does not match the pinned checksum.")
    target = dest / program_name(archive)
    target.write_bytes(_member(data, archive))
    target.chmod(0o755)
    return target


def _fetch(name: str) -> bytes:
    # urlopen gets only its literal URL (PLT-010), so the timeout is set here.
    socket.setdefaulttimeout(DOWNLOAD_TIMEOUT_SECONDS)
    if name == WINDOWS_FILE:
        with urllib.request.urlopen(
            "https://github.com/aquasecurity/trivy/releases/download/v0.77.0/trivy_0.77.0_windows-64bit.zip"
        ) as response:
            return bytes(response.read())
    with urllib.request.urlopen(
        "https://github.com/aquasecurity/trivy/releases/download/v0.77.0/trivy_0.77.0_Linux-64bit.tar.gz"
    ) as response:
        return bytes(response.read())


def download(dest: Path, keep_archive: bool = False) -> Path:
    """Install the program into `dest`; with keep_archive, also keep the archive
    there, written only after its checksum matched."""
    name = release_file_for(platform.system(), platform.machine())
    data = _fetch(name)
    program = install(data, name, dest)
    if keep_archive:
        (dest / name).write_bytes(data)
    return program
