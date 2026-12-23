# Workflow: development agents, completion checks and database standard
Source: CVA-SPEC.md §9, §18.1, §19, ENG-12, ENG-14, TST-1, SEC-20, SEC-82; WF-001 to WF-005
Related ADRs: ADR-0001 (architecture style), ADR-0003 (database), ADR-0014 (audit chain and anchoring), ADR-0017 (test and security tooling)

These are development tools, not part of the CVA product. They add to CI, the existing `reviewer` agent, human review (ENG-12) and the independent review in a fresh session (TST-21), and replace none of them.

## WF-001 Tester agent
The `tester` agent (`.claude/agents/tester.md`) SHALL test finished code against its approved spec, add missing tests and report real results.
- **Input:** the change record or the reason for the change, the kind of work (feature, bug fix, spike) and the changed files.
- **It checks** that every spec scenario has a test named with its requirement ID, that error and edge cases are covered, and that each test would fail if the behaviour broke. It uses the ADR-0017 tool for the kind of test.
- **By kind of work:** a feature gets the full check; a bug fix needs a test that fails without the fix; a spike only gets a check that it answers its question.
- **It writes only** in `backend/tests/` and `frontend/tests/`. A hook refuses its Edit and Write calls anywhere else. It has a shell to run tests, which the hook cannot limit, so its instructions forbid changing files through the shell and the code reviewer checks the diff.
- **It never** changes application code, answer keys, thresholds or gate settings, and never skips, deletes or weakens a test. A bug it finds is reported, not fixed.
- **Report:** the commands run and their output, tests added, requirements without a test, and bugs found. The last line is exactly `RESULT: PASS` or `RESULT: FINDINGS`.
- CLAUDE.md's "failing test first" stays: Claude writes those tests before the code. The tester comes after the code.
### Scenario: missing edge case
- GIVEN finished code whose spec has an error scenario with no test
- WHEN the tester runs
- THEN it adds a test named with the requirement ID, runs it and reports the result
### Scenario: write outside the test folders
- WHEN the tester edits or writes a file outside the test folders, including through `..`
- THEN the hook refuses the call and names the allowed folders

## WF-002 Code reviewer agent
The `code-reviewer` agent (`.claude/agents/code-reviewer.md`) SHALL review the engineering quality of finished code, and SHALL be unable to change files or run commands (tools: Read, Grep, Glob).
- **Input:** the diff from the branch's merge base with `origin/main`, including uncommitted and new files and leaving out lock files, which the completion gate writes to a file when the tester finishes (WF-003).
- **It checks** the diff against the accepted ADRs, `stack.md`, `coding-standards.md`, `docs/standards/database.md` (WF-005) and `REVIEW.md`, then good practice for the stack (FastAPI, Pydantic, SQLAlchemy, Celery, Next.js, TypeScript) and in general: OWASP security, error handling, readability, duplication, performance and needless complexity. Project rules win over general advice.
- **It leaves out** what CI tools already check, and the spec comparison, which stays with the existing `reviewer` agent (unchanged).
- **By kind of work:** a feature gets the full review; for a bug fix it also checks that the root cause is fixed and nothing unrelated changed; a spike is reviewed for security and secrets only.
- **Report:** each finding is Important or Nit (`REVIEW.md`), with file and line, the rule or practice broken and a suggested fix. The last line is exactly `RESULT: PASS` (no Important finding) or `RESULT: FINDINGS`.
### Scenario: rule broken
- GIVEN a diff that stores money as a floating-point number
- WHEN the code reviewer runs
- THEN it reports an Important finding with file, line and the `stack.md` rule, and ends with `RESULT: FINDINGS`

