# CHG-JG-012: pre-commit with the four backend hooks (F1c-1)          Status: Done
## Request        what was asked
F1c-1 pre-commit with the four backend hooks (F-JG-007, ENG-11, ADR-0017, stack.md): pre-commit as a backend dev dependency (pinned in uv.lock; add it to PLT-001's list), and a repo-root .pre-commit-config.yaml with four local hooks that run exactly the spec's "Checked by" commands: `uv run --directory backend ruff check`, `ruff format --check`, `mypy` and `lint-imports`, each with pass_filenames: false. Record this as a new requirement in specs/platform/spec.md, including how a developer installs the hooks. Tests: in a temporary git repo copy with the hooks installed, a commit with a lint error is blocked, one with a type error in domain is blocked, and a clean commit passes. Also: F1c split into F1c-1 and F1c-2 in docs/plan/build-order.md. Housekeeping: F-JG-006 actual recorded, F1b-2 ticked, CHG-JG-011 pull request #11 (merged).
## Spec changes   IDs added / changed / removed
- Added: PLT-007 Pre-commit hooks (ENG-11, ADR-0017, stack.md).
- Changed: PLT-001, development dependencies are pytest, import-linter, ruff, mypy and pre-commit.
- Changed: spec Source line adds ENG-11 and PLT-007.
- Changed: docs/plan/build-order.md, F1c split into F1c-1 (this) and F1c-2 (gitleaks).
- Changed after review: PLT-007 says the hooks run the commands only (the PLT-004 AST import check and the PLT-005/PLT-006 configuration checks stay in pytest and CI); corrects the sentence on what is checked (files under `backend/` never added to git are checked too); adds the "format error" and "forbidden import between layers" scenarios.
- CVA-SPEC.md: no change.
- Dependencies (coding-standards §7): pre-commit (development only, MIT licence), the hook runner chosen in ADR-0017 and stack.md. Its dependency pyyaml (MIT) is also used directly by `test_platform_pre_commit.py` to read `.pre-commit-config.yaml`; it is not declared separately because pre-commit requires it to read that same file.
## Tasks          checklist, each ends with a passing test
- [x] pre-commit 4.7.0 (`pre-commit>=4.7.0`, locked in `backend/uv.lock`) as a backend development dependency; repo-root `.pre-commit-config.yaml` with four local hooks (`ruff-check`, `ruff-format`, `mypy`, `lint-imports`), each `language: system`, `pass_filenames: false`, `always_run: true`
- [x] PLT-001: `test_plt_001_pyproject_pins_python_3_12` expects import-linter, mypy, pre-commit, pytest and ruff
- [x] Tests in `backend/tests/test_platform_pre_commit.py`: `test_plt_007_config_has_exactly_the_four_backend_hooks`, and in one temporary git repository (copy of the config and `backend/`, own venv from `uv sync --locked`, hooks installed with the PLT-007 install command, `VIRTUAL_ENV` and `GIT_*` removed from the environment): `test_plt_007_clean_commit_is_made` (all four hooks Passed), `test_plt_007_lint_error_blocks_the_commit`, `test_plt_007_type_error_in_domain_blocks_the_commit`, `test_plt_007_format_error_blocks_the_commit`, `test_plt_007_forbidden_import_between_layers_blocks_the_commit`; each blocked test checks that HEAD did not move and that the expected hook Failed
- [x] Reviewer: spec wording corrected (hooks run the commands only; untracked files under `backend/` are checked too); format and import-rule blocking tests and scenarios added; pyyaml use recorded above
## Proof          tests run, pull request link
- `cd backend && uv sync --locked && uv lock --check`: pass
- `uv run --directory backend pre-commit run --all-files` on the real tree (hooks not installed): ruff check, ruff format --check, mypy, lint-imports all Passed
- `uv run mypy`: Success: no issues found in 14 source files
- `uv run ruff check`: All checks passed!; `uv run ruff format --check`: 32 files already formatted
- `uv run lint-imports`: Contracts: 5 kept, 0 broken.
- `uv run pytest -q`: 192 passed (Python 3.12.16)
- The real repository's `.git/hooks` has no pre-commit hook installed by the tests
- Estimate: F-JG-007
- Pull request: not opened yet
## Review         (added by /explain-diff when a human review is done)
