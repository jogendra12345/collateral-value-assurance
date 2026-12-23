"""Tests for specs/platform/spec.md: PLT-019 Makefile commands."""

import re
from pathlib import Path

import pytest
import stack
from container import make
from hooked_repo import REPO_DIR

UV = "uv run --directory backend"
COMPOSE = "docker compose -f deploy/compose.yaml"
TARGETS = [
    "up",
    "ingest",
    "snapshot",
    "reset",
    "check",
    "golden",
    "security",
    "e2e",
    "record",
    "quality",
    "secrets",
    "down",
]
NOT_BUILT = {
    "ingest": "A1",
    "snapshot": "the snapshot/reset item of §8.4",
    "reset": "the snapshot/reset item of §8.4",
    "golden": "the golden-set item",
    "e2e": "the §20 storyline tests",
    "record": "the LLM replay item (ADR-0009)",
    "quality": "the ADR-0017 quality report",
}
WORKING = {
    "secrets": [f"{UV} python tools/stack.py secrets"],
    "up": [
        f"{UV} python tools/stack.py check-secrets",
        f"{COMPOSE} up --build --wait --wait-timeout 300",
        f"{UV} python tools/stack.py address",
    ],
    "down": [f"{COMPOSE} down"],
    "check": [
        "uv sync --locked --directory backend",
        "uv lock --check --directory backend",
        f"{UV} ruff check",
        f"{UV} ruff format --check",
        f"{UV} mypy",
        f"{UV} lint-imports",
        f"{UV} pytest",
        f'{UV} coverage report --include="src/cva/domain/*,src/cva/application/*" '
        "--fail-under=90",
        f'{UV} coverage report --include="tools/security_gate.py,'
        'tools/verified_binary.py" --fail-under=90',
        "uv sync --locked --directory synthetic",
        "uv lock --check --directory synthetic",
        "uv run --directory synthetic ruff check",
        "uv run --directory synthetic ruff format --check",
        "uv run --directory synthetic mypy",
        'uv run --directory synthetic pytest -m "not pdf"',
        "npm ci --prefix frontend",
        "npm run lint --prefix frontend",
        "npm run format:check --prefix frontend",
        "npm run typecheck --prefix frontend",
        "npm test --prefix frontend",
        "npm run build --prefix frontend",
    ],
    "security": [f"{COMPOSE} build", f"{UV} python tools/stack.py security"],
}


def test_plt_019_makefile_has_exactly_the_targets() -> None:
    text = (REPO_DIR / "Makefile").read_text(encoding="utf-8")
    phony = re.search(r"^\.PHONY:(.*)$", text, re.MULTILINE)
    assert phony is not None
    assert phony.group(1).split() == TARGETS
    declared = re.findall(r"^([a-z0-9]+):", text, re.MULTILINE)
    assert sorted(declared) == sorted(TARGETS)
    assert set(WORKING) | set(NOT_BUILT) == set(TARGETS)


@pytest.mark.parametrize("target", sorted(WORKING))
def test_plt_019_working_target_runs_exactly_its_commands(target: str) -> None:
    result = make("-n", target)
    assert result.returncode == 0, result.stdout + result.stderr
    assert result.stdout.splitlines() == WORKING[target]


@pytest.mark.parametrize("target", sorted(NOT_BUILT))
def test_plt_019_not_built_target_says_so_and_fails(target: str) -> None:
    result = make("--no-print-directory", target)
    lines = (result.stdout + result.stderr).splitlines()
    assert f"make {target}: not built yet ({NOT_BUILT[target]})" in lines
    assert result.returncode != 0
    assert "Error 2" in result.stdout + result.stderr


def test_plt_019_security_keeps_no_semgrep_rules_in_the_project(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`make security` fetches the rules into a temporary folder, deleted after
    the run; only the verified programs stay in `.cache/bin` (no scanner runs)."""
    calls: list[list[str]] = []

    def fake_gate(argv: list[str]) -> int:
        calls.append(list(argv))
        if argv[0] == "fetch-semgrep-rules":
            Path(argv[1]).mkdir(parents=True)
            (Path(argv[1]) / ".semgrepignore").write_text("", encoding="utf-8")
        return 0

    monkeypatch.setattr(stack.security_gate, "main", fake_gate)
    monkeypatch.setattr(stack, "_trivy", lambda cache: cache / "trivy")
    monkeypatch.setattr(stack, "_osv", lambda cache: cache / "osv-scanner")
    assert stack.security(tmp_path) == 0
    [fetch] = [c for c in calls if c[0] == "fetch-semgrep-rules"]
    rules = Path(fetch[1])
    assert not rules.is_relative_to(tmp_path)
    assert not rules.exists()
    [semgrep] = [c for c in calls if "semgrep" in c]
    assert semgrep[semgrep.index("--rules") + 1] == str(rules)
    assert sorted(p.relative_to(tmp_path).as_posix() for p in tmp_path.rglob("*")) == [
        ".cache",
        ".cache/bin",
    ]


def test_plt_019_tests_run_make_without_an_outer_make(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Under `make check` the tests' own `make` ignores the outer make's state."""
    monkeypatch.setenv("MAKELEVEL", "1")
    monkeypatch.setenv("MAKEFLAGS", "n")
    monkeypatch.setenv("MFLAGS", "-n")
    result = make("-n", "down")
    assert result.stdout.splitlines() == WORKING["down"]