## WF-003 Completion gate
Claude Code SHALL not finish a completed task whose current code has not been checked by the tester and then the code reviewer.
- **Script:** `backend/tools/completion_gate.py`, Python standard library only, called by hooks in the shared `.claude/settings.json` through `uv`, so it runs the same on Windows and Linux. The existing permissions in that file stay.
- **Code** means files changed since the merge base with `origin/main`, committed or not, under the CI spec check's `CODE_PATHS` (PLT-009), `.claude/` or `.github/`. With no such change, the gate does nothing.
- **Task complete** means a change record on this branch is `Status: Done` and was not Done at the merge base. Work without a change record is covered by WF-004.
- **SubagentStop hook** (`tester`, `code-reviewer`): after a tester run it also writes the diff for the code reviewer. It records the agent, its result line and a SHA-256 fingerprint of the code. A run without a valid result line is not recorded. The code reviewer's run counts only if the tester's run is recorded for the same fingerprint. Any later code change makes both runs out of date.
- **Stop hook:** when the task is complete and a check is missing, out of date or ended in `RESULT: FINDINGS`, it stops Claude from finishing and says what to do next. While background tasks are running, it lets Claude wait.
- **Two rounds:** a round is one recorded code reviewer run for the branch's change record. After two rounds with something still open, it tells Claude once to list what is open and then lets it finish. Running the agents again is always possible.
- **No endless loop:** if it has stopped Claude three times for the same code with nothing new recorded (for example because the agents cannot start), it lets Claude finish and shows the person that the checks did not run.
- **Records** and the diff are kept inside the local `.git` folder and are never committed. The records hold no code or report text.
- **If the script fails,** the Stop hook shows the error and lets Claude finish; WF-004 still blocks the pull request.
### Scenario: completed task not checked
- GIVEN code changes and a change record newly set to Done
- WHEN Claude is about to finish
- THEN it is told to run the tester and then the code reviewer
### Scenario: code changed after the checks
- GIVEN both checks passed
- WHEN a code file changes
- THEN both checks are needed again
### Scenario: work in progress, or documents only
- GIVEN no change record is newly Done, or no code changed
- WHEN Claude is about to finish
- THEN the gate does nothing
### Scenario: findings left after two rounds
- GIVEN two rounds of both agents and findings still open
- WHEN Claude is about to finish
- THEN it may finish, and is told to list the open findings

## WF-004 Pull request guard
Claude Code SHALL not open a pull request with `gh pr create` while its code is unchecked, whether or not there is a change record.
- A PreToolUse hook on the Bash and PowerShell tools calls the completion gate.
- Both checks passed for the current code, or no code changed: allowed. A check missing, out of date or with findings: refused, with the reason. After two rounds: the person is asked to decide.
- It recognises `gh pr create` and `gh pr new` anywhere in a command, in any case and with any path to `gh`. Text that only mentions the command is refused too while the code is unchecked: a needless refusal is safer than a missed pull request.
- If the script fails or cannot read its input, the pull request is refused with the error.
- **Limits:** hooks run only inside Claude Code, in a session opened in the repository folder. Not guarded: a pull request opened on the GitHub website, in another terminal, through the GitHub API (`gh api`) or by a command written to hide what it runs; and any command when the hook itself cannot start (for example without `uv`) or runs out of time. CI and human review still apply.
### Scenario: small bug fix without a change record
- GIVEN a code change with no change record and no recorded checks
- WHEN Claude runs `gh pr create`
- THEN the command is refused and Claude is told to run both agents

## WF-005 Database standard
`docs/standards/database.md` SHALL hold the rules for simple, sound tables. Claude follows them when designing and the code reviewer checks them. CVA-SPEC.md §9 and the ADRs win over this standard.
- **Tables:** only those in §9 or an accepted ADR (for example `audit_chain_head`, ADR-0014). Any other table needs a spec change first.
- **Reference data:** each kind has one home, for example one `district` table that every other table links to. No shared lookup table for unrelated kinds. Short fixed lists in the spec (for example `valuation.status`) are text columns with a check constraint, not tables.
- **Relationships:** real foreign keys with a chosen delete rule; no circular links; no links or columns "just in case". Many-to-many only when the spec needs it.
- **Integrity:** the §9 conventions and `stack.md` money and area types; `NOT NULL` unless the spec allows a missing value; unique and check constraints for rules the database can hold; JSONB only for fields §9 calls structured. A fact is stored once, unless §9 says otherwise.
- **Indexes:** on foreign keys, and for queries that exist.
- **Views:** only for a read used in more than one place; read-only, with no valuation arithmetic.
- **Functions and triggers:** only to protect data, such as the append-only audit triggers (ADR-0014). Business rules and calculations stay in `domain/`.
- **Approval:** a change to tables, views or functions starts with a small table diagram in the change record, approved together with the spec, before any migration is written.
### Scenario: table not in the spec
- GIVEN a migration that creates a table found neither in §9 nor in an accepted ADR
- WHEN the code reviewer runs
- THEN it reports an Important finding

## Change log
- CHG-US-001 2026-12-22: created; WF-001 tester, WF-002 code reviewer, WF-003 completion gate, WF-004 pull request guard, WF-005 database standard
