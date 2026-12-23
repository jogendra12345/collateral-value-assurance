"""Tests for specs/workflow/spec.md: WF-001 write limit, WF-003 gate, WF-004 guard."""

import io
import json
import re
import subprocess
import time
from pathlib import Path

import completion_gate as gate
import pytest
from hooked_repo import REPO_DIR, clean_env

RECORD = "docs/changes/CHG-XX-001-example.md"
CODE = "backend/src/cva/domain/example.py"
PASS = "Report.\n\nRESULT: PASS\n"
FINDINGS = "Report.\n\nRESULT: FINDINGS"


def git(root: Path, *args: str) -> str:
    return subprocess.run(
        ["git", *args],
        cwd=root,
        check=True,
        capture_output=True,
        text=True,
        env=clean_env(),
    ).stdout


def write(root: Path, path: str, text: str) -> None:
    (root / path).parent.mkdir(parents=True, exist_ok=True)
    (root / path).write_text(text, encoding="utf-8", newline="\n")


@pytest.fixture
def root(tmp_path: Path) -> Path:
    """A repository on a feature branch, one commit after origin/main."""
    git(tmp_path, "init", "-q", "-b", "main")
    git(tmp_path, "config", "user.name", "Test")
    git(tmp_path, "config", "user.email", "test@example.invalid")
    git(tmp_path, "config", "commit.gpgsign", "false")
    git(tmp_path, "config", "core.autocrlf", "false")
    write(tmp_path, "backend/old.py", "x = 1\n")
    write(tmp_path, "docs/changes/CHG-XX-000-old.md", "# Old   Status: Done\n")
    git(tmp_path, "add", "-A")
    git(tmp_path, "commit", "-qm", "base")
    git(tmp_path, "update-ref", "refs/remotes/origin/main", "HEAD")
    git(tmp_path, "switch", "-qc", "feature")
    return tmp_path


@pytest.fixture
def done(root: Path) -> Path:
    """The same repository with changed code and a change record set to Done."""
    write(root, CODE, "VALUE = 1\n")
    write(root, RECORD, "# CHG-XX-001: example          Status: Done\n")
    return root


def call(
    root: Path,
    mode: str,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    **data: object,
) -> dict[str, object]:
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(data)))
    assert gate.main([mode], root) == 0
    output = capsys.readouterr().out
    return json.loads(output) if output else {}


class Hooks:
    """Calls the gate the way Claude Code does, with JSON on standard input."""

    def __init__(
        self, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
    ) -> None:
        self.capsys, self.monkeypatch = capsys, monkeypatch

    def stop(self, root: Path, **data: object) -> dict[str, object]:
        return call(root, "stop", self.capsys, self.monkeypatch, **data)

    def agent(self, root: Path, name: str, message: str = PASS) -> dict[str, object]:
        data = {"agent_type": name, "last_assistant_message": message}
        return call(root, "record", self.capsys, self.monkeypatch, **data)

    def both(self, root: Path, message: str = PASS) -> None:
        self.agent(root, "tester")
        self.agent(root, "code-reviewer", message)

    def shell(self, root: Path, command: str, tool: str = "Bash") -> dict[str, object]:
        data = {"tool_name": tool, "tool_input": {"command": command}}
        return call(root, "pre-tool", self.capsys, self.monkeypatch, **data)

    def write(self, root: Path, path: str, agent: str = "tester") -> dict[str, object]:
        data = {
            "tool_name": "Write",
            "tool_input": {"file_path": path},
            "agent_type": agent,
            "cwd": str(root),
        }
        return call(root, "pre-tool", self.capsys, self.monkeypatch, **data)


@pytest.fixture
def hooks(capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch) -> Hooks:
    return Hooks(capsys, monkeypatch)


def decision(output: dict[str, object]) -> object:
    specific = output.get("hookSpecificOutput", {})
    assert isinstance(specific, dict)
    return specific.get("permissionDecision")


# WF-003: the Stop hook


def test_wf_003_completed_task_not_checked_is_stopped(done: Path, hooks: Hooks) -> None:
    output = hooks.stop(done)
    assert output["decision"] == "block"
    reason = str(output["reason"])
    assert reason.index("tester") < reason.index("code-reviewer")


def test_wf_003_both_checks_passed_lets_claude_finish(done: Path, hooks: Hooks) -> None:
    hooks.both(done)
    assert hooks.stop(done) == {}


