# CHG-JG-011: mypy --strict (F1b-2)          Status: Done
## Request        what was asked
F1b-2 mypy --strict (F-JG-006, ENG-1, ADR-0017, stack.md): mypy as a dev dependency pinned with ==, configured in backend/pyproject.toml so that a plain `uv run mypy` in backend/ (no arguments, like ruff) checks exactly cva.domain, cva.application and cva.ports with strict = true and python_version 3.12. Nothing else is checked: not adapters, interfaces or tests. No `# type: ignore` in those three layers (any form, including with an error code), and mypy configured only in backend/pyproject.toml (no mypy.ini, .mypy.ini or setup.cfg mypy section), the same rules as PLT-005. Record this as a new requirement in specs/platform/spec.md. Fix any existing code that fails, with no behaviour change. Tests: the current tree passes; on a temporary copy a type error in each strict layer is caught, a `# type: ignore` in each strict layer is caught, and an untyped function in adapters and in interfaces is not reported. Add .mypy_cache/ to .gitignore. Housekeeping: F-JG-005 actual recorded, F1b-1 ticked, CHG-JG-010 pull request #10 (merged).
## Spec changes   IDs added / changed / removed
- Added: PLT-006 Strict type checking (ENG-1, ADR-0017, stack.md).
- Added beyond the request, approved by the product owner: PLT-006 also bans `# mypy: ...` inline configuration comments and `typing.no_type_check` in the three layers, because each turns checking off like `# type: ignore`.
- Decided after review (product owner, option A): PLT-006 bans `.pyi` stub files in `cva.domain` and `cva.application`, because a stub hides the `.py` file next to it from mypy; the "checking weakened" scenario names it. `cva.ports` is already covered by the PLT-003 folder allow-list.
- Changed: PLT-001, development dependencies are pytest, import-linter, ruff and mypy.
- Changed: spec Source line adds ENG-1 (and the range now reads PLT-001 to PLT-006).
- Changed while building: PLT-006 names `mypy_path = "src"`, so mypy reads `cva` from the source tree next to the configuration (a temporary copy in the tests), not from the installed package.
- `.gitignore`: `.mypy_cache/`.
- CVA-SPEC.md: no change.
- Dependencies (coding-standards §7): mypy (development only, MIT licence), the type checker chosen in ADR-0017 and stack.md.
## Tasks          checklist, each ends with a passing test
- [x] mypy 2.5.0 pinned (`mypy==2.5.0`) as a development dependency, relocked; `[tool.mypy]` in `backend/pyproject.toml`: `python_version = "3.12"`, `strict = true`, `mypy_path = "src"`, `packages` = the three layers. `uv run mypy` checks 14 files (three layer `__init__.py` files and the 11 ports); no existing code needed fixing
- [x] PLT-001: `test_plt_001_pyproject_pins_python_3_12` expects import-linter, mypy, pytest and ruff
- [x] Tests in `backend/tests/test_platform_types.py`: `test_plt_006_mypy_configuration_matches_the_spec`, `test_plt_006_mypy_is_pinned_to_one_exact_version`, `test_plt_006_mypy_is_configured_only_in_backend_pyproject`, `test_plt_006_strict_layers_do_not_turn_checking_off`, `test_plt_006_current_tree_passes_mypy`, and on a temporary copy `test_plt_006_unchanged_copy_passes_mypy`, `test_plt_006_type_error_in_strict_layer_is_caught[×6]` (type error and untyped function in each strict layer), `test_plt_006_type_error_in_feature_subpackage_is_caught[×4]` (`domain` and `application`, with and without `__init__.py`), `test_plt_006_untyped_function_outside_strict_layers_is_not_reported[×2]`, `test_plt_006_turning_checking_off_is_detected[×21]` (`# type: ignore` in three forms, two `# mypy:` comments, `typing.no_type_check` used and imported, in each strict layer), `test_plt_006_other_mypy_config_is_detected[×3]` (`mypy.ini`, `.mypy.ini`, `setup.cfg` with a mypy section), `test_plt_006_domain_and_application_have_no_stub_files`, `test_plt_006_stub_file_is_detected[×4]`
- [x] `.gitignore`: `.mypy_cache/`
- [x] Reviewer: subpackage test added (probes were only at the top of each layer); change record brought in line with the approved scope. A `.pyi` stub next to a `.py` file makes mypy check the stub and skip the `.py` (confirmed on a scratch copy); decided by the product owner: stubs banned in `domain` and `application`, with `test_plt_006_domain_and_application_have_no_stub_files` and `test_plt_006_stub_file_is_detected[×4]` (each layer, top level and in a feature subpackage)
## Proof          tests run, pull request link
- `cd backend && uv sync --locked && uv lock --check`: pass
- `uv run mypy`: Success: no issues found in 14 source files
- `uv run ruff check`: All checks passed!; `uv run ruff format --check`: 31 files already formatted
- `uv run lint-imports`: Contracts: 5 kept, 0 broken.
- `uv run pytest -q`: 186 passed (Python 3.12.16)
- Added by hand to the real tree and each caught by its current-tree test, then removed: a type error and a `# type: ignore` in `cva/application`, a `.pyi` stub in `cva/domain`
- Estimate: F-JG-006
- Pull request: not opened yet
## Review         (added by /explain-diff when a human review is done)
