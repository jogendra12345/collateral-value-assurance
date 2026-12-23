## Change
CHG: CHG-<initials>-<NNN>
Estimate: F-<initials>-<NNN>, or `paused (F1)` while estimates are paused (see docs/plan/build-order.md)
Requirement IDs: <PLT-nnn, FR-x-y, AC-x-y, ...>
ADR (if any): ADR-<NNNN>

## What changed
<one or two lines>

## Checklist
- [ ] Estimate recorded with /estimate before work started, or `paused (F1)`
- [ ] Spec updated and approved before the code
- [ ] Every new requirement ID has a passing test with that ID in its name
- [ ] Local hooks installed (`uv run --directory backend pre-commit install`, after `npm ci --prefix frontend`) and passing
- [ ] All required checks pass
- [ ] `tester` and `code-reviewer` agents run on the final code; open findings listed below
- [ ] Every /code-review and /security-review finding fixed or answered
- [ ] Human review done, and recorded in the change record (if required by /explain-diff) (ENG-12)
- [ ] Independent review in a fresh Claude Code session against REVIEW.md, no open Important findings (REVIEW.md's "Important" is TST-21's "high")
- [ ] Behaviour checked in the running app (once there is one)
- [ ] If no spec change: label added `no-spec-change` and reason given below

## Reason for no spec change (only if labelled)
<typo / refactor / bug where spec was already right / dependency update>
