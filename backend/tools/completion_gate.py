"""Completion gate: Claude Code hooks for finished work (WF-001, WF-003, WF-004).

Called by the hooks in .claude/settings.json with the event as JSON on standard input:
- stop: a completed task may finish only after the tester and code-reviewer agents
- record: note that one of those agents ran, on which code, and its result
- pre-tool: guard `gh pr create`, and keep the tester's edits in the test folders
Standard library only, so the hooks need no installed environment.
"""

import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
BASE = "origin/main"
# The spec check's CODE_PATHS in ci.yml (PLT-009), plus the agent and CI settings.
CODE_FOLDERS = (
    "backend/",
    "frontend/",
    "sim_external/",
    "synthetic/",
    "config/",
    "prompts/",
    "deploy/",
    "perf/",
    "quality/",
    ".claude/",
    ".github/",
)
TEST_FOLDERS = ("backend/tests/", "frontend/tests/")
NOT_REVIEWED = (":(exclude,glob)**/uv.lock", ":(exclude,glob)**/package-lock.json")
CHANGE_RECORD = re.compile(r"docs/changes/CHG-[^/]+\.md")
DONE = re.compile(r"Status:\s*Done\b")
RESULT = re.compile(r"RESULT: (PASS|FINDINGS)")
COMMAND_END = re.compile(r"[;&|(){}<>\n]")
QUOTES = str.maketrans(dict.fromkeys("\"'`", " "))
TESTER, REVIEWER = "tester", "code-reviewer"
# The limits of WF-003.
MAX_ROUNDS = 2
MAX_STOPS = 3

Json = dict[str, Any]


class GateError(Exception):
    """The gate could not check the code."""


@dataclass(frozen=True)
class State:
    """What still stands between the current code and a passed check."""

    fingerprint: str
    rounds: int
    problem: str


def git(root: Path, *args: str, index: Path | None = None) -> str:
    # A hook may inherit git variables that point to another repository.
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    if index is not None:
        env["GIT_INDEX_FILE"] = str(index)
    result = subprocess.run(
        ["git", *args],
        cwd=root,
        env=env,
        capture_output=True,
        encoding="utf-8",
        errors="replace",
    )
    if result.returncode != 0:
        raise GateError(f"git {args[0]} failed: {result.stderr.strip()}")
    return result.stdout


def git_file(root: Path, name: str) -> Path:
    return (root / git(root, "rev-parse", "--git-path", name).strip()).resolve()


def records_file(root: Path) -> Path:
    return git_file(root, "cva-agent-checks.json")


def diff_file(root: Path) -> Path:
    return git_file(root, "cva-agent-review.diff")


def merge_base(root: Path) -> str:
    return git(root, "merge-base", "HEAD", BASE).strip()


def new_files(root: Path) -> list[str]:
    listed = git(root, "ls-files", "--others", "--exclude-standard", "-z")
    return [path for path in listed.split("\0") if path]


def changed_files(root: Path, base: str) -> list[str]:
    """Files that differ from the merge base, committed or not, and new files."""
    listed = git(root, "diff", "--name-only", "--no-renames", "-z", base)
    return sorted({p for p in listed.split("\0") if p} | set(new_files(root)))


def fingerprint(root: Path, changed: Sequence[str]) -> str:
    """One hash over the changed code files, or an empty string without any."""
    code = [path for path in changed if path.startswith(CODE_FOLDERS)]
    if not code:
        return ""
    total = hashlib.sha256()
    for path in code:
        file = root / path
        content = (
            hashlib.sha256(file.read_bytes()).hexdigest()
            if file.is_file()
            else "deleted"
        )
        total.update(f"{path}\0{content}\n".encode())
    return total.hexdigest()


def is_done(text: str) -> bool:
    return DONE.search(text.split("\n", 1)[0]) is not None


def open_records(root: Path, base: str, changed: Sequence[str]) -> list[str]:
    """The branch's change records that were not already Done at the merge base."""
    found = [path for path in changed if CHANGE_RECORD.fullmatch(path)]
    before = set(git(root, "ls-tree", "-r", "--name-only", base).splitlines())
    return [
        path
        for path in found
        if path not in before or not is_done(git(root, "show", f"{base}:{path}"))
    ]


