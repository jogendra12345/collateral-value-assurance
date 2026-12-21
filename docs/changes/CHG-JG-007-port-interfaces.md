# CHG-JG-007: Empty port interfaces (F1a-1b)          Status: Done
## Request        what was asked
F1a-1b Empty port interfaces (F-JG-002): the 11 ports named exactly as SPEC §8.2, one file each in backend/src/cva/ports/, standard-library imports only, no methods yet; test: each port is an interface with no implementation (ADR-0001, ENG-7). Propose typing.Protocol or abc.ABC with a one-line reason and record the choice in specs/platform/spec.md. SEC-46 is not in scope (moved to F2).
## Spec changes   IDs added / changed / removed
- Added: PLT-003 Port interfaces in specs/platform/spec.md (from CVA-SPEC.md §8.2 and ADR-0001).
- Decided in this change (PLT-003): ports are `typing.Protocol` classes, not `abc.ABC`. Adapters satisfy a port by shape without inheriting from it, mypy `--strict` checks them against it, and a Protocol cannot be instantiated.
- Decided in this change (PLT-003): one snake-case file per port; no methods until the first change that uses the port.
- Changed: PLT-002, so that PLT-002 and PLT-003 agree: feature modules are packages inside each layer **except `ports`**; `cva.ports` holds only the ports (PLT-003). Its "Decided in" note now reads "Decided in CHG-JG-006, with the `ports` exception in CHG-JG-007". `backend/src/cva/ports/README.md` updated to match.
- Changed: PLT-002 sentence "In this change the packages hold no ports and no business code" → "The packages hold no business code yet" (it contradicted PLT-003; found in review).
- Changed: PLT-003 wording: no other modules **or packages** in `cva.ports`.
- Changed after review (approved by the product owner):
  - PLT-003: port files import only from the standard library **for now**; what ports may import once they get methods is decided with Q-3, before F1a-2. The same note is added to Q-3 in docs/spec-questions.md.
  - PLT-003: `cva/ports/` holds only `README.md`, `__init__.py` and the 11 port files (any other file or folder fails, `__pycache__` aside), and `ports/__init__.py` holds only a docstring. Replaces the `.py`-only check.
  - Spec header: Related ADRs now lists every ADR the port docstrings cite (0004, 0005, 0009, 0013, 0014, 0015, 0016).
  - Docstrings: CollateralSystem is "read only in this version (write endpoints come later)"; ObjectStorage adds audit anchor files (D-19).
- Out of scope: SEC-46 (UTC timestamps through `Clock`), moved to F2 in docs/plan/build-order.md.
- CVA-SPEC.md: no change. No new dependencies (standard library only).
## Tasks          checklist, each ends with a passing test
- [x] 11 port modules in `backend/src/cva/ports/`, one `typing.Protocol` per file with a docstring citing its CVA-SPEC section or ADR; `ports/README.md` updated (PLT-003, PLT-002)
- [x] Tests in `backend/tests/test_platform_ports.py`: `test_plt_003_ports_folder_holds_only_the_readme_init_and_eleven_ports`, `test_plt_003_extra_file_or_folder_is_detected[*]`, `test_plt_003_ports_init_holds_only_a_docstring`, `test_plt_003_code_in_ports_init_is_detected[*]`, `test_plt_003_port_is_a_protocol_with_a_docstring[*]`, `test_plt_003_port_cannot_be_instantiated[*]`, `test_plt_003_port_has_no_public_members[*]` (methods and annotation-only attributes), `test_plt_003_port_file_imports_only_the_standard_library[*]`, `test_plt_003_non_standard_library_import_is_detected`
- [x] Edge cases checked by hand on the real `ports` folder, each failing exactly the expected test: extra package, extra module, `import pytest` in a port, a method, an annotation-only attribute; after the follow-ups also a stray `clock.pyi` in `cva/ports/` and an import added to `ports/__init__.py`
- [x] Reviewer: two real gaps fixed (annotation-only attributes were not caught; PLT-002 still said the packages hold no ports)
## Proof          tests run, pull request link
- `cd backend && uv sync --locked && uv lock --check && uv run pytest -v`: 70 passed (Python 3.12.16, pytest 9.2.0)
- Estimate: F-JG-002
- Pull request: not opened yet
## Review         (added by /explain-diff when a human review is done)
