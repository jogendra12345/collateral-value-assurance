"""Tests for specs/platform/spec.md: PLT-009 backend checks in CI.

Tests that add a broken workflow use the temporary git repository of
`hooked_repo.py`, never the real repository.
"""

import ast
import re
from pathlib import Path
from typing import Any

import gitleaks_release
import pytest
import yaml
from gitleaks_release import (
    CHECKSUMS,
    COMMAND,
    RELEASE_URL,
    program_for,
    release_file_for,
)
from hooked_repo import CONFIG, REPO_DIR, git, hook_line, uv
from test_platform_coverage import LAYERS_GATE_COMMAND, TOOLS_GATE_COMMAND

WORKFLOW = REPO_DIR / ".github" / "workflows" / "ci.yml"
ACTIONS = {
    "actions/checkout": ("3d3c42e5aac5ba805825da76410c181273ba90b1", "v7.0.1"),
    "astral-sh/setup-uv": ("36300bab3f61b84e19f32b6bd26b7897f3c7e951", "v10.4.2"),
    "actions/cache": ("55cc8345863c7cc4c66a329aec7e433d2d1c52a9", "v6.1.0"),
    "actions/setup-node": ("8fccf151e3ba8038c300f83b40c8fd1e94f9c5ce", "v7.2.0"),
    "actions/upload-artifact": ("cf430e030ddbb5b0abf93d22962f4752f3646cd9", "v7.0.2"),
}
BACKEND_STEPS = [
    "actions/checkout",
    "astral-sh/setup-uv",
    "actions/setup-node",
    "actions/cache",
    "uv sync --locked",
    "uv lock --check",
    "uv run ruff check",
    "uv run ruff format --check",
    "uv run mypy",
    "uv run lint-imports",
    "uv run pytest",
    LAYERS_GATE_COMMAND,
    TOOLS_GATE_COMMAND,
]
CODE_PATHS = (
    "^(backend/|frontend/|sim_external/|synthetic/"
    "|config/|prompts/|deploy/|perf/|quality/)"
)
SPEC_PATHS = "^(specs/|docs/changes/|CVA-SPEC\\.md$)"
ACTIONLINT = {
    "repo": "https://github.com/rhysd/actionlint",
    "rev": "914e7df21a07ef503a81201c76d2b11c789d3fca",
    "hooks": [{"id": "actionlint", "language_version": "1.25.0"}],
}
ACTIONLINT_TAG_COMMENT = "# frozen: v1.7.12"
ACTIONLINT_HOOK_NAME = "Lint GitHub Actions workflow files"
USES = re.compile(r"^\s*(?:-\s*)?uses:\s*(\S+)(.*)$")
PINNED = re.compile(r"^[\w.-]+/[\w./-]+@[0-9a-f]{40}$")
TAG_COMMENT = re.compile(r"^\s+# v\d+\.\d+\.\d+$")


def _workflow() -> dict[Any, Any]:
    loaded: dict[Any, Any] = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    return loaded


def _uses_values(node: Any) -> list[str]:
    """Every `uses` value in a parsed workflow, at any depth and in any YAML style."""
    if isinstance(node, dict):
        found = [str(v) for k, v in node.items() if k == "uses"]
        return found + [u for v in node.values() for u in _uses_values(v)]
    if isinstance(node, list):
        return [u for item in node for u in _uses_values(item)]
    return []


def _unpinned(text: str) -> list[str]:
    """`uses` values not pinned to a 40-character SHA, and `uses:` lines without a
    tag comment."""
    bad = [u for u in _uses_values(yaml.safe_load(text)) if not PINNED.match(u)]
    for line in text.splitlines():
        match = USES.match(line)
        if match and not TAG_COMMENT.match(match.group(2)):
            bad.append(line.strip())
    return bad