def task_is_complete(root: Path, records: Sequence[str]) -> bool:
    files = [root / path for path in records]
    return any(f.is_file() and is_done(f.read_text(encoding="utf-8")) for f in files)


def load(root: Path) -> Json:
    path = records_file(root)
    if not path.is_file():
        return {"runs": []}
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("runs"), list):
        raise GateError(f"{path} is damaged: delete it and run the agents again")
    return data


def save(root: Path, data: Json) -> None:
    path = records_file(root)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(data, indent=1), encoding="utf-8")
    temporary.replace(path)


def task_name(root: Path, records: Sequence[str]) -> str:
    return " ".join([git(root, "rev-parse", "--abbrev-ref", "HEAD").strip(), *records])


def last_result(runs: Sequence[Json], agent: str, code: str) -> str | None:
    for run in reversed(runs):
        if run["agent"] == agent and run["code"] == code:
            return str(run["result"])
    return None


def problem_with(runs: Sequence[Json], code: str) -> str:
    """Why the code does not pass yet, or an empty string."""
    results = {agent: last_result(runs, agent, code) for agent in (TESTER, REVIEWER)}
    if not code or set(results.values()) == {"PASS"}:
        return ""
    if None not in results.values():
        return "The agents reported findings on the current code."
    return "The current code has not been checked by both agents."


def check(root: Path, base: str, changed: Sequence[str], data: Json) -> State:
    code = fingerprint(root, changed)
    task = task_name(root, open_records(root, base, changed))
    rounds = sum(r["agent"] == REVIEWER and r["task"] == task for r in data["runs"])
    return State(code, rounds, problem_with(data["runs"], code))


def next_steps(root: Path, state: State) -> str:
    return (
        f"{state.problem} Fix any Important findings and failing tests first. Then run "
        f"the {TESTER} agent, wait for it, and run the {REVIEWER} agent with the diff "
        f"file {diff_file(root)}. This hook writes that file when the {TESTER} "
        "finishes: do not create it yourself. Tell both the kind of work (feature, "
        "bug fix or spike). Any later code change makes both checks out of date "
        "(WF-003)."
    )


def stop(root: Path, event: Mapping[str, Any]) -> Json:
    if event.get("background_tasks"):
        return {}
    base = merge_base(root)
    changed = changed_files(root, base)
    if not task_is_complete(root, open_records(root, base, changed)):
        return {}
    data = load(root)
    state = check(root, base, changed, data)
    if not state.problem:
        return {}
    return hold(root, state, data)


def hold(root: Path, state: State, data: Json) -> Json:
    """Stop Claude from finishing, but never without end."""
    now = f"{state.fingerprint} {len(data['runs'])}"
    count = data.get("stops", 0) + 1 if data.get("stopped_at") == now else 1
    data.update(stopped_at=now, stops=count)
    save(root, data)
    if state.rounds >= MAX_ROUNDS:
        if count > 1:
            return {}
        reason = (
            f"{state.problem} {state.rounds} rounds of checks are done, so you may "
            "finish now. First list for the person every finding still open and any "
            "code changed since the last check."
        )
        return {"decision": "block", "reason": reason}
    if count > MAX_STOPS:
        return {
            "systemMessage": "CVA completion gate: the tester and code-reviewer checks "
            "did not run or did not pass for the current code (WF-003)."
        }
    return {"decision": "block", "reason": next_steps(root, state)}


def write_diff(root: Path, base: str) -> None:
    """Write the whole change for the code reviewer, new files included."""
    with tempfile.TemporaryDirectory() as folder:
        # A copy of the index, so listing new files leaves the real one alone.
        index = Path(folder) / "index"
        shutil.copyfile(git_file(root, "index"), index)
        untracked = new_files(root)
        if untracked:
            # From a file: many new files would not fit on a Windows command line.
            paths = Path(folder) / "paths"
            paths.write_bytes("\0".join(untracked).encode())
            source = [f"--pathspec-from-file={paths}", "--pathspec-file-nul"]
            add = ["--literal-pathspecs", "add", "--intent-to-add", *source]
            git(root, *add, index=index)
        diff = git(root, "diff", base, "--", ".", *NOT_REVIEWED, index=index)
    diff_file(root).write_text(diff, encoding="utf-8")


