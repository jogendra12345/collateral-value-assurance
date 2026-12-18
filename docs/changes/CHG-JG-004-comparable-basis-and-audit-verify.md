# CHG-JG-004: Comparables on a different area basis (D-18) and audit verify anchor file (D-19)          Status: Approved
## Request        what was asked
Record decisions D-18 and D-19, which answer open questions Q-1 (raised by ADR-0012) and Q-2 (raised by ADR-0014). Product owner asked for exactly six edits:
- move Q-1 and Q-2 from Open to Decided as D-18 and D-19 in docs/spec-questions.md
- add the same rows to CVA-SPEC.md §23.1
- extend FR-4-6, FR-4-7 and SEC-23
- replace the Q-1 and Q-2 bullets in docs/standards/stack.md

ADRs are not changed. Approved 18 Dec 2026.
## Spec changes   IDs added / changed / removed
- Added: D-18. Report comparables on a different area basis from the feed's basis:
  - **BM-02:** verified by `source_reference` only; without one, shown as "Not verifiable — different area basis", with no finding.
  - **BM-03:** such comparables are left out; if no comparables on the feed's basis remain, "Not checked — no comparables on feed basis".
  - **BM-04:** such comparables are included (it uses dates only).
- Added: D-19. `/audit/verify` uses the exported anchor file in object storage (outside the database) in this version. An auditor-supplied file from an independent store is [P], with WORM/SIEM anchoring. No new route.
- Changed: FR-4-6 (D-18 rule for BM-02).
- Changed: FR-4-7 (D-18 rule for BM-03).
- Changed: SEC-23 (D-19: the anchor file source in this version).
- Unchanged: FR-4-8. BM-04 already uses only dates; D-18 records that comparables on any basis are included.
- Removed: open questions Q-1 and Q-2 (decided).
- Files: CVA-SPEC.md (§12 M4 FR-4-6, FR-4-7; §17.5 SEC-23; §23.1), docs/spec-questions.md, docs/standards/stack.md.
- No module spec exists yet (specs/ is empty), so no spec Change log line was added.
- ADR-0012 and ADR-0014 still describe these points as open. They are accepted ADRs and are not edited; the spec and stack.md hold the answers.
## Tasks          checklist, each ends with a passing test
No code exists yet (the skeleton is not built), so no tests or code are part of this change. When M4 and the audit module are built, each of these needs a failing test first:
- [ ] FR-4-6: a comparable on a different basis with a `source_reference` found in the feed is verified; with one not found, BM-02 amber.
- [ ] FR-4-6: a comparable on a different basis without a `source_reference` shows "Not verifiable — different area basis" and raises no BM-02.
- [ ] FR-4-7: comparables on a different basis are left out of BM-03.
- [ ] FR-4-7: when no comparables on the feed's basis remain, BM-03 shows "Not checked — no comparables on feed basis" and never counts as passed.
- [ ] FR-4-8: BM-04's mean comparable date includes comparables on every basis.
- [ ] SEC-23 / TST-22: `/audit/verify` reads the anchor file from object storage and detects a full-chain rewrite made in the database only.
## Proof          tests run, pull request link
No tests yet (no code). Spec diff on branch `docs/adr-0012-0017-stack`; pull request not opened yet. No estimate ID recorded (not estimated with /estimate).
## Review         (added by /explain-diff when a human review is done)
