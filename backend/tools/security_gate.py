"""Security gate for the scanners (PLT-013 to PLT-015, PLT-020; SEC-61 to SEC-63).

For one scanner it validates the exceptions file, runs the scanner with its fixed
command, removes the findings an exception covers, and fails if a blocking finding
is left. It prints the scanner, id and location of each finding, never the code or
text it matched.

Run in backend/: uv run python tools/security_gate.py <scanner> [...]
"""

import argparse
import datetime as dt
import json
import os
import posixpath
import re
import subprocess
import sys
import tempfile
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import verified_binary
import yaml

BACKEND_DIR = Path(__file__).resolve().parents[1]
ROOT = BACKEND_DIR.parent
SEMGREP_PROJECT = ROOT / ".github" / "semgrep"
EXCEPTIONS_FILE = Path("config") / "security-exceptions.yaml"
SETTING_FILE = Path("config") / "defaults" / "security-gate.yaml"
SETTING = "exception_max_days_ahead"
SCANNERS = ("bandit", "semgrep", "pip-audit", "osv-scanner", "trivy")
SAST_SCANNERS = ("bandit", "semgrep")
FIELDS = ("scanner", "id", "scope", "owner", "reason", "expires")
ISO_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
GLOB_CHARACTERS = frozenset("*?[]")

