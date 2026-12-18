## Change
CHG: CHG-<initials>-<NNN>
Estimate: F-<initials>-<NNN>
Requirement IDs: <FR-x-y, AC-x-y, ...>
ADR (if any): ADR-<NNNN>

## What changed
<one or two lines>

## Checklist
- [ ] Estimate recorded with /estimate before work started
- [ ] Spec updated and approved before the code
- [ ] Every new requirement ID has a passing test with that ID in its name
- [ ] CI is green
- [ ] Every /code-review and /security-review finding fixed or answered
- [ ] Human review recorded in the change record (if required by /explain-diff)
- [ ] Behaviour checked in the running app
- [ ] If no spec change: label added `no-spec-change` and reason given below

## Reason for no spec change (only if labelled)
<typo / refactor / bug where spec was already right>