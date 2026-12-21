"""Runs a downloaded program whose checksum was verified before (PLT-013).

Nothing else is in this file: it is the scope of the one Semgrep exception in
config/security-exceptions.yaml. Used by the gitleaks test helper (PLT-010) and the
security gate's OSV-Scanner run (PLT-015).
"""

import subprocess
from collections.abc import Mapping, Sequence
from pathlib import Path


def run(
    program: Path, args: Sequence[str], *, cwd: Path, env: Mapping[str, str]
) -> subprocess.CompletedProcess[str]:
    """Run `program`, an absolute path to an existing file, with `args`, no shell."""
    if not program.is_absolute():
        raise ValueError(f"The program path must be absolute: {program}")
    if not program.is_file():
        raise ValueError(f"The program path is not a file: {program}")
    return subprocess.run(
        [str(program), *args],
        cwd=cwd,
        env=dict(env),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