def test_wf_003_committed_code_is_checked_too(done: Path, hooks: Hooks) -> None:
    hooks.both(done)
    git(done, "add", "-A")
    git(done, "commit", "-qm", "work")
    assert hooks.stop(done) == {}
    write(done, CODE, "VALUE = 2\n")
    git(done, "commit", "-qam", "more")
    assert hooks.stop(done)["decision"] == "block"


@pytest.mark.parametrize("change", ["edit", "new-file", "delete"])
def test_wf_003_code_changed_after_the_checks(
    done: Path, hooks: Hooks, change: str
) -> None:
    hooks.both(done)
    if change == "edit":
        write(done, CODE, "VALUE = 2\n")
    elif change == "new-file":
        write(done, ".claude/hooks.txt", "new\n")
    else:
        (done / "backend" / "old.py").unlink()
    assert hooks.stop(done)["decision"] == "block"


def test_wf_003_document_changed_after_the_checks(done: Path, hooks: Hooks) -> None:
    hooks.both(done)
    write(done, "docs/notes.md", "note\n")
    assert hooks.stop(done) == {}


@pytest.mark.parametrize("status", ["Proposed", "Approved"])
def test_wf_003_work_in_progress_is_left_alone(
    root: Path, hooks: Hooks, status: str
) -> None:
    write(root, CODE, "VALUE = 1\n")
    write(root, RECORD, f"# CHG-XX-001: example   Status: {status}\n")
    assert hooks.stop(root) == {}


def test_wf_003_record_done_before_the_branch_does_not_count(
    root: Path, hooks: Hooks
) -> None:
    write(root, CODE, "VALUE = 1\n")
    write(root, "docs/changes/CHG-XX-000-old.md", "# Old   Status: Done\nmore\n")
    assert hooks.stop(root) == {}


def test_wf_003_documents_only_is_left_alone(root: Path, hooks: Hooks) -> None:
    write(root, RECORD, "# CHG-XX-001: example   Status: Done\n")
    assert hooks.stop(root) == {}


def test_wf_003_waits_for_background_work(done: Path, hooks: Hooks) -> None:
    assert hooks.stop(done, background_tasks=[{"id": "a"}]) == {}


def test_wf_003_findings_stop_claude(done: Path, hooks: Hooks) -> None:
    hooks.both(done, FINDINGS)
    output = hooks.stop(done)
    assert output["decision"] == "block"
    assert "findings" in str(output["reason"])


def test_wf_003_findings_left_after_two_rounds(done: Path, hooks: Hooks) -> None:
    hooks.both(done, FINDINGS)
    write(done, CODE, "VALUE = 2\n")
    hooks.both(done, FINDINGS)
    output = hooks.stop(done)
    assert output["decision"] == "block"
    assert "list" in str(output["reason"])
    assert hooks.stop(done) == {}


def test_wf_003_rounds_count_while_the_record_moves_to_done(
    done: Path, hooks: Hooks
) -> None:
    write(done, RECORD, "# CHG-XX-001: example   Status: Approved\n")
    hooks.both(done, FINDINGS)
    hooks.both(done, FINDINGS)
    write(done, RECORD, "# CHG-XX-001: example   Status: Done\n")
    assert "list" in str(hooks.stop(done)["reason"])


def test_wf_003_no_endless_loop_when_the_agents_cannot_start(
    done: Path, hooks: Hooks
) -> None:
    for _ in range(3):
        assert hooks.stop(done)["decision"] == "block"
    output = hooks.stop(done)
    assert "decision" not in output
    assert "did not run" in str(output["systemMessage"])


@pytest.mark.parametrize(
    "message",
    ["", "No result.", "RESULT: PASS\nand more", "RESULT: MAYBE", "x RESULT: PASS"],
)
def test_wf_003_run_without_a_result_line_does_not_count(
    done: Path, hooks: Hooks, message: str
) -> None:
    hooks.agent(done, "tester", message)
    hooks.agent(done, "code-reviewer")
    assert hooks.stop(done)["decision"] == "block"


def test_wf_003_reviewer_counts_only_after_the_tester(done: Path, hooks: Hooks) -> None:
    hooks.agent(done, "code-reviewer")
    hooks.agent(done, "tester")
    assert hooks.stop(done)["decision"] == "block"


def test_wf_003_other_agents_are_not_recorded(done: Path, hooks: Hooks) -> None:
    hooks.agent(done, "tester")
    hooks.agent(done, "reviewer")
    assert hooks.stop(done)["decision"] == "block"


