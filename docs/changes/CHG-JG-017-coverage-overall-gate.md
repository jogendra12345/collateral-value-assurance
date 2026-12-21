# CHG-JG-017: Coverage measured, overall gate (F1f-1g-1)          Status: Done
## Request        what was asked
F1f-1g-1 Coverage measured, overall gate (F-JG-012, TST-1, ADR-0017): pytest-cov as a dev dependency (>= like pytest; locked in uv.lock), configured only in backend/pyproject.toml, measuring backend/src/cva only (not tests) with branch coverage and fail-under 80 for all of cva; the backend CI job's pytest step and the pre-commit-free `uv run pytest` both run with coverage. Record it as a new requirement in specs/platform/spec.md and update PLT-009's pytest step. Tests: on a temporary copy, code that brings cva below 80% fails and at or above passes. pytest-cov, not coverage.py directly, as ADR-0017 and stack.md name it. Also: F1f-1g split into F1f-1g-1 and F1f-1g-2 in docs/plan/build-order.md. Housekeeping: F-JG-011 actual recorded, F1f-1b-2 and F1f-1b ticked, CHG-JG-016 pull request #17 (merged) with its proof.
## Spec changes   IDs added / changed / removed
- Added: PLT-011 Coverage measured, overall gate (TST-1, ADR-0017).
- Changed: PLT-001, development dependencies add pytest-cov.
- Changed: PLT-009, the pytest step measures coverage and runs the gate; the "added later" sentence names PLT-011 and F1f-1g-2.
- Changed: spec Source line adds TST-1 and PLT-011.
- Decided at approval (product owner): all eight proposed points; and no coverage exclusion pragmas (`# pragma: no cover`, `# pragma: no branch`, any spacing or case) in `backend/src/cva`, because each removes code from the count as `# noqa` does for ruff, with a test that each form is detected on a temporary copy and the tree has none; the config test rejects any `exclude_lines`, `exclude_also` or `omit` setting.
- Changed after review: `.pytest.ini` added to the files that must not exist (pytest 9 reads it before `pyproject.toml`); the pytest-cov `>=` bound is tested; PLT-009's "added later" sentence names only F1f-1g-2; the pragma sentence says the check is stricter than coverage.py about case.
- Decided after review (product owner): coverage.py's three built-in default exclusions are accepted and named in PLT-011 — function bodies that are only `...`, `if TYPE_CHECKING:` blocks, and the never-taken branch of constant `while True:` / `if True:` conditions — none of them can hide code that runs. "No exclusions" became "no exclusion settings and no pragmas".
- CVA-SPEC.md: no change.
- Dependencies (coding-standards §7): pytest-cov (development only, MIT), which brings coverage.py (Apache-2.0); named in stack.md and ADR-0017 for TST-1.
## Tasks          checklist, each ends with a passing test
- [x] pytest-cov `>=7.1.0` added to the dev group and locked (brings coverage 7.18.0); `[tool.pytest.ini_options]` `addopts = ["--cov", "--cov-report=term-missing"]`, `[tool.coverage.run]` `source_pkgs = ["cva"]`, `branch = true`, `[tool.coverage.report]` `fail_under = 80`, `precision = 2`, only in `backend/pyproject.toml`; `.coverage` in `.gitignore`
- [x] Tests in `backend/tests/test_platform_coverage.py`: configuration exact (any extra setting such as `exclude_lines`, `exclude_also`, `partial_branches` or `omit` rejected, ×6); no other config file (`.coveragerc`, `setup.cfg`, `tox.ini`, `pytest.ini`, `.pytest.ini`, `pytest.toml`, `.pytest.toml`); `.coverage` ignored; no pragmas in `src/cva`; each pragma form detected on a temporary copy (×7, strings built at run time); pytest-cov has a `>=` bound; on a temporary copy with the real `pyproject.toml` and `uv.lock`: 50.00%, 79.59% and 76.19% (lines 100%, branches half) fail with `FAIL Required test coverage of 80.0% not reached`, 80.00% and 90.00% pass; PLT-001 list includes pytest-cov
- [x] Reviewer: `.pytest.ini` added (an empty one drops `--cov`; shown failing the test, then removed); `>=` bound tested; PLT-009 sentence fixed; pragma wording; coverage.py's built-in defaults named in PLT-011 as decided after review
## Proof          tests run, pull request link
- `uv run --directory backend pre-commit run --all-files`: all six hooks Passed
- `uv run mypy`: Success: no issues found in 14 source files
- `uv run ruff check`: All checks passed!; `uv run ruff format --check`: 39 files already formatted
- `uv run lint-imports`: Contracts: 5 kept, 0 broken.
- `uv run pytest -q`: 254 passed; `TOTAL 22 0 0 0 100.00%`; `Required test coverage of 80.0% reached. Total coverage: 100.00%` (Windows)
- Estimate: F-JG-012
- Pull request: not opened yet
## Review         (added by /explain-diff when a human review is done)