def download_urls(path: Path) -> set[str]:
    """The literal URL in each `urlopen` call of a helper (PLT-014: no dynamic URL)."""
    urls = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "urlopen"
        ):
            first = node.args[0]
            urls.add(first.value if isinstance(first, ast.Constant) else "<dynamic>")
    return urls


def download_timeout(path: Path) -> object:
    """The timeout `_fetch` sets before any download, or None (PLT-010, PLT-015)."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    constants = {
        target.id: node.value.value
        for node in tree.body
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.Constant)
        for target in node.targets
        if isinstance(target, ast.Name)
    }
    [fetch] = [
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "_fetch"
    ]
    first = fetch.body[0]
    if not (
        isinstance(first, ast.Expr)
        and isinstance(first.value, ast.Call)
        and ast.unparse(first.value.func) == "socket.setdefaulttimeout"
        and isinstance(first.value.args[0], ast.Name)
    ):
        return None
    return constants.get(first.value.args[0].id)


def _uses(action: str) -> str:
    sha, _ = ACTIONS[action]
    return f"{action}@{sha}"


SETUP_NODE_STEP = {
    "name": "Install Node.js",
    "uses": _uses("actions/setup-node"),
    "with": {
        "node-version-file": "frontend/.node-version",
        "cache": "npm",
        "cache-dependency-path": "frontend/package-lock.json",
    },
}
FRONTEND_JOB = {
    "name": "frontend",
    "runs-on": "ubuntu-latest",
    "timeout-minutes": 30,
    "env": {"NEXT_TELEMETRY_DISABLED": "1"},
    "defaults": {"run": {"working-directory": "frontend"}},
    "steps": [
        {"name": "Check out the repository", "uses": _uses("actions/checkout")},
        SETUP_NODE_STEP,
        {"name": "Install locked dependencies", "run": "npm ci"},
        {"name": "ESLint", "run": "npm run lint"},
        {"name": "Prettier check", "run": "npm run format:check"},
        {"name": "Typecheck", "run": "npm run typecheck"},
        {"name": "Tests", "run": "npm test"},
        {"name": "Build", "run": "npm run build"},
    ],
}
# PLT-021, D-24: on Linux Docker Engine, `proxy` (edge, masquerade off) has no way
# out. Exit code 3 means "blocked"; any other failure of the probe fails the step.
PROXY_PROOF_SCRIPT = "\n".join(
    [
        "set -euo pipefail",
        "probe='import socket, sys",
        "try:",
        "    socket.create_connection((sys.argv[1], 443), timeout=10).close()",
        "except OSError as error:",
        '    print("blocked:", sys.argv[1], type(error).__name__)',
        "    sys.exit(3)",
        'print("connected:", sys.argv[1])\'',
        "reach() {",
        '  container=$(docker compose -f ../deploy/compose.yaml ps --quiet "$1")',
        '  docker run --rm --network "container:$container" --entrypoint python '
        + 'cva/api:local -c "$probe" "$2"',
        "}",
        "for host in example.com generativelanguage.googleapis.com; do",
        '  status=0; reach proxy "$host" || status=$?',
        '  if [ "$status" -ne 3 ]; then',
        '    echo "::error::proxy must have no way out to $host:443 (exit $status)"',
        "    exit 1",
        "  fi",
        "done",
        "# The same probe from egress-proxy must connect: a broken probe cannot pass.",
        "reach egress-proxy generativelanguage.googleapis.com",
        "",
    ]
)
# PLT-009 steps 14 to 16: start the stack, the Linux proof, stop the stack.
PROOF_STEPS = [
    "make -C .. secrets\nmake -C .. up\n",
    PROXY_PROOF_SCRIPT,
    "make -C .. down",
]
BACKEND_JOB = {
    "name": "backend",
    "runs-on": "ubuntu-latest",
    "timeout-minutes": 45,
    "defaults": {"run": {"working-directory": "backend"}},
    "steps": [
        {"name": "Check out the repository", "uses": _uses("actions/checkout")},
        {
            "name": "Install uv",
            "uses": _uses("astral-sh/setup-uv"),
            "with": {
                "version": "0.13.15",
                "enable-cache": False,
                "cache-local-path": "${{ runner.temp }}/uv-cache",
            },
        },
        # PLT-007: the hook tests install the frontend in a temporary copy.
        SETUP_NODE_STEP,
        {
            "name": "Cache uv and pre-commit",
            "uses": _uses("actions/cache"),
            "with": {
                "path": "${{ runner.temp }}/uv-cache\n~/.cache/pre-commit\n",
                "key": "backend-${{ runner.os }}-${{ hashFiles('backend/uv.lock', "
                "'.github/semgrep/uv.lock', '.pre-commit-config.yaml') }}",
            },
        },
        {"name": "Install locked dependencies", "run": "uv sync --locked"},
        {"name": "Check the lock file is up to date", "run": "uv lock --check"},
        {"name": "ruff check", "run": "uv run ruff check"},
        {"name": "ruff format --check", "run": "uv run ruff format --check"},
        {"name": "mypy", "run": "uv run mypy"},
        {"name": "lint-imports", "run": "uv run lint-imports"},
        {"name": "pytest", "run": "uv run pytest"},
        {
            "name": "Coverage of domain and application",
            "run": LAYERS_GATE_COMMAND,
        },
        {
            "name": "Coverage of the security tools",
            "run": TOOLS_GATE_COMMAND,
        },
        {
            "name": "Start the stack",
            "run": "make -C .. secrets\nmake -C .. up\n",
        },
        {
            "name": "proxy has no way out (Linux Docker Engine)",
            "shell": "bash",
            "run": PROXY_PROOF_SCRIPT,
        },
        {"name": "Stop the stack", "if": "always()", "run": "make -C .. down"},
    ],
}


def test_plt_009_workflow_triggers_and_permissions() -> None:
    workflow = _workflow()
    # PyYAML reads the key `on` as the boolean True (YAML 1.1).
    assert set(workflow) == {"name", True, "permissions", "jobs"}
    assert workflow[True] == {
        "pull_request": {
            "types": ["opened", "synchronize", "reopened", "labeled", "unlabeled"]
        },
        "push": {"branches": ["main"]},
    }
    assert workflow["permissions"] == {"contents": "read"}
    assert set(workflow["jobs"]) == {
        "spec-check",
        "backend",
        "secrets",
        "sast",
        "dependency-scan",
        "frontend",
        "synthetic",
        "images",
    }


SYNTHETIC_JOB = {
    "name": "synthetic",
    "runs-on": "ubuntu-latest",
    "timeout-minutes": 30,
    "defaults": {"run": {"working-directory": "synthetic"}},
    "steps": [
        {"name": "Check out the repository", "uses": _uses("actions/checkout")},
        {
            "name": "Install uv",
            "uses": _uses("astral-sh/setup-uv"),
            "with": {
                "version": "0.13.15",
                "enable-cache": False,
                "cache-local-path": "${{ runner.temp }}/uv-cache",
            },
        },
        {"name": "Install locked dependencies", "run": "uv sync --locked"},
        {"name": "Check the lock file is up to date", "run": "uv lock --check"},
        {"name": "ruff check", "run": "uv run ruff check"},
        {"name": "ruff format --check", "run": "uv run ruff format --check"},
        {"name": "mypy", "run": "uv run mypy"},
        {
            "name": "Build the test image",
            "run": "docker build --target test --tag cva/synthetic-test:local .",
        },
        {
            "name": "pytest",
            "run": "docker run --rm --network none "
            '--volume "$GITHUB_WORKSPACE/config:/repo/config:ro" '
            "cva/synthetic-test:local",
        },
    ],
}


def test_syn_001_synthetic_job_matches_the_spec() -> None:
    assert _workflow()["jobs"]["synthetic"] == SYNTHETIC_JOB


def test_fe_008_frontend_job_matches_the_spec() -> None:
    assert _workflow()["jobs"]["frontend"] == FRONTEND_JOB


def test_fe_003_no_workflow_runs_npm_install() -> None:
    for path in (REPO_DIR / ".github" / "workflows").glob("*.y*ml"):
        text = path.read_text(encoding="utf-8")
        assert re.search(r"\bnpm\s+(install|i)\b", text) is None, path


def test_plt_009_backend_job_runs_the_checks_in_order() -> None:
    job = _workflow()["jobs"]["backend"]
    assert job == BACKEND_JOB
    commands = [step.get("run") or step["uses"].split("@")[0] for step in job["steps"]]
    assert commands == BACKEND_STEPS + PROOF_STEPS


def test_plt_009_every_action_in_every_workflow_is_pinned() -> None:
    workflows = sorted((REPO_DIR / ".github" / "workflows").glob("*.y*ml"))
    assert workflows == [WORKFLOW]
    text = WORKFLOW.read_text(encoding="utf-8")
    assert _unpinned(text) == []
    for line in text.splitlines():
        match = USES.match(line)
        if match:
            action, sha = match.group(1).split("@")
            assert ACTIONS[action] == (sha, match.group(2).strip()[2:]), line


@pytest.mark.parametrize(
    "step",
    [
        "- uses: actions/checkout@v7",
        "- uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1",
        "- uses: actions/checkout@3d3c42e  # v7.0.1",
        "- uses: actions/cache@main  # v6.1.0",
        "- {uses: actions/checkout@v7}",
        '- "uses": actions/checkout@v7',
    ],
)
def test_plt_009_unpinned_action_is_detected(step: str) -> None:
    assert _unpinned(f"steps:\n  {step}\n") != []


def test_plt_009_spec_check_job_is_kept_and_fixed() -> None:
    text = WORKFLOW.read_text(encoding="utf-8")
    job = _workflow()["jobs"]["spec-check"]
    assert set(job) == {"if", "runs-on", "timeout-minutes", "env", "steps"}
    assert job["timeout-minutes"] == 30
    assert "github.event_name == 'pull_request'" in job["if"]
    assert "no-spec-change" in job["if"]
    assert job["env"] == {"CODE_PATHS": CODE_PATHS, "SPEC_PATHS": SPEC_PATHS}
    checkout, check = job["steps"]
    assert checkout == {
        "uses": _uses("actions/checkout"),
        "with": {"fetch-depth": 0},
    }
    assert set(check) == {"name", "run"}
    assert "§8.6" not in text
    assert "ADR-0018 repository layout" in text
    assert "ADR-0007" not in text


def test_plt_009_config_has_the_pinned_actionlint_hook() -> None:
    text = (REPO_DIR / CONFIG).read_text(encoding="utf-8")
    config = yaml.safe_load(text)
    assert config["repos"][2] == ACTIONLINT
    assert f"rev: {ACTIONLINT['rev']}  {ACTIONLINT_TAG_COMMENT}" in text


def _actionlint(repo: Path) -> tuple[int, str]:
    command = ("run", "--directory", "backend", "pre-commit", "run")
    result = uv(repo, *command, "actionlint", "--all-files")
    return result.returncode, result.stdout + result.stderr


def test_plt_009_actionlint_passes_on_the_workflow() -> None:
    code, output = _actionlint(REPO_DIR)
    assert code == 0, output
    assert hook_line(output, ACTIONLINT_HOOK_NAME).endswith("Passed"), output


def test_plt_009_broken_workflow_is_caught_by_actionlint(repo: Path) -> None:
    broken = repo / ".github" / "workflows" / "broken.yml"
    broken.parent.mkdir(parents=True, exist_ok=True)
    broken.write_text(
        "on: push\njobs:\n  x:\n    runs-on: ubuntu-latest\n"
        "    steps:\n      - run: echo ${{ github.no_such_context }}\n",
        encoding="utf-8",
    )
    # `pre-commit run --all-files` checks the files git knows about.
    assert git(repo, "add", ".github/workflows/broken.yml").returncode == 0
    code, output = _actionlint(repo)
    assert code != 0, output
    assert hook_line(output, ACTIONLINT_HOOK_NAME).endswith("Failed"), output


def _secrets_script() -> str:
    """PLT-010's script, built from the test helper's URL, file name and command."""
    name = release_file_for("Linux", "x86_64")
    checksums = CHECKSUMS.relative_to(REPO_DIR).as_posix()
    program = program_for(name)
    return "\n".join(
        [
            "set -euo pipefail",
            "curl --fail --location --proto '=https' --proto-redir '=https' "
            + f"--output {name} {RELEASE_URL}{name}",
            f"grep ' {name}$' {checksums} | sha256sum --check --strict -",
            f"tar -xzf {name} {program}",
            f'env -i PATH="$PATH" HOME="$HOME" ./{program} ' + " ".join(COMMAND),
            "",
        ]
    )


def test_plt_010_secrets_job_matches_the_spec() -> None:
    workflow = _workflow()
    # The triggers and permissions the job runs under (PyYAML reads `on` as True).
    assert set(workflow) == {"name", True, "permissions", "jobs"}
    assert set(workflow[True]) == {"pull_request", "push"}
    assert workflow[True]["push"] == {"branches": ["main"]}
    assert workflow["permissions"] == {"contents": "read"}
    job = workflow["jobs"]["secrets"]
    assert job == {
        "name": "secrets",
        "runs-on": "ubuntu-latest",
        "timeout-minutes": 30,
        "steps": [
            {
                "name": "Check out the repository with its whole history",
                "uses": _uses("actions/checkout"),
                "with": {"fetch-depth": 0},
            },
            {
                "name": "Scan the whole history with gitleaks",
                "shell": "bash",
                "run": _secrets_script(),
            },
        ],
    }


def test_plt_010_download_urls_are_the_release_files() -> None:
    assert download_urls(Path(gitleaks_release.__file__)) == {
        RELEASE_URL + release_file_for("Linux", "x86_64"),
        RELEASE_URL + release_file_for("Windows", "AMD64"),
    }


def test_plt_010_download_has_a_timeout_before_any_request() -> None:
    assert download_timeout(Path(gitleaks_release.__file__)) == 120


def test_plt_010_missing_download_timeout_is_detected(tmp_path: Path) -> None:
    source = Path(gitleaks_release.__file__).read_text(encoding="utf-8")
    copy = tmp_path / "gitleaks_release.py"
    copy.write_text(
        source.replace("    socket.setdefaulttimeout(DOWNLOAD_TIMEOUT_SECONDS)\n", ""),
        encoding="utf-8",
    )
    assert download_timeout(copy) is None


def test_plt_009_every_job_has_its_timeout() -> None:
    """45 minutes for `backend` (image builds and the stack in its tests), 30 for
    every other job."""
    jobs = _workflow()["jobs"]
    assert {name: job.get("timeout-minutes") for name, job in jobs.items()} == {
        name: 45 if name == "backend" else 30 for name in jobs
    }


def test_plt_010_secrets_job_checks_before_it_extracts_and_runs() -> None:
    lines = _workflow()["jobs"]["secrets"]["steps"][1]["run"].splitlines()
    order = ["curl ", "grep ", "tar ", "env -i "]
    starts = [
        next(i for i, line in enumerate(lines) if line.startswith(o)) for o in order
    ]
    assert starts == sorted(starts)
    assert "sha256sum --check --strict -" in lines[starts[1]]


def test_plt_010_secrets_job_has_no_gitleaks_variable() -> None:
    workflow = _workflow()
    job = workflow["jobs"]["secrets"]
    assert "GITLEAKS_" not in WORKFLOW.read_text(encoding="utf-8")
    assert "env" not in job
    assert all("env" not in step for step in job["steps"])