def test_wf_003_reviewer_gets_the_whole_diff(done: Path, hooks: Hooks) -> None:
    write(done, "backend/old.py", "x = 2\n")
    write(done, "backend/uv.lock", "locked-content\n")
    git(done, "add", "backend/old.py")
    before = git(done, "status", "--porcelain")
    hooks.agent(done, "tester")
    diff = gate.diff_file(done).read_text(encoding="utf-8")
    assert "+x = 2" in diff
    assert "+VALUE = 1" in diff
    assert RECORD in diff
    assert "locked-content" not in diff
    assert git(done, "status", "--porcelain") == before
    assert str(gate.diff_file(done)) in str(hooks.stop(done)["reason"])


def test_wf_003_records_stay_in_the_git_folder_without_report_text(
    done: Path, hooks: Hooks
) -> None:
    hooks.agent(done, "tester", "secret-report-text\nRESULT: PASS")
    records = gate.records_file(done)
    assert (done / ".git") in records.parents
    assert "secret-report-text" not in records.read_text(encoding="utf-8")
    assert "cva-agent" not in git(done, "status", "--porcelain")


def test_wf_003_script_failure_lets_claude_finish_and_shows_the_error(
    done: Path, hooks: Hooks
) -> None:
    git(done, "update-ref", "-d", "refs/remotes/origin/main")
    output = hooks.stop(done)
    assert "decision" not in output
    assert "origin/main" in str(output["systemMessage"])


