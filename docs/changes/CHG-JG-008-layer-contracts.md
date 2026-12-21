# CHG-JG-008: Layer contracts within cva (F1a-2a)          Status: Done
## Request        what was asked
F1a-2a Layer contracts within cva (F-JG-003, ENG-7): import-linter as a development dependency, relocked; contracts between `cva` layers (domain imports nothing else from cva; ports only domain; application only domain and ports; adapters only ports and domain; interfaces application, ports and domain, and only `cva.interfaces.platform.wiring` may import `cva.adapters`); `cva/interfaces/platform/__init__.py` and `wiring.py` holding only a docstring; tests that the current tree passes, that a forbidden cva import in each layer is caught, and that the wiring exception works. Outside-library rules are F1a-2b.
## Spec changes   IDs added / changed / removed
- Decided: Q-3 → D-21 (docs/spec-questions.md, moved from Open to Decided; Open is "None"). The Decided heading now says D-1 to D-20 are in SPEC §23.1 and later decisions name where they are recorded.
- Added: PLT-004 Layer import rules in specs/platform/spec.md (D-21; §8.2, ENG-7). Rules between `cva` layers checked by import-linter (F1a-2a); outside-library rules from F1a-2b.
- Changed: PLT-003 now says what ports may import is set by D-21 and PLT-004.
- Changed: the five layer READMEs state their D-21 rule; the `interfaces` README says it holds only `platform/wiring.py` so far.
- Changed: docs/plan/build-order.md, F1a-2 split into F1a-2a and F1a-2b; F1a-2b also changes the PLT-003 port import check so ports may import `cva.domain` (D-21). F1a-1b ticked.
- Changed: spec Source line no longer says the layer check comes later.
- Changed: CHG-JG-007 pull request line set to #7 (merged).
- Changed: PLT-001, development dependencies are now pytest and import-linter (was pytest only); `test_plt_001_pyproject_pins_python_3_12` checks the new exact list.
- Changed after review (decided by the product owner, option A): PLT-002, apart from `__init__.py` no Python module sits directly under `cva`, and `cva/__init__.py` holds only a docstring; entry points live in `interfaces` (§8.2). Reason: the contracts check only the five layers, so a top-level `cva/main.py` could import `cva.adapters` (confirmed on a temporary copy: 5 kept, 0 broken). Scenario updated to match.
- CVA-SPEC.md: no change.
- Dependencies (coding-standards §7): import-linter (development only), the layer-contract checker chosen in ADR-0001 and ADR-0017 / stack.md.
## Tasks          checklist, each ends with a passing test
- [x] import-linter 2.18 as a development dependency, relocked; five forbidden contracts in `backend/pyproject.toml` for the PLT-004 rules between `cva` layers; the `wiring` exception uses `allowed_imports` (`cva.interfaces.platform.wiring -> cva.adapters` and `-> cva.adapters.**`)
- [x] `cva/interfaces/platform/__init__.py` and `wiring.py`, docstring only
- [x] Tests in `backend/tests/test_platform_layer_contracts.py`, all on a temporary copy of `src/cva` except the real-tree check: `test_plt_004_current_tree_keeps_every_contract`, `test_plt_004_unchanged_copy_keeps_every_contract`, `test_plt_004_forbidden_import_between_layers_is_caught[×13]` (every pair D-21 forbids), `test_plt_004_allowed_imports_between_layers_keep_the_contracts`, `test_plt_004_wiring_may_import_adapters`, `test_plt_004_wiring_may_import_an_adapters_submodule`, `test_plt_004_platform_package_init_may_not_import_adapters`
- [x] PLT-001: `test_plt_001_pyproject_pins_python_3_12` checks the development dependencies are exactly import-linter and pytest
- [x] PLT-002 (option A): `test_plt_002_no_python_module_directly_under_cva`, `test_plt_002_cva_init_holds_only_a_docstring`, and on a temporary copy `test_plt_002_module_directly_under_cva_is_detected`, `test_plt_002_code_in_cva_init_is_detected`, `test_plt_002_plain_file_under_cva_is_allowed`
- [x] `.gitignore`: `.import_linter_cache/`
- [x] Reviewer: one real gap (top-level `cva` modules were not checked; a `cva/main.py` importing `cva.adapters` kept all contracts) closed by option A; two nits fixed (submodule and `platform/__init__.py` tests; spec change log)
## Proof          tests run, pull request link
- `cd backend && uv sync --locked && uv lock --check`: pass
- `uv run lint-imports`: Contracts: 5 kept, 0 broken.
- `uv run pytest -v`: 94 passed (Python 3.12.16, pytest 9.2.0)
- A real `cva/main.py` added by hand fails `test_plt_002_no_python_module_directly_under_cva`; removed afterwards
- Estimate: F-JG-003
- Pull request: not opened yet
## Review         (added by /explain-diff when a human review is done)
