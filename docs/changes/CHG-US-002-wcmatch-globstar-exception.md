# CHG-US-002: Time-boxed exceptions for the wcmatch `**` advisory          Status: Approved
## Request        what was asked
Fix the failing `dependency-scan` (and `backend`) checks: CVE-2026-141598 / GHSA-5fhc-4v76-7q52, published 22 Dec 2026, blocks every pull request because `.github/semgrep/uv.lock` holds wcmatch 8.5.2. Spec text approved by Developer 2 on 23 Dec 2026. Estimate: paused (F1).
## Spec changes   IDs added / changed / removed
- Changed in `specs/platform/spec.md`: PLT-013 holds 15 entries instead of 13 (two for this advisory, one per scanner); PLT-014 names both wcmatch advisories its guard protects.
- CVA-SPEC.md: no change. ADR: none needed. Dependencies: none.
- Risk review, 23 Dec 2026:
  - No upgrade: the fix is wcmatch 13.0; semgrep 1.189.0 and 1.190.0 (the newest) require `wcmatch~=8.3`.
  - The function is called (rule `paths` filters, with `GLOBSTAR` on), the slow case is not: it needs three or more `**`. Semgrep turns each rule pattern into at most two `**` (`**/<pattern>/**`), and the pinned rules' patterns have at most one `*` of their own.
  - Measured on wcmatch 8.5.2 with every pattern Semgrep generates from the pinned rules (9 patterns, 18 generated) and crafted paths up to 4,096 characters: about 2 ms at worst. Control, a pattern with three `**` and a 1,000-character path: about 0.75 s.
## Tasks          checklist, each ends with a passing test
- [x] PLT-013 and PLT-014 in the platform spec
- [x] Failing test, then the two entries in `config/security-exceptions.yaml`
- [ ] Developer 1 agrees to the exceptions and their owner (US)
## Proof          tests run, pull request link
- Failing first: `test_plt_013_real_exceptions_file_holds_exactly_these_entries` failed before the entries were added.
- `uv run pytest --no-cov` in `backend/`, 23 Dec 2026: `test_platform_security_gate.py` 107 passed; `test_platform_dependency_scan.py` 30 passed (both gates on the current lock included); `test_platform_sast.py` 43 passed (the rule path pattern guard included). `ruff check`, `ruff format --check`, `mypy`, `lint-imports`: no problem.
- Not run locally: the rest of the suite (needs Node.js 26.15.0 and Docker); CI runs it.
## Review         (added by /explain-diff when a human review is done)
