# CHG-JG-009: Outside-library rules (F1a-2b)          Status: Done
## Request        what was asked
F1a-2b Outside-library rules (F-JG-004, D-21, PLT-004): check every outside-library rule with one AST-based import check in the tests (like the PLT-003 one, using `sys.stdlib_module_names`), not import-linter, because import-linter cannot express "standard library only" and FastAPI, SQLAlchemy and Pydantic are not installed yet. Rules: `domain` and `ports` standard library only; `application` standard library + `pydantic`; `fastapi` and `sqlalchemy` only in `adapters` and `interfaces`; imports of `cva` itself are left to the import-linter contracts. Reuse the same helper for the PLT-003 port check, which must now allow `cva.domain` (D-21), and update PLT-003's "standard library only for now" sentence. Move the PLT-002 sentence "Apart from `__init__.py`, no Python module sits directly under `cva`… Decided in CHG-JG-008." to just before "The packages hold no business code yet." with the wording unchanged. Update PLT-004's "Checked by" line. Tests: the current tree passes; on a temporary copy, a forbidden outside import is caught in each layer, and pydantic in `application` and fastapi in `adapters`/`interfaces` pass.
## Spec changes   IDs added / changed / removed
- Changed: PLT-004 "Checked by": outside-library rules checked by one AST import check in `backend/tests/` (F1a-2b); `cva` and relative imports left to the contracts; `adapters` and `interfaces` allow any library (that it is a `stack.md` library is enforced when the dependency is added, coding-standards §7), and the adapter-only `stack.md` libraries are excluded from `domain`, `ports` and `application` by their allow-lists (wording fixed at approval); static import statements only.
- Added: PLT-004 scenarios "forbidden outside library" and "allowed outside library".
- Changed: PLT-003, port files import only the standard library and `cva.domain` (D-21); the port import check covers outside libraries only; scenario wording to match.
- Changed: PLT-002, the CHG-JG-008 sentence moved before "The packages hold no business code yet." (wording unchanged).
- Changed: the five layer READMEs now say the outside-library rules are checked by `backend/tests/import_rules.py` (was "from F1a-2b").
- CVA-SPEC.md: no change. No new dependencies.
## Tasks          checklist, each ends with a passing test
- [x] `backend/tests/import_rules.py`: one AST helper; per-layer allow-lists (`domain`, `ports`: none; `application`: `pydantic`; `adapters`, `interfaces`: any); `cva` and relative imports skipped
- [x] PLT-003 port check reuses the helper; `cva.domain` and relative imports allowed: `test_plt_003_port_file_imports_no_outside_library[×11]`, `test_plt_003_outside_library_import_is_detected`, `test_plt_003_port_may_import_cva_domain`
- [x] PLT-004 tests in `backend/tests/test_platform_outside_libraries.py`, every added import on a temporary copy: `test_plt_004_current_tree_imports_only_allowed_outside_libraries`, `test_plt_004_unchanged_copy_imports_only_allowed_outside_libraries`, `test_plt_004_every_layer_has_a_rule`, `test_plt_004_forbidden_outside_library_is_caught[×10]` (pydantic, fastapi, sqlalchemy in `domain` and `ports`, including nested, `TYPE_CHECKING` and sub-package cases; fastapi, sqlalchemy, celery, boto3 in `application`), `test_plt_004_allowed_outside_library_passes[×6]` (pydantic in `application`; fastapi and sqlalchemy in `adapters` and `interfaces`; standard library, `cva` and relative imports)
- [x] Layer READMEs point to the import check
- [x] Reviewer: no gaps
## Proof          tests run, pull request link
- `cd backend && uv sync --locked && uv lock --check`: pass
- `uv run lint-imports`: Contracts: 5 kept, 0 broken.
- `uv run pytest -v`: 114 passed (Python 3.12.16, pytest 9.2.0)
- A real `cva/application/probe_tmp.py` with `import celery` added by hand fails `test_plt_004_current_tree_imports_only_allowed_outside_libraries`; removed afterwards
- Estimate: F-JG-004
- Pull request: not opened yet
## Review         (added by /explain-diff when a human review is done)
