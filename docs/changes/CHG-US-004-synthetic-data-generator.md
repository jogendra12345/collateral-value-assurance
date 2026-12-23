# CHG-US-004: Synthetic data generator (G3)          Status: Approved
## Request        what was asked
Developer 2 (US), 23 Dec 2026: build the synthetic data generator, tasks G3-1 to G3-12 (SPEC §11, FR-SX-1, FR-SX-5, FR-SX-6). Estimate: off (branch). Branch `Dev_work_US-23/12/16`. Out of scope: the R1–R8 PDFs and answer keys (G1, Developer 1), `sim-external` (G4) and ingestion (G5).

Decided by US with the request: D-33 (quarters), D-34 (±3% trend), D-35 (missing rates and defect counts).

**Choices made while drafting, approved by US on 23 Dec 2026:**
1. **260 whole weeks.** The 60 months start on a Wednesday and end on a Monday. Only whole Sunday–Thursday weeks get a bulletin: exactly 260, the last ending 26 Nov 2026 (SYN-005).
2. **"Last 4 quarters" is Q3 2025 to Q3 2026,** the last full quarter; Q4 2026 stays level (SYN-004).
3. **Prices are drawn evenly spread, not independently.** In a simulation with 34 sales a quarter, independent draws moved a flat cell's median by more than 3% in about half of the cases; evenly spread draws never moved it by more than 1% (SYN-003).
4. **No sales for shops and service buildings.** The real bulletin we checked has no label for them, and we do not invent one (SYN-003).
5. **Three municipalities have no sales,** because no demo district is in them (SYN-002).

**Dependency:** docs/plan/build-order.md puts G0 (shared contracts, §12.10) before G3. US approved going ahead on G0 with this change on 23 Dec 2026. G0 still needs its own `/change`, so it is not ticked. G3 writes the §10.6 fields, not the §12.10 ones; the overlap is the property-type and district mappings, which both developers agree together.

**Open question:** Q-14 (does GV-02 count groups with one property?). It does not block G3: the generated data suits either answer.
## Spec changes   IDs added / changed / removed
- Added: specs/synthetic/spec.md, SYN-001 to SYN-012.
- Changed: CVA-SPEC.md §11.2 (volume, trends, data errors) and §11.3 (defect counts), for D-33 to D-35.
- docs/spec-questions.md: D-33 to D-35 decided; Q-14 opened.
- Changed with the code: specs/platform/spec.md, PLT-007, PLT-009, PLT-012, PLT-013, PLT-014, PLT-015 and PLT-019, so that the shared checks cover `synthetic/` (SYN-001). SYN-004: the earlier 4-quarter limit covers The Pearl and Lusail units only up to Q3 2025, before their fall.

New packages for `synthetic/` only, never in the production images: `pydantic` 2.14.4 (MIT), `pyyaml` 6.0.5 (MIT), `weasyprint` 70.0 (BSD-3-Clause); for tests `hypothesis` 6.175.0 (MPL-2.0), `pypdfium2` 5.15.2 (Apache-2.0 or BSD-3-Clause; reads the PDFs back) and the test and lint tools the backend already uses. `jinja2` was planned but is not used: Semgrep blocks its direct use, and the bulletins need only escaped text. No database change.
## Tasks          checklist, each ends with a passing test
- [x] G3-1 Project, seed, separate random streams, CI checks (SYN-001)
- [x] G3-2 Settings and their validation (SYN-002)
- [x] G3-3 Property sales (SYN-003)
- [x] G3-4 Price trends (SYN-004)
- [x] G3-5 Weekly bulletins (SYN-005)
- [x] G3-6 Planted data errors (SYN-006)
- [x] G3-7 JSON, CSV and PDF files (SYN-007)
- [x] G3-8 Valuer firms and valuers, with the name check (SYN-008)
- [x] G3-9 Properties, loans and borrower groups (SYN-009)
- [x] G3-10 Valuations and governance cases (SYN-010)
- [x] G3-11 Properties behind R1–R8 (SYN-011)
- [x] G3-12 Final checks, manifest and saving (SYN-012)
- [x] README and CHANGELOG
- [x] Pillow advisory: 30-day exception (PLT-013)
- [ ] reviewer, tester and code-reviewer agents
- [ ] Tick G3 in docs/plan/build-order.md
## Proof          tests run, pull request link
Run on 23 Dec 2026 on the developer's laptop:
- All generator tests in the `test` image, with no network: 80 passed, coverage 97.26%. After the later changes to `pdf.py` and `generate.py`, the 7 PDF tests passed again; the last edit to `pdf.py` left every generated file unchanged.
- Two full runs in the container with seed 7319: 787 files, all identical. 268 s and 290 s, nearly all of it PDFs. NFR-7 allows 10 minutes for the whole install, so G4 must plan for this.
- Seeds 1, 2 and 3 also pass every SYN-012 check.
- `ruff`, `mypy --strict`, Bandit and Semgrep: no blocking findings.
- Platform tests for the changed CI, scans, Dependabot, Makefile and hooks pass, except one that needs Node.js 26.15.0 (the laptop has 24.19.0). The hook tests that install the frontend were not run, for the same reason.
- Firm names: 12 web searches on 23 Dec 2026, no result named any of them.

**Pillow advisory: 30-day exception, approved by US on 23 Dec 2026, expires 22 Jan 2027.** WeasyPrint needs `pillow`. GHSA-rr9w-vmjp-9cg9 / CVE-2026-137940 (published 22 Dec 2026, ImageMath division) affects every release up to 13.0.0, and there is no fix yet. pip-audit and OSV-Scanner therefore blocked (PLT-015). The generator opens no images and never loads ImageMath; a SYN-007 test guards this. Remove both entries when a fixed Pillow is released.
## Review         (added by /explain-diff when a human review is done)
