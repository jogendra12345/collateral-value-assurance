# CHG-JG-018: Domain + application coverage gate (F1f-1g-2)          Status: Done
## Request        what was asked
F1f-1g-2 (no /estimate: estimates paused for the rest of F1): the ≥ 90% coverage check for cva.domain and cva.application together (TST-1, PLT-011), passing while they hold no executable code and counting as soon as code exists; tests on a temporary copy: below 90% fails, at or above passes, empty layers pass. Also (product owner decision, 21 Dec 2026): estimates paused from F1f-1g-2 to the end of F1 (CLAUDE.md definition of done and docs/plan/build-order.md). Housekeeping: F1f-1g-1 ticked, CHG-JG-017 pull request #18 (merged).
## Spec changes   IDs added / changed / removed
- Changed: PLT-011 renamed "Coverage measured and gated"; adds the domain + application gate (command, empty layers, "No data to report", local use), "Checked by" and two scenarios; "gate weakened" covers the step.
- Changed: PLT-009 adds step 11 to the backend job; the "added later" sentence no longer lists the coverage gates.
- Decided at approval (product owner): points 1–4 (separate command and CI step; 90 and the two layers written once, in that command; `coverage` from pytest-cov; the listed test cases), plus a test that code in a feature subpackage (`src/cva/domain/benchmark/`) below 90% fails and at or above passes, so a change in how `*` matches folders is caught. Housekeeping: F-JG-012 actual recorded (20 minutes, to the merge of #18).
- Changed after review: PLT-011's first sentence says the 80% gate applies without `--no-cov` and the 90% check is a separate command after pytest (CI step 11); "No data to report" now has a test; the tests run the CI step's command, split into words, and the PLT-009 test reads the same constant.
- CVA-SPEC.md: no change.
- Dependencies: none new; `coverage` is the program pytest-cov already brings (coverage.py 7.18.0).
## Tasks          checklist, each ends with a passing test
- [x] Backend CI job step 11 "Coverage of domain and application": `uv run coverage report --include="src/cva/domain/*,src/cva/application/*" --fail-under=90`, after pytest
- [x] Tests in `backend/tests/test_platform_coverage.py`, on the temporary copy (`uv run pytest` must pass its 80% gate first, then the command): domain 50.00%, application 89.80% and `domain/benchmark/` 50.00% fail (`total of … is less than fail-under=90.00`); empty layers (100.00%), application 90.00%, domain 100% + application 80% together 90.00%, domain 95.00% and `domain/benchmark/` 90.00% pass; no layer packages fails with "No data to report."; the command run is the CI string split into words; step 11 is the backend job's last step, right after pytest. PLT-009 test: step list and whole job include step 11
- [x] Reviewer: PLT-011 first sentence clarified (without `--no-cov`; separate command after pytest); "No data to report" tested; the tests and the PLT-009 test share one command constant
## Proof          tests run, pull request link
- `uv run --directory backend pre-commit run --all-files`: all six hooks Passed
- `uv run mypy`: Success: no issues found in 14 source files
- `uv run ruff check`: All checks passed!; `uv run ruff format --check`: 39 files already formatted
- `uv run lint-imports`: Contracts: 5 kept, 0 broken.
- `uv run pytest -q`: 265 passed; `Required test coverage of 80.0% reached. Total coverage: 100.00%`
- Step 11 command: domain and application `__init__.py` 0 statements, `TOTAL 0 0 0 0 100.00%`, exit 0 (Windows)
- Estimate: paused (F1)
- Pull request: not opened yet
## Review         (added by /explain-diff when a human review is done)
