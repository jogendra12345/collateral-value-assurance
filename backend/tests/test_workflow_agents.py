"""Tests for specs/workflow/spec.md: WF-001 and WF-002 agents, WF-005 database standard.

They check the agents' settings and the rules their instructions must hold. How well the
agents judge real code is tried by hand and recorded in the change record.
"""

from pathlib import Path

import pytest
import yaml
from hooked_repo import REPO_DIR

AGENTS = REPO_DIR / ".claude" / "agents"
DATABASE_STANDARD = REPO_DIR / "docs" / "standards" / "database.md"
RESULT_LINES = ["RESULT: PASS", "RESULT: FINDINGS"]


def _agent(name: str) -> tuple[dict[str, object], str]:
    text = (AGENTS / f"{name}.md").read_text(encoding="utf-8")
    _, settings, instructions = text.split("---\n", 2)
    loaded = yaml.safe_load(settings)
    assert isinstance(loaded, dict)
    return loaded, " ".join(instructions.split())


@pytest.mark.parametrize(
    ("name", "tools"),
    [
        (
            "tester",
            {"Read", "Grep", "Glob", "Edit", "Write", "Bash", "PowerShell"},
        ),
        ("code-reviewer", {"Read", "Grep", "Glob"}),
    ],
)
def test_wf_001_wf_002_agent_settings_match_the_spec(
    name: str, tools: set[str]
) -> None:
    settings, _ = _agent(name)
    # An unknown or extra setting (for example permissionMode) would widen the agent.
    assert set(settings) == {"name", "description", "tools"}
    assert settings["name"] == name
    assert settings["description"]
    assert {tool.strip() for tool in str(settings["tools"]).split(",")} == tools


@pytest.mark.parametrize("name", ["tester", "code-reviewer"])
def test_wf_001_wf_002_report_ends_with_a_result_line(name: str) -> None:
    _, instructions = _agent(name)
    for line in RESULT_LINES:
        assert f"`{line}`" in instructions


@pytest.mark.parametrize("name", ["tester", "code-reviewer"])
def test_wf_001_wf_002_cover_every_kind_of_work(name: str) -> None:
    _, instructions = _agent(name)
    for kind in ["**Feature:**", "**Bug fix:**", "**Spike:**"]:
        assert kind in instructions


def test_wf_001_tester_writes_only_in_test_folders() -> None:
    _, instructions = _agent("tester")
    assert "Write only in `backend/tests/` and `frontend/tests/`" in instructions
    assert "Never change files through the shell" in instructions
    assert "Never skip, delete or weaken a test" in instructions


@pytest.mark.parametrize(
    "path",
    [
        "docs/architecture/adr/",
        "docs/standards/stack.md",
        "docs/standards/coding-standards.md",
        "docs/standards/database.md",
        "REVIEW.md",
    ],
)
def test_wf_002_code_reviewer_reads_every_rule_source(path: str) -> None:
    _, instructions = _agent("code-reviewer")
    assert f"`{path}`" in instructions
    assert Path(REPO_DIR / path).exists()


def test_wf_005_database_standard_has_every_section() -> None:
    text = DATABASE_STANDARD.read_text(encoding="utf-8")
    headings = [line[3:] for line in text.splitlines() if line.startswith("## ")]
    assert headings == [
        "Tables",
        "Reference data",
        "Relationships",
        "Integrity",
        "Indexes",
        "Views",
        "Functions and triggers",
        "Approval",
    ]


@pytest.mark.parametrize("source", ["CLAUDE.md", "docs/standards/stack.md"])
def test_wf_005_database_standard_is_linked(source: str) -> None:
    text = (REPO_DIR / source).read_text(encoding="utf-8")
    assert "docs/standards/database.md" in text
