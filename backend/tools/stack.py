"""Local stack helpers behind the Makefile (PLT-016, PLT-018, PLT-019).

Run in backend/: uv run python tools/stack.py <command>
- secrets: create each missing secret file listed in config/defaults/secrets.yaml
- check-secrets: stop `make up` when a secret file is missing
- address: print the app's address, read from the running proxy (PLT-018)
- security: every security gate on the working tree (PLT-013 to PLT-015, PLT-020)
- not-built <target>: say that a Makefile command is not built yet, and fail
Secret values are never printed.
"""

import argparse
import io
import re
import secrets
import subprocess
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path

import osv_release
import security_gate
import trivy_release
import yaml

ROOT = Path(__file__).resolve().parents[2]
SECRETS_LIST = Path("config") / "defaults" / "secrets.yaml"
SECRET_NAME = re.compile(r"[a-z0-9_]+")
# A Compose service's environment may hold only these names, none of them secret.
# CVA_REQUIRED_SECRETS holds secret names, never values (D-23); HTTPS_PROXY and
# NO_PROXY send api's outbound calls through egress-proxy (PLT-021). The database
# names hold an address, a secret's name and a secret file's path (DB-001, DB-002).
ENVIRONMENT_ALLOW_LIST = frozenset(
    {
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
)
# Every image the Compose file builds (PLT-020).
IMAGES = (
    "cva/api:local",
    "cva/web:local",
    "cva/egress-proxy:local",
    "cva/proxy:local",
    "cva/db:local",
)
NOT_BUILT = {
    "ingest": "A1",
    "snapshot": "the snapshot/reset item of §8.4",
    "reset": "the snapshot/reset item of §8.4",
    "golden": "the golden-set item",
    "e2e": "the §20 storyline tests",
    "record": "the LLM replay item (ADR-0009)",
    "quality": "the ADR-0017 quality report",
}
NOT_BUILT_EXIT = 2


def secret_names(root: Path) -> list[str]:
    data = yaml.safe_load((root / SECRETS_LIST).read_text(encoding="utf-8"))
    if not isinstance(data, dict) or set(data) != {"secrets"}:
        raise ValueError(f"{SECRETS_LIST.as_posix()}: must hold only a secrets list")
    names = data["secrets"]
    if not isinstance(names, list) or not all(isinstance(n, str) for n in names):
        raise ValueError(f"{SECRETS_LIST.as_posix()}: secrets must be a list of names")
    return names


def _check_names(names: Sequence[str]) -> None:
    for name in names:
        if not SECRET_NAME.fullmatch(name):
            raise ValueError(f"bad secret name {name!r}: use a-z, 0-9 and _")


def generate(folder: Path, names: Sequence[str]) -> None:
    """Create each missing secret file; keep existing ones; print only names."""
    _check_names(names)
    # The folder protects the secrets on the host (owner only); each file is
    # readable by all, so a container's non-root user can read its bind mount.
    folder.mkdir(parents=True, exist_ok=True)
    folder.chmod(0o700)
    for name in names:
        path = folder / name
        if path.exists():
            print(f"kept: {name}")
            continue
        # "\n" also on Windows: a container would read "\r" as part of the secret.
        path.write_text(secrets.token_urlsafe(48) + "\n", "ascii", newline="\n")
        path.chmod(0o644)
        print(f"created: {name}")


def check_secrets(folder: Path, names: Sequence[str]) -> int:
    missing = [n for n in names if not (folder / n).is_file()]
    if missing:
        print(f"missing secret files: {', '.join(missing)}; run `make secrets` first")
        return 1
    return 0


def _osv(cache: Path) -> Path:
    name = osv_release.release_file_for(*_platform())
    path = cache / name
    if path.is_file():
        return osv_release.install(path.read_bytes(), name, cache)
    return osv_release.download(cache)


def _trivy(cache: Path) -> Path:
    """The verified Trivy program; the archive is kept only after its checksum
    matched, and checked again each time it is used."""
    archive = trivy_release.release_file_for(*_platform())
    saved = cache / archive
    if saved.is_file():
        return trivy_release.install(saved.read_bytes(), archive, cache)
    return trivy_release.download(cache, keep_archive=True)


def _platform() -> tuple[str, str]:
    import platform

    return platform.system(), platform.machine()


def security(root: Path) -> int:
    """Every gate, each run even when an earlier one fails; fails if any failed.

    The Semgrep rules go into a temporary folder deleted after the run, never
    into the project; only the verified programs stay in `.cache/bin`."""
    with tempfile.TemporaryDirectory(prefix="cva-semgrep-") as folder:
        return _security(root, Path(folder) / "rules")


def _security(root: Path, rules: Path) -> int:
    cache = root / ".cache"
    binaries = cache / "bin"
    binaries.mkdir(parents=True, exist_ok=True)
    if security_gate.main(["fetch-semgrep-rules", str(rules)]) != 0:
        return 1
    trivy = _trivy(binaries)
    images = [arg for image in IMAGES for arg in ("--image", image)]
    runs = [
        ["bandit"],
        ["semgrep", "--rules", str(rules)],
        ["pip-audit"],
        ["osv-scanner", "--program", str(_osv(binaries))],
        [
            "trivy",
            "--program",
            str(trivy),
            "--cache-dir",
            str(cache / "trivy"),
            *images,
        ],
    ]
    codes = [security_gate.main(["--root", str(root), *run]) for run in runs]
    return 1 if any(codes) else 0


def not_built(target: str) -> int:
    print(f"make {target}: not built yet ({NOT_BUILT[target]})")
    return NOT_BUILT_EXIT


def address(root: Path) -> int:
    """Print the app's address as Docker published it for proxy (PLT-018, PLT-023)."""
    result = subprocess.run(
        ["docker", "compose", "-f", "deploy/compose.yaml", "port", "proxy", "8080"],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        print(result.stderr.strip())
        return result.returncode
    print(f"CVA is up: http://{result.stdout.strip()}/")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("secrets")
    commands.add_parser("check-secrets")
    commands.add_parser("address")
    commands.add_parser("security")
    commands.add_parser("not-built").add_argument("target", choices=sorted(NOT_BUILT))
    args = parser.parse_args(argv)
    # Messages hold "§"; a Windows console would otherwise get its own code page.
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(encoding="utf-8")
    if args.command == "not-built":
        return not_built(args.target)
    if args.command == "security":
        return security(ROOT)
    if args.command == "address":
        return address(ROOT)
    names = secret_names(ROOT)
    if args.command == "secrets":
        generate(ROOT / "secrets", names)
        return 0
    return check_secrets(ROOT / "secrets", names)


if __name__ == "__main__":
    sys.exit(main())
