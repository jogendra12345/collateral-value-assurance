# CHG-US-001: Tester and code reviewer agents, completion gate and database standard          Status: Approved
## Request        what was asked
/change Add code-reviewer and tester agents, completion hooks and database standard. Decided with Developer 2 on 22 Dec 2026: two new agents, the existing `reviewer` unchanged; they run when a task is complete, not after every edit; the hooks apply to both developers; each kind of reference data has one home instead of one shared lookup table. Estimate: paused (F1).
## Spec changes   IDs added / changed / removed
- Added: new module spec `specs/workflow/spec.md`, WF-001 to WF-005 (its own IDs, because pull request #26 uses PLT-016 to PLT-020).
- Changed in `specs/platform/spec.md`: PLT-006 and PLT-011 add the `completion_gate` tool module to strict typing and coverage.
- CVA-SPEC.md: no change. ADR: none needed; the tools are easy to remove and choose no new technology.
- Dependencies: none.
## Tasks          checklist, each ends with a passing test
- [ ] Developer 1 told about the shared hooks
- [x] #26 merged and this branch updated
- [ ] PLT-006 and PLT-011 diff in the platform spec looked at by Developer 2 (made together with the hooks)
- [x] `docs/standards/database.md`, linked from CLAUDE.md and `stack.md` (WF-005)
- [x] Failing tests, then `backend/tools/completion_gate.py` (WF-001, WF-003, WF-004)
- [x] `tester` and `code-reviewer` agents, with tests of their settings (WF-001, WF-002)
- [x] Hooks in `.claude/settings.json`, with a test that the existing permissions are kept (WF-003, WF-004)
- [x] Agents tried on code with planted mistakes
- [x] One real run of each hook in Claude Code on Windows
- [x] `/change` skill, pull request template, CLAUDE.md, README and CHANGELOG updated
- [ ] Tests that need a running Docker engine (after a restart of the laptop)
## Proof          tests run, pull request link
- Estimate: paused (F1)
- Workflow tests (`test_workflow_gate.py`, `test_workflow_agents.py`): 106 passed. `ruff check`, `ruff format --check`, `mypy`, `lint-imports`, Bandit and Semgrep gates: no blocking finding.
- Backend before the hooks were added, without a Docker engine: 584 passed. Afterwards the files the new module affects were run again (types, coverage, lint, security gate, project): 270 passed.
- Frontend: 37 passed; two FE-005 lint tests exceed their 5-second limit on this laptop and pass with a longer one. The limit was not changed.
- Planted mistakes, in a throwaway copy: the code reviewer reported each one (SQL injection, float money, hidden errors, borrower reference in logs, shared lookup table, calculation in a database function, missing foreign key); the tester's new tests failed on each wrong behaviour. The first three runs used general agents with the same instructions, later runs the real agents.
- Real hooks, in a throwaway copy, with a prompt that did not mention the agents: `gh pr create` refused; finishing stopped once the record was Done; tester, fix, tester, code reviewer; then allowed to finish.
- The agents on this change, round 1: the pull request guard could be bypassed (path to `gh`, quotes, upper case) and the reviewer could be given an old diff; both fixed with tests. Semgrep's `regex_dos` finding fixed by replacing the pattern, without an exception.
- The agents on this change, round 2: tester FINDINGS, code reviewer PASS. Two more ways past the pull request guard, refusal on unreadable input, and a diff with very many new files fixed with tests. These last fixes were made after round 2 and have not been checked by the agents.
- Follow-up: Hypothesis is not in the backend development dependencies, although ADR-0017 requires it for maths. Needed before the first Feature B calculation.
## Review         (added by /explain-diff when a human review is done)
