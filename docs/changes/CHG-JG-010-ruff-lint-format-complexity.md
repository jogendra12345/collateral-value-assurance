# CHG-JG-010: Ruff lint, format and complexity (F1b-1)          Status: Done
## Request        what was asked
F1b-1 Ruff lint, format and complexity ≤ 10 (F-JG-005, ENG-3, ADR-0017, stack.md): ruff as a pinned dev dependency, configured in backend/pyproject.toml for Python 3.12 with lint rules E, W, F, I, B, UP and C90 (max-complexity 10), and ruff format; applied to backend/src and backend/tests. No S rules: security scanning is Bandit (ADR-0017), later. Record the rule set as a new requirement in specs/platform/spec.md. Format and fix the existing code until it passes, changing behaviour nowhere (all tests and lint-imports must still pass). Tests: the current tree passes `ruff check` and `ruff format --check`; on a temporary copy, a function with complexity 11 is caught and one with complexity 10 passes. Also split the F1b line in docs/plan/build-order.md into F1b-1 and F1b-2.
## Spec changes   IDs added / changed / removed
- Added: PLT-005 Lint, format and complexity (ENG-3, ADR-0017, stack.md).
- Changed: PLT-001, development dependencies are pytest, import-linter and ruff.
- Changed: spec Source line adds ENG-3 and PLT-005; Related ADRs add ADR-0017.
- Changed: docs/plan/build-order.md, F1b split into F1b-1 (ruff) and F1b-2 (mypy `--strict`).
- Changed after review: PLT-005 states that per-file `# ruff: noqa` / `# flake8: noqa` count as `# noqa`, and that ruff is configured only in `backend/pyproject.toml` (no `ruff.toml` / `.ruff.toml`); the "rule set weakened" scenario names both.
- Decided after review (product owner): PLT-005 bans formatter suppressions (`# fmt: off`, `# fmt: on`, `# fmt: skip`, `# yapf: disable`, `# yapf: enable`); the "rule set weakened" scenario names them.
- CVA-SPEC.md: no change.
- Dependencies (coding-standards §7): ruff (development only, MIT licence), the lint and format tool chosen in ADR-0017 and stack.md.
## Tasks          checklist, each ends with a passing test
- [x] ruff 0.17.8 pinned (`ruff==0.17.8`) as a development dependency, relocked; `[tool.ruff]` target `py312`, `[tool.ruff.lint]` select E, W, F, I, B, UP, C90, `[tool.ruff.lint.mccabe]` max-complexity 10; format and line length (88) are ruff's defaults
- [x] Existing code: `ruff format` on 6 files; 10 long docstrings and comments wrapped by hand (3 port docstrings, `import_rules.py`, three test-module docstrings). No logic changed; lint-imports and every earlier test still pass. No B or UP findings
- [x] PLT-001: `test_plt_001_pyproject_pins_python_3_12` expects import-linter, pytest and ruff
- [x] Tests in `backend/tests/test_platform_lint.py`: `test_plt_005_ruff_configuration_matches_the_spec`, `test_plt_005_ruff_is_pinned_to_one_exact_version`, `test_plt_005_code_has_no_noqa_comments`, `test_plt_005_code_has_no_formatter_suppressions`, `test_plt_005_ruff_is_configured_only_in_backend_pyproject`, `test_plt_005_current_tree_passes_ruff_check`, `test_plt_005_current_tree_passes_ruff_format_check`, and on a temporary copy `test_plt_005_complexity_11_is_caught[×2]`, `test_plt_005_complexity_10_passes[×2]` (in `src` and `tests`), `test_plt_005_noqa_comment_is_detected[×5]`, `test_plt_005_formatter_suppression_is_detected[×5]`, `test_plt_005_other_ruff_config_is_detected[×4]`
- [x] Reviewer: two real gaps fixed (per-file `ruff: noqa` / `flake8: noqa` were not detected; a `ruff.toml` / `.ruff.toml` could override the checked settings); the tests now run `ruff check` and `ruff format --check` with no paths, as "Checked by" says. Decided: formatter suppressions banned too (product owner), with `test_plt_005_code_has_no_formatter_suppressions` and `test_plt_005_formatter_suppression_is_detected[×5]`
## Proof          tests run, pull request link
- `cd backend && uv sync --locked && uv lock --check`: pass
- `uv run ruff check`: All checks passed; `uv run ruff format --check`: 30 files already formatted
- `uv run lint-imports`: Contracts: 5 kept, 0 broken.
- `uv run pytest -v`: 139 passed (Python 3.12.16, pytest 9.2.0)
- A real `cva/domain/probe_tmp.py` with complexity 11 added by hand fails `test_plt_005_current_tree_passes_ruff_check` (C901, 11 > 10); removed afterwards
- Estimate: F-JG-005
- Pull request: not opened yet
## Review         (added by /explain-diff when a human review is done)