def test_wf_003_code_folders_match_the_ci_spec_check() -> None:
    ci = (REPO_DIR / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    found = re.search(r"CODE_PATHS: '\^\((.+)\)'", ci)
    assert found is not None
    assert set(gate.CODE_FOLDERS) == {*found[1].split("|"), ".claude/", ".github/"}


# WF-004: the pull request guard

PR = "gh pr create --fill"


def test_wf_004_unchecked_code_without_a_change_record(
    root: Path, hooks: Hooks
) -> None:
    write(root, CODE, "VALUE = 1\n")
    output = hooks.shell(root, PR)
    assert decision(output) == "deny"
    assert "tester" in json.dumps(output)


def test_wf_004_checked_or_no_code_is_allowed(root: Path, hooks: Hooks) -> None:
    assert hooks.shell(root, PR) == {}
    write(root, CODE, "VALUE = 1\n")
    hooks.both(root)
    assert hooks.shell(root, PR) == {}


def test_wf_004_findings_are_refused_then_the_person_decides(
    root: Path, hooks: Hooks
) -> None:
    write(root, CODE, "VALUE = 1\n")
    hooks.both(root, FINDINGS)
    assert decision(hooks.shell(root, PR)) == "deny"
    hooks.both(root, FINDINGS)
    assert decision(hooks.shell(root, PR)) == "ask"


@pytest.mark.parametrize("tool", ["Bash", "PowerShell"])
@pytest.mark.parametrize(
    "command",
    [
        "gh pr create",
        "cd x && gh pr create --fill",
        "git push; gh.exe pr create",
        "gh -R owner/repo pr create",
        "gh pr new",
        "GH_TOKEN=x gh pr create",
        "gh  pr\tcreate",
        "& gh pr create",
    ],
)
def test_wf_004_ways_to_open_a_pull_request(
    done: Path, hooks: Hooks, tool: str, command: str
) -> None:
    assert decision(hooks.shell(done, command, tool)) == "deny"


@pytest.mark.parametrize(
    "command", ["gh pr view 1", "gh pr list", "git status", "gh issue create", ""]
)
def test_wf_004_other_commands_are_left_alone(
    done: Path, hooks: Hooks, command: str
) -> None:
    assert hooks.shell(done, command) == {}


def test_wf_004_script_failure_refuses_the_pull_request(
    done: Path, hooks: Hooks
) -> None:
    git(done, "update-ref", "-d", "refs/remotes/origin/main")
    output = hooks.shell(done, PR)
    assert decision(output) == "deny"
    assert "origin/main" in json.dumps(output)
    assert hooks.shell(done, "git status") == {}


# WF-001: where the tester may write


@pytest.mark.parametrize(
    "path", ["backend/tests/test_new.py", "frontend/tests/deep/new.test.ts"]
)
def test_wf_001_tester_may_write_tests(root: Path, hooks: Hooks, path: str) -> None:
    assert hooks.write(root, str(root / path)) == {}
    assert hooks.write(root, path) == {}


@pytest.mark.parametrize(
    "path",
    [
        CODE,
        "backend/tests/../src/cva/domain/example.py",
        "backend/tests_other/test_new.py",
        "synthetic/answer_keys/r1.yaml",
        "../outside.py",
        "",
    ],
)
def test_wf_001_tester_write_outside_the_test_folders(
    root: Path, hooks: Hooks, path: str
) -> None:
    output = hooks.write(root, path)
    assert decision(output) == "deny"
    assert "backend/tests/" in json.dumps(output)


def test_wf_001_write_limit_is_only_for_the_tester(root: Path, hooks: Hooks) -> None:
    assert hooks.write(root, CODE, agent="") == {}


# Edge cases added by the tester (CHG-US-001)


def test_wf_003_tester_findings_stop_claude(done: Path, hooks: Hooks) -> None:
    hooks.agent(done, "tester", FINDINGS)
    hooks.agent(done, "code-reviewer")
    output = hooks.stop(done)
    assert output["decision"] == "block"
    assert "findings" in str(output["reason"])


@pytest.mark.parametrize("new", ["recorded-run", "code-change"])
def test_wf_003_stop_count_starts_again_after_something_new(
    done: Path, hooks: Hooks, new: str
) -> None:
    for _ in range(3):
        assert hooks.stop(done)["decision"] == "block"
    if new == "recorded-run":
        hooks.agent(done, "tester", FINDINGS)
    else:
        write(done, CODE, "VALUE = 2\n")
    assert hooks.stop(done)["decision"] == "block"


@pytest.mark.parametrize("damage", ["not json", "[]", '{"runs": 1}'])
def test_wf_003_wf_004_damaged_records_are_a_script_failure(
    done: Path, hooks: Hooks, damage: str
) -> None:
    gate.records_file(done).write_text(damage, encoding="utf-8")
    output = hooks.stop(done)
    assert "decision" not in output
    assert "CVA completion gate failed" in str(output["systemMessage"])
    assert decision(hooks.shell(done, PR)) == "deny"


def test_wf_004_code_changed_after_the_checks_is_refused(
    root: Path, hooks: Hooks
) -> None:
    write(root, CODE, "VALUE = 1\n")
    hooks.both(root)
    assert hooks.shell(root, PR) == {}
    write(root, CODE, "VALUE = 2\n")
    output = hooks.shell(root, PR)
    assert decision(output) == "deny"
    assert "tester" in json.dumps(output)


@pytest.mark.parametrize(
    ("tool", "command"),
    [
        ("PowerShell", '& "gh" pr create --fill'),
        ("PowerShell", '& "C:\\Program Files\\GitHub CLI\\gh.exe" pr create --fill'),
        ("Bash", "/usr/bin/gh pr create --fill"),
    ],
)
def test_wf_004_more_ways_to_open_a_pull_request(
    done: Path, hooks: Hooks, tool: str, command: str
) -> None:
    assert decision(hooks.shell(done, command, tool)) == "deny"


@pytest.mark.parametrize(
    "lock", ["frontend/package-lock.json", "backend/uv.lock", "package-lock.json"]
)
def test_wf_002_wf_003_diff_leaves_out_every_lock_file(
    done: Path, hooks: Hooks, lock: str
) -> None:
    write(done, lock, "locked-content\n")
    hooks.agent(done, "tester")
    diff = gate.diff_file(done).read_text(encoding="utf-8")
    assert "+VALUE = 1" in diff
    assert "locked-content" not in diff


def test_wf_002_wf_003_diff_holds_committed_changes(done: Path, hooks: Hooks) -> None:
    git(done, "add", "-A")
    git(done, "commit", "-qm", "work")
    hooks.agent(done, "tester")
    diff = gate.diff_file(done).read_text(encoding="utf-8")
    assert "+VALUE = 1" in diff
    assert RECORD in diff


@pytest.mark.parametrize(
    ("path", "allowed"), [("backend/tests/test_new.py", True), (CODE, False)]
)
def test_wf_001_tester_edit_follows_the_write_limit(
    root: Path, hooks: Hooks, path: str, allowed: bool
) -> None:
    data = {
        "tool_name": "Edit",
        "tool_input": {"file_path": path},
        "agent_type": "tester",
        "cwd": str(root),
    }
    output = call(root, "pre-tool", hooks.capsys, hooks.monkeypatch, **data)
    assert (output == {}) is allowed
    if not allowed:
        assert decision(output) == "deny"


# The shared settings


def test_wf_003_wf_004_settings_match_the_spec() -> None:
    path = REPO_DIR / ".claude" / "settings.json"
    settings = json.loads(path.read_text(encoding="utf-8"))
    script = "${CLAUDE_PROJECT_DIR}/backend/tools/completion_gate.py"

    def hook(mode: str) -> list[dict[str, object]]:
        args = ["run", "--no-project", "--python", "3.12", "python", script, mode]
        return [{"type": "command", "command": "uv", "args": args, "timeout": 60}]

    assert settings == {
        "permissions": {
            "deny": ["Read(./.env)", "Read(./.env.*)"],
            "ask": ["Bash(git push)", "Bash(git push *)", "Bash(gh pr merge *)"],
        },
        "hooks": {
            "Stop": [{"hooks": hook("stop")}],
            "SubagentStop": [
                {"matcher": "tester|code-reviewer", "hooks": hook("record")}
            ],
            "PreToolUse": [
                {"matcher": "Bash|PowerShell|Edit|Write", "hooks": hook("pre-tool")}
            ],
        },
    }


# Found by the agents' own review of this change (CHG-US-001)


@pytest.mark.parametrize(
    ("command", "expected"),
    [
        ("env gh pr create", True),
        ("time gh pr create", True),
        ("GH.exe pr create", True),
        ("gh pr --repo o/r create", True),
        ("gh pr \\\n  create", True),
        ('bash -c "gh pr create"', True),
        ('git commit -m "gh pr create guard"', True),
        ("gh pr checkout new", False),
        ("gh pr view 1; echo create", False),
        ("cat high/pr/create", False),
        ("echo pr create", False),
    ],
)
def test_wf_004_recognises_the_pull_request_command(
    command: str, expected: bool
) -> None:
    assert gate.opens_pull_request(command) is expected


def test_wf_004_recognises_the_command_quickly_in_hostile_text() -> None:
    start = time.perf_counter()
    assert gate.opens_pull_request("gh " * 100_000 + "-a " * 100_000) is False
    assert time.perf_counter() - start < 5


def test_wf_003_tester_run_does_not_count_without_its_diff(
    done: Path, hooks: Hooks, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail(root: Path, base: str) -> None:
        raise gate.GateError("no diff")

    monkeypatch.setattr(gate, "write_diff", fail)
    assert "no diff" in str(hooks.agent(done, "tester")["systemMessage"])
    assert not gate.records_file(done).exists()


# Added by the tester, round 2 (CHG-US-001)


def test_wf_003_wf_004_agents_can_run_again_after_two_rounds(
    done: Path, hooks: Hooks
) -> None:
    hooks.both(done, FINDINGS)
    hooks.both(done, FINDINGS)
    hooks.both(done)
    assert hooks.stop(done) == {}
    assert hooks.shell(done, PR) == {}


def test_wf_003_review_diff_stays_in_the_git_folder(done: Path, hooks: Hooks) -> None:
    hooks.agent(done, "tester")
    diff = gate.diff_file(done)
    assert diff.is_file()
    assert (done / ".git") in diff.parents


def test_wf_001_refusal_names_both_test_folders(root: Path, hooks: Hooks) -> None:
    output = json.dumps(hooks.write(root, CODE))
    assert "backend/tests/" in output
    assert "frontend/tests/" in output


@pytest.mark.parametrize(
    "command",
    [
        # WF-004: the command anywhere in a command, and text that only mentions it.
        "git -c alias.pc='!gh pr create' pc",
        'echo "run:gh pr create"',
        "gh pr create>out.txt",
        "x=1 gh pr create 2>&1",
        "gh pr --fill create",
    ],
)
def test_wf_004_recognises_the_command_anywhere_in_a_command(command: str) -> None:
    assert gate.opens_pull_request(command) is True


def test_wf_001_wf_004_unreadable_input_refuses_the_tool(
    done: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("sys.stdin", io.StringIO("not json"))
    assert gate.main(["pre-tool"], done) == 0
    assert decision(json.loads(capsys.readouterr().out)) == "deny"


def test_wf_003_diff_with_more_new_files_than_a_command_line_holds(
    done: Path, hooks: Hooks
) -> None:
    for number in range(400):
        write(done, f"docs/{'long-name-' * 10}{number}.md", "x\n")
    assert hooks.agent(done, "tester") == {}
    assert gate.diff_file(done).read_text(encoding="utf-8").count("+x\n") == 400