# -q: above 50 files Bandit prints a progress bar on stdout at log level INFO,
# which would break the JSON; -q raises the level and changes no finding.
BANDIT_ARGS = (
    "-r",
    "src",
    "tests",
    "tools",
    "../synthetic/src",
    "../synthetic/tests",
    "--severity-level",
    "high",
    "-f",
    "json",
    "-q",
)
SEMGREP_RULES_REPO = "https://github.com/semgrep/semgrep-rules"
SEMGREP_RULES_COMMIT = "42b26ef1bb1f6335270e25cc27133deb16edd416"
SEMGREP_ARGS = (
    "--metrics=off",
    "--json",
    "backend/src",
    "backend/tests",
    "backend/tools",
    "synthetic/src",
    "synthetic/tests",
    "frontend",
)
# The folders of the pinned rules that the gate runs (PLT-014).
SEMGREP_RULE_FOLDERS = ("python", "javascript", "typescript")
# Trivy (PLT-020): LOW and MEDIUM never block; HIGH, CRITICAL and any other
# severity (Trivy's UNKNOWN, or a new one) block once a fixed version exists.
TRIVY_NOT_BLOCKING = frozenset({"LOW", "MEDIUM"})
TRIVY_SCAN_ARGS = ("image", "--scanners", "vuln,secret", "--format", "json", "--quiet")
TRIVY_SBOM_ARGS = ("image", "--format", "cyclonedx", "--quiet")
# Every other Semgrep severity blocks: WARNING, ERROR, MEDIUM, HIGH, CRITICAL, and
# any severity Semgrep may add later (fail closed).
SEMGREP_NOT_BLOCKING = frozenset({"INFO", "LOW"})
EXPORT_ARGS = (
    "export",
    "--locked",
    "--all-groups",
    "--no-emit-project",
    "--format",
    "requirements-txt",
)
PIP_AUDIT_ARGS = ("--require-hashes", "--disable-pip", "--strict", "-f", "json")
# The locked projects whose dependencies are scanned (PLT-015), from the root.
LOCKED_PROJECTS = ("backend", ".github/semgrep", "synthetic")
OSV_ARGS = (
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
# Every scanner exits 0 with no findings and 1 with findings; anything else fails.
SCAN_EXIT_CODES = (0, 1)


class GateError(Exception):
    """The gate cannot pass: invalid exceptions or setting, or bad scanner output."""


@dataclass(frozen=True)
class Entry:
    """One exception from the exceptions file."""

    scanner: str
    id: str
    scope: str
    owner: str
    reason: str
    expires: dt.date


@dataclass(frozen=True)
class Finding:
    """One scanner finding; `path` for SAST, `package` for dependency scanners."""

    scanner: str
    id: str
    aliases: tuple[str, ...]
    location: str
    path: str
    package: str
    blocking: bool


# --- the exceptions file and the setting -------------------------------------


def _read_yaml(root: Path, relative: Path) -> object:
    try:
        return yaml.safe_load((root / relative).read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, ValueError, yaml.YAMLError) as error:
        raise GateError(
            f"{relative.as_posix()}: cannot be read as YAML ({type(error).__name__})"
        ) from error


def max_days_ahead(root: Path) -> int:
    """The time-box from config/defaults/security-gate.yaml."""
    data = _read_yaml(root, SETTING_FILE)
    value = (
        data.get(SETTING) if isinstance(data, dict) and set(data) == {SETTING} else None
    )
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise GateError(
            f"{SETTING_FILE.as_posix()}: must hold only {SETTING}, "
            "a whole number of days of at least 1"
        )
    return value


def _text(value: object, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise GateError(f"{field} must be non-empty text")
    return value.strip()


def _date(value: object) -> dt.date:
    if isinstance(value, dt.date) and not isinstance(value, dt.datetime):
        return value
    if isinstance(value, str) and ISO_DATE.fullmatch(value):
        try:
            return dt.date.fromisoformat(value)
        except ValueError:
            pass
    raise GateError("expires must be a date (YYYY-MM-DD)")


def _sast_scope(scope: str, root: Path) -> str:
    """A SAST scope: an existing file, by its exact path from the repository root."""
    path = Path(scope)
    if (
        GLOB_CHARACTERS & set(scope)
        or "\\" in scope
        or scope.startswith("/")
        or path.is_absolute()
        or any(part in ("", ".", "..") for part in scope.split("/"))
    ):
        raise GateError(
            "scope must be an exact file path from the repository root, "
            "without glob characters"
        )
    if not (root / path).is_file():
        raise GateError(f"scope {scope} is not a file in the repository")
    return scope


def _entry(raw: object, today: dt.date, days: int, root: Path) -> Entry:
    if not isinstance(raw, dict):
        raise GateError("must be a mapping of the six fields")
    problems = [f"missing {field}" for field in FIELDS if field not in raw]
    problems += [f"unknown {key}" for key in sorted(map(str, raw)) if key not in FIELDS]
    if problems:
        raise GateError("; ".join(problems))
    scanner = _text(raw["scanner"], "scanner")
    if scanner not in SCANNERS:
        raise GateError(f"unknown scanner {scanner!r}")
    expires = _date(raw["expires"])
    if expires < today:
        raise GateError(f"expired on {expires.isoformat()}")
    if expires > today + dt.timedelta(days=days):
        raise GateError(f"expires {expires.isoformat()}, more than {days} days ahead")
    scope = _text(raw["scope"], "scope")
    if scanner in SAST_SCANNERS:
        scope = _sast_scope(scope, root)
    return Entry(
        scanner=scanner,
        id=_text(raw["id"], "id"),
        scope=scope,
        owner=_text(raw["owner"], "owner"),
        reason=_text(raw["reason"], "reason"),
        expires=expires,
    )


def load_entries(root: Path, today: dt.date) -> list[Entry]:
    """Every exception, after checking each one; any problem fails the gate."""
    data = _read_yaml(root, EXCEPTIONS_FILE)
    if (
        not isinstance(data, dict)
        or set(data) != {"exceptions"}
        or not isinstance(data["exceptions"], list)
    ):
        raise GateError(
            f"{EXCEPTIONS_FILE.as_posix()}: must hold only an `exceptions` list"
        )
    days = max_days_ahead(root)
    entries: list[Entry] = []
    problems: list[str] = []
    first: dict[tuple[str, str, str], int] = {}
    for position, raw in enumerate(data["exceptions"], start=1):
        try:
            entry = _entry(raw, today, days, root)
        except GateError as error:
            problems.append(f"exception {position}: {error}")
            continue
        key = (entry.scanner, entry.id, _scope_key(entry))
        if key in first:
            problems.append(
                f"exception {position}: same scanner, id and scope as "
                f"exception {first[key]}"
            )
            continue
        first[key] = position
        entries.append(entry)
    if problems:
        raise GateError(f"{EXCEPTIONS_FILE.as_posix()}:\n" + "\n".join(problems))
    return entries


# --- matching ------------------------------------------------------------------


def normalise(name: str) -> str:
    """A package name compared the PyPI way: case and `-_.` runs ignored."""
    return re.sub(r"[-_.]+", "-", name).lower()


def _scope_key(entry: Entry) -> str:
    """The scope as matching compares it: a path (a SAST file, or a file in an
    image, which starts with "/"), or a normalised package name."""
    if entry.scanner in SAST_SCANNERS or (
        entry.scanner == "trivy" and entry.scope.startswith("/")
    ):
        return entry.scope
    return normalise(entry.scope)


def covers(entry: Entry, finding: Finding) -> bool:
    if entry.scanner != finding.scanner:
        return False
    if entry.id not in (finding.id, *finding.aliases):
        return False
    if finding.scanner in SAST_SCANNERS or finding.path:
        return finding.path == entry.scope
    return _scope_key(entry) == finding.package


def split(
    findings: Sequence[Finding], entries: Sequence[Entry]
) -> tuple[list[Finding], list[Finding], list[Entry]]:
    """(blocking findings left, excepted findings, exceptions that matched nothing).

    Findings that do not block (Semgrep INFO, Bandit below high) are in neither list.
    """
    blocking: list[Finding] = []
    excepted: list[Finding] = []
    used: set[Entry] = set()
    for finding in findings:
        if not finding.blocking:
            continue
        entry = next((e for e in entries if covers(e, finding)), None)
        if entry is None:
            blocking.append(finding)
        else:
            excepted.append(finding)
            used.add(entry)
    return blocking, excepted, [e for e in entries if e not in used]


def report(
    scanner: str,
    blocking: Sequence[Finding],
    excepted: Sequence[Finding],
    unused: Sequence[Entry],
    info: Sequence[Finding] = (),
) -> list[str]:
    """Scanner, id and location of each finding; never the matched code or text."""
    lines = [f"blocking: {f.scanner} {f.id} {f.location}" for f in blocking]
    lines += [f"excepted: {f.scanner} {f.id} {f.location}" for f in excepted]
    lines += [f"not blocking: {f.scanner} {f.id} {f.location}" for f in info]
    lines += [
        f"unused exception: {e.scanner} {e.id} {e.scope} (expires {e.expires})"
        for e in unused
    ]
    lines.append(
        f"{scanner}: {len(blocking)} blocking, {len(excepted)} excepted, "
        f"{len(info)} not blocking"
    )
    return lines


# --- scanner output ------------------------------------------------------------


def _mapping(data: object, keys: Sequence[str], scanner: str) -> dict[str, Any]:
    if not isinstance(data, dict) or any(key not in data for key in keys):
        raise GateError(f"{scanner}: unexpected output (expected {', '.join(keys)})")
    return data


def _list(data: object, scanner: str) -> list[Any]:
    if not isinstance(data, list):
        raise GateError(f"{scanner}: unexpected output (expected a list)")
    return data


def _posix(path: str) -> str:
    text = path.replace("\\", "/")
    while text.startswith("./"):
        text = text[2:]
    return text


def read_output(scanner: str, code: int, stdout: str) -> object:
    """The scanner's JSON, if it exited with a "no findings" or "findings" code."""
    if code not in SCAN_EXIT_CODES:
        raise GateError(f"{scanner} exited with code {code}")
    try:
        return json.loads(stdout)
    except json.JSONDecodeError as error:
        raise GateError(f"{scanner} did not print JSON") from error


def bandit_findings(data: object) -> list[Finding]:
    top = _mapping(data, ("results", "errors"), "bandit")
    errors = _list(top["errors"], "bandit")
    if errors:
        raise GateError(f"bandit could not process {len(errors)} file(s)")
    findings = []
    for result in _list(top["results"], "bandit"):
        keys = ("test_id", "filename", "line_number", "issue_severity")
        item = _mapping(result, keys, "bandit")
        path = posixpath.normpath("backend/" + _posix(str(item["filename"])))
        findings.append(
            Finding(
                scanner="bandit",
                id=str(item["test_id"]),
                aliases=(),
                location=f"{path}:{item['line_number']}",
                path=path,
                package="",
                blocking=item["issue_severity"] == "HIGH",
            )
        )
    return findings


def semgrep_findings(data: object) -> list[Finding]:
    top = _mapping(data, ("results", "errors"), "semgrep")
    errors = _list(top["errors"], "semgrep")
    if errors:
        raise GateError(f"semgrep reported {len(errors)} error(s)")
    findings = []
    for result in _list(top["results"], "semgrep"):
        item = _mapping(result, ("check_id", "path", "start", "extra"), "semgrep")
        line = _mapping(item["start"], ("line",), "semgrep")["line"]
        severity = str(_mapping(item["extra"], ("severity",), "semgrep")["severity"])
        path = _posix(str(item["path"]))
        findings.append(
            Finding(
                scanner="semgrep",
                id=str(item["check_id"]).rsplit(".", 1)[-1],
                aliases=(),
                location=f"{path}:{line}",
                path=path,
                package="",
                blocking=severity.upper() not in SEMGREP_NOT_BLOCKING,
            )
        )
    return findings


def _advisory(
    scanner: str, package: str, version: str, vuln: object
) -> tuple[str, tuple[str, ...]]:
    item = _mapping(vuln, ("id",), scanner)
    aliases = _list(item.get("aliases", []), scanner)
    if not isinstance(item["id"], str) or not all(isinstance(a, str) for a in aliases):
        raise GateError(f"{scanner}: unexpected advisory for {package}=={version}")
    return item["id"], tuple(aliases)


def _dependency_findings(
    scanner: str, package: str, version: str, vulns: list[Any]
) -> list[Finding]:
    found: dict[str, Finding] = {}
    for vuln in vulns:
        advisory, aliases = _advisory(scanner, package, version, vuln)
        found.setdefault(
            advisory,
            Finding(
                scanner=scanner,
                id=advisory,
                aliases=aliases,
                location=f"{package}=={version}",
                path="",
                package=package,
                blocking=True,
            ),
        )
    return list(found.values())


def pip_audit_findings(data: object) -> list[Finding]:
    top = _mapping(data, ("dependencies",), "pip-audit")
    findings = []
    for dependency in _list(top["dependencies"], "pip-audit"):
        item = _mapping(dependency, ("name",), "pip-audit")
        if "skip_reason" in item:
            raise GateError(f"pip-audit could not audit {item['name']}")
        item = _mapping(dependency, ("name", "version", "vulns"), "pip-audit")
        package = normalise(str(item["name"]))
        vulns = _list(item["vulns"], "pip-audit")
        findings += _dependency_findings(
            "pip-audit", package, str(item["version"]), vulns
        )
    return findings


def osv_findings(data: object) -> list[Finding]:
    top = _mapping(data, ("results",), "osv-scanner")
    findings = []
    for result in _list(top["results"], "osv-scanner"):
        for entry in _list(
            _mapping(result, ("packages",), "osv-scanner")["packages"], "osv-scanner"
        ):
            item = _mapping(entry, ("package", "vulnerabilities"), "osv-scanner")
            package = _mapping(item["package"], ("name", "version"), "osv-scanner")
            vulns = _list(item["vulnerabilities"], "osv-scanner")
            findings += _dependency_findings(
                "osv-scanner",
                normalise(str(package["name"])),
                str(package["version"]),
                vulns,
            )
    return findings


def _trivy_vulnerability(image: str, vuln: object) -> Finding:
    keys = ("VulnerabilityID", "PkgName", "InstalledVersion", "Severity")
    item = _mapping(vuln, keys, "trivy")
    package = normalise(str(item["PkgName"]))
    severity = str(item["Severity"]).upper()
    fixed = bool(str(item.get("FixedVersion") or "").strip())
    return Finding(
        scanner="trivy",
        id=str(item["VulnerabilityID"]),
        aliases=(),
        location=f"{image} {package}=={item['InstalledVersion']}",
        path="",
        package=package,
        blocking=fixed and severity not in TRIVY_NOT_BLOCKING,
    )


def _trivy_secret(image: str, target: str, secret: object) -> Finding:
    item = _mapping(secret, ("RuleID", "StartLine"), "trivy")
    return Finding(
        scanner="trivy",
        id=str(item["RuleID"]),
        aliases=(),
        location=f"{image} {target}:{item['StartLine']}",
        path=target,
        package="",
        blocking=True,
    )


def trivy_findings(data: object) -> list[Finding]:
    """Findings from one Trivy JSON report per image (vulnerabilities, secrets)."""
    findings = []
    for report_data in _list(data, "trivy"):
        top = _mapping(report_data, ("ArtifactName",), "trivy")
        image = str(top["ArtifactName"])
        for result in _list(top.get("Results") or [], "trivy"):
            item = _mapping(result, ("Target", "Class"), "trivy")
            if item["Class"] == "secret":
                secrets = _list(
                    _mapping(item, ("Secrets",), "trivy")["Secrets"], "trivy"
                )
                findings += [
                    _trivy_secret(image, str(item["Target"]), s) for s in secrets
                ]
            else:
                vulns = _list(item.get("Vulnerabilities") or [], "trivy")
                findings += [_trivy_vulnerability(image, v) for v in vulns]
    return findings


PARSERS: dict[str, Callable[[object], list[Finding]]] = {
    "bandit": bandit_findings,
    "semgrep": semgrep_findings,
    "pip-audit": pip_audit_findings,
    "osv-scanner": osv_findings,
    "trivy": trivy_findings,
}


# --- running the scanners --------------------------------------------------------


def _child_env() -> dict[str, str]:
    """This environment without the caller's virtual environment."""
    env = {key: value for key, value in os.environ.items() if key != "VIRTUAL_ENV"}
    env["SEMGREP_ENABLE_VERSION_CHECK"] = "0"
    return env


def _uv(args: Sequence[str], cwd: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["uv", *args],
        cwd=cwd,
        env=_child_env(),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )


def _git(args: Sequence[str], cwd: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )


def fetch_semgrep_rules(folder: Path) -> None:
    """The Semgrep rules at the pinned commit, fetched with git into `folder`."""
    folder.mkdir(parents=True, exist_ok=True)
    for args in (
        ("init", "--quiet"),
        ("fetch", "--quiet", "--depth", "1", SEMGREP_RULES_REPO, SEMGREP_RULES_COMMIT),
        ("-c", "advice.detachedHead=false", "checkout", "--quiet", "FETCH_HEAD"),
    ):
        result = _git(args, folder)
        if result.returncode != 0:
            raise GateError(f"git {' '.join(args[:2])} failed: {result.stderr.strip()}")
    head = _git(("rev-parse", "HEAD"), folder).stdout.strip()
    if head != SEMGREP_RULES_COMMIT:
        raise GateError(f"the Semgrep rules are at {head}, not {SEMGREP_RULES_COMMIT}")


def run_bandit(root: Path) -> object:
    command = ("run", "--locked", "--project", str(BACKEND_DIR), "bandit", *BANDIT_ARGS)
    result = _uv(command, root / "backend")
    return read_output("bandit", result.returncode, result.stdout)


def run_semgrep(root: Path, rules: Path) -> object:
    configs: list[str] = []
    for folder in SEMGREP_RULE_FOLDERS:
        config = rules / folder
        if not config.is_dir():
            raise GateError(f"no {folder}/ folder in the Semgrep rules at {rules}")
        configs += ["--config", str(config)]
    command = ("run", "--locked", "--project", str(SEMGREP_PROJECT), "semgrep", "scan")
    result = _uv((*command, *configs, *SEMGREP_ARGS), root)
    return read_output("semgrep", result.returncode, result.stdout)


def _export(root: Path, project: str, requirements: Path) -> None:
    """The hash-locked requirements of one locked project, from its uv.lock."""
    args = (*EXPORT_ARGS, "--project", str(root / project), "-o", str(requirements))
    exported = _uv(args, root)
    if exported.returncode != 0:
        raise GateError(
            f"uv export of {project} exited with code {exported.returncode}"
        )


def run_pip_audit(root: Path) -> object:
    """pip-audit's JSON for every locked project, its dependencies in one list."""
    with tempfile.TemporaryDirectory() as folder:
        files = [
            Path(folder) / f"requirements-{n}.txt" for n in range(len(LOCKED_PROJECTS))
        ]
        for project, requirements in zip(LOCKED_PROJECTS, files, strict=True):
            _export(root, project, requirements)
        command = ("run", "--locked", "--project", str(BACKEND_DIR), "pip-audit")
        dependencies: list[Any] = []
        for requirements in files:
            result = _uv(
                (*command, "-r", str(requirements), *PIP_AUDIT_ARGS), root / "backend"
            )
            data = read_output("pip-audit", result.returncode, result.stdout)
            top = _mapping(data, ("dependencies",), "pip-audit")
            dependencies += _list(top["dependencies"], "pip-audit")
        return {"dependencies": dependencies}


def run_osv_scanner(root: Path, program: Path) -> object:
    result = verified_binary.run(program, OSV_ARGS, cwd=root, env=_child_env())
    return read_output("osv-scanner", result.returncode, result.stdout)


def _trivy(program: Path, args: Sequence[str], cache: Path, root: Path) -> str:
    cache_args = ("--cache-dir", str(cache))
    result = verified_binary.run(
        program, (*args, *cache_args), cwd=root, env=_child_env()
    )
    if result.returncode != 0:
        raise GateError(f"trivy exited with code {result.returncode}")
    return result.stdout


def run_trivy(root: Path, program: Path, cache: Path, images: Sequence[str]) -> object:
    reports = []
    for image in images:
        stdout = _trivy(program, (*TRIVY_SCAN_ARGS, image), cache, root)
        reports.append(read_output("trivy", 0, stdout))
    return reports


def sbom_file(image: str) -> str:
    """The SBOM file name for an image reference, such as cva-api-local.cdx.json."""
    return re.sub(r"[^A-Za-z0-9.-]+", "-", image) + ".cdx.json"


def write_sboms(
    root: Path, program: Path, cache: Path, images: Sequence[str], output: Path
) -> None:
    """A CycloneDX SBOM per image (SEC-63)."""
    output.mkdir(parents=True, exist_ok=True)
    for image in images:
        target = output / sbom_file(image)
        _trivy(program, (*TRIVY_SBOM_ARGS, "--output", str(target), image), cache, root)
        try:
            sbom = json.loads(target.read_text(encoding="utf-8"))
        except (OSError, ValueError) as error:
            raise GateError(f"trivy wrote no SBOM for {image}") from error
        if not isinstance(sbom, dict) or sbom.get("bomFormat") != "CycloneDX":
            raise GateError(f"trivy did not write a CycloneDX SBOM for {image}")
        print(f"sbom: {image} -> {target.name}")


def _scan(args: argparse.Namespace, root: Path) -> object:
    if args.command == "bandit":
        return run_bandit(root)
    if args.command == "semgrep":
        return run_semgrep(root, Path(args.rules))
    if args.command == "pip-audit":
        return run_pip_audit(root)
    if args.command == "trivy":
        return run_trivy(root, Path(args.program), Path(args.cache_dir), args.image)
    return run_osv_scanner(root, Path(args.program))


# --- command line ----------------------------------------------------------------


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=str(ROOT), help="repository root")
    commands = parser.add_subparsers(dest="command", required=True)
    fetch = commands.add_parser("fetch-semgrep-rules")
    fetch.add_argument("folder")
    commands.add_parser("bandit")
    commands.add_parser("semgrep").add_argument("--rules", required=True)
    commands.add_parser("pip-audit")
    commands.add_parser("osv-scanner").add_argument("--program", required=True)
    for name in ("trivy", "sbom"):
        trivy = commands.add_parser(name)
        trivy.add_argument("--program", required=True)
        trivy.add_argument("--cache-dir", required=True)
        trivy.add_argument("--image", action="append", required=True)
        if name == "sbom":
            trivy.add_argument("--output", required=True)
    return parser


def _gate(args: argparse.Namespace) -> int:
    root = Path(args.root)
    today = dt.datetime.now(dt.UTC).date()
    entries = [e for e in load_entries(root, today) if e.scanner == args.command]
    findings = PARSERS[args.command](_scan(args, root))
    blocking, excepted, unused = split(findings, entries)
    info = [f for f in findings if not f.blocking]
    for line in report(args.command, blocking, excepted, unused, info):
        print(line)
    return 1 if blocking else 0


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        if args.command == "fetch-semgrep-rules":
            fetch_semgrep_rules(Path(args.folder))
            print(f"semgrep rules at {SEMGREP_RULES_COMMIT}")
            return 0
        if args.command == "sbom":
            write_sboms(
                Path(args.root),
                Path(args.program),
                Path(args.cache_dir),
                args.image,
                Path(args.output),
            )
            return 0
        return _gate(args)
    except (GateError, ValueError) as error:
        print(f"security gate failed: {error}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