def record(root: Path, event: Mapping[str, Any]) -> Json:
    agent = event.get("agent_type")
    lines = str(event.get("last_assistant_message") or "").strip().splitlines()
    result = RESULT.fullmatch(lines[-1].strip()) if lines else None
    if agent not in (TESTER, REVIEWER) or result is None:
        return {}
    base = merge_base(root)
    changed = changed_files(root, base)
    data = load(root)
    code = fingerprint(root, changed)
    if agent == REVIEWER and last_result(data["runs"], TESTER, code) is None:
        return {}
    task = task_name(root, open_records(root, base, changed))
    run = {"agent": agent, "task": task, "code": code, "result": result[1]}
    data["runs"].append(run)
    if agent == TESTER:
        # First the diff: a run must not count while an older diff is in place.
        write_diff(root, base)
    save(root, data)
    return {}


def permission(decision: str, reason: str) -> Json:
    return {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": decision,
            "permissionDecisionReason": reason,
        }
    }


def opens_pull_request(command: str) -> bool:
    """Whether any part of a shell command runs `gh pr create` or `gh pr new`.

    It also says yes to text that only mentions the command, because a refusal is
    safer than a missed pull request (WF-004).
    """
    joined = command.replace("\\\n", " ").replace("`\n", " ").lower()
    for part in COMMAND_END.split(joined.translate(QUOTES)):
        words = part.split()
        names = [re.split(r"[/\\!:=]", word)[-1] for word in words]
        starts = [i for i, name in enumerate(names) if name in ("gh", "gh.exe")]
        if starts and _creates(words[starts[0] + 1 :]):
            return True
    return False


def _creates(words: Sequence[str]) -> bool:
    if "pr" not in words:
        return False
    after = words[words.index("pr") + 1 :]
    # Flags may stand between `pr` and its command: `gh pr --repo o/r create`.
    choices = after if after and after[0].startswith("-") else after[:1]
    return "create" in choices or "new" in choices


def guard_pull_request(root: Path) -> Json:
    try:
        base = merge_base(root)
        state = check(root, base, changed_files(root, base), load(root))
        if not state.problem:
            return {}
        if state.rounds >= MAX_ROUNDS:
            reason = f"{state.problem} {state.rounds} rounds are done: open it anyway?"
            return permission("ask", reason)
        return permission("deny", next_steps(root, state))
    except Exception as error:  # Any failure must refuse: WF-004.
        return permission("deny", f"The completion gate failed: {error}")


def guard_tester(root: Path, event: Mapping[str, Any], path: str) -> Json:
    target = Path(os.path.abspath(Path(str(event.get("cwd") or root)) / path)).resolve()
    allowed = [(root / folder).resolve() for folder in TEST_FOLDERS]
    if path and any(folder in target.parents for folder in allowed):
        return {}
    folders = " and ".join(TEST_FOLDERS)
    return permission("deny", f"The tester writes only in {folders} (WF-001).")


def pre_tool(root: Path, event: Mapping[str, Any]) -> Json:
    tool, values = event.get("tool_name"), event.get("tool_input") or {}
    if tool in ("Bash", "PowerShell"):
        opens = opens_pull_request(str(values.get("command") or ""))
        return guard_pull_request(root) if opens else {}
    if tool in ("Edit", "Write") and event.get("agent_type") == TESTER:
        return guard_tester(root, event, str(values.get("file_path") or ""))
    return {}


MODES = {"stop": stop, "record": record, "pre-tool": pre_tool}


def main(argv: Sequence[str], root: Path = ROOT) -> int:
    try:
        output = MODES[argv[0]](root, json.load(sys.stdin))
    except Exception as error:  # Shown to the person; a guarded tool is refused.
        message = f"CVA completion gate failed: {error}"
        refuse = argv[:1] == ["pre-tool"]
        output = permission("deny", message) if refuse else {"systemMessage": message}
    if output:
        print(json.dumps(output))
    return 0


if __name__ == "__main__":
    # Claude Code sends UTF-8; Windows would read it in another encoding.
    sys.stdin = io.TextIOWrapper(sys.stdin.buffer, encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
