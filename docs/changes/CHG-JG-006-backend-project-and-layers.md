# CHG-JG-006: Backend project and layer packages (F1a-1a)          Status: Done
## Request        what was asked
F1a-1a Backend project and layer packages (F-JG-001): `backend/pyproject.toml` with Python 3.12 pinned and `uv.lock` committed; `backend/src/cva/{domain,application,ports,adapters,interfaces}` with a README each; `backend/tests/` with a test that every layer package imports (ADR-0001, ADR-0007, stack.md). No ports, no business code.
## Spec changes   IDs added / changed / removed
- Added: specs/platform/spec.md (new capability spec), with PLT-001 Backend project and PLT-002 Layer packages, from CVA-SPEC.md §8.1, §8.2, ENG-4, ENG-7 and ADR-0001, ADR-0002, ADR-0007.
- Decided in this change (PLT-002): feature modules (M1–M6, ingestion, platform) are packages inside each layer, for example `cva/domain/benchmark/`, never directly under `cva`. No ADR states this; it follows from the ADR-0007 layout, where the five layers sit directly under `cva`.
- CVA-SPEC.md: no change. No product rule changes.
- Dependencies (coding-standards §7):
  - pytest (development only): the test runner chosen in ADR-0017 / stack.md.
  - uv_build (build backend only): uv's own build backend, needed so the `src/` layout installs as the `cva` package; same tool as the chosen package manager (stack.md), MIT/Apache-2.0.
## Tasks          checklist, each ends with a passing test
- [x] Backend project: `backend/pyproject.toml` (Python `==3.12.*`, no runtime dependencies, dev group pytest, build backend `uv_build`), `backend/.python-version` (3.12), `backend/uv.lock` (PLT-001): `test_plt_001_tests_run_on_python_3_12`, `test_plt_001_pyproject_pins_python_3_12`, `test_plt_001_lock_file_is_up_to_date`
- [x] Layer packages `backend/src/cva/{domain,application,ports,adapters,interfaces}`, each with `__init__.py` and a README stating its §8.2 contents and the inward-only rule (PLT-002): `test_plt_002_every_layer_package_imports[*]`, `test_plt_002_cva_contains_exactly_the_five_layers` (counts folders only, ignoring `__pycache__`), `test_plt_002_plain_file_under_cva_is_not_a_package`, `test_plt_002_extra_package_under_cva_is_detected`, `test_plt_002_every_layer_has_a_readme[*]`
- [x] `.gitignore`: `.pytest_cache/`
- [x] Edge cases checked by hand: an extra package under `cva` fails `test_plt_002_cva_contains_exactly_the_five_layers`; a dependency added to `pyproject.toml` without relocking fails `test_plt_001_lock_file_is_up_to_date`
- [x] Reviewer: two real gaps fixed (READMEs claimed a framework rule that conflicts with ADR-0002, and per-layer import rules no source defines; now they state only §8.2). The per-layer import rules are logged as open question Q-3 in `docs/spec-questions.md`, for F1a-2. Missing test for "only development dependency is pytest" added.
## Proof          tests run, pull request link
- `cd backend && uv sync --locked && uv run pytest -v`: 16 passed (Python 3.12.16, pytest 9.2.0)
- With an extra `cva/benchmark/` folder and a `cva/py.typed` file added by hand: only `test_plt_002_cva_contains_exactly_the_five_layers` fails (the folder), not the file
- `uv lock --check`: passes
- Estimate: F-JG-001
- Pull request: not opened yet
## Review         (added by /explain-diff when a human review is done)
