# Platform: backend project and layers
Source: CVA-SPEC.md §8.1, §8.2, ENG-4, ENG-7 (layer check itself comes in a later change); PLT-001 to PLT-002
Related ADRs: ADR-0001 (architecture style), ADR-0002 (backend language and framework), ADR-0007 (deployment and repository layout)

## PLT-001 Backend project
The backend SHALL be one Python project in `backend/`, defined by `backend/pyproject.toml`, pinned to Python 3.12, with its dependencies locked in a committed `backend/uv.lock` (ADR-0002, ADR-0007, stack.md).
- `requires-python` allows Python 3.12 only, and `backend/.python-version` names 3.12.
- The package is `cva`, in `backend/src/cva/`; tests live in `backend/tests/`.
- The project has no runtime dependencies yet. The only development dependency is pytest (stack.md, ADR-0017).
### Scenario: normal case
- GIVEN a clean checkout and `uv` installed
- WHEN a developer runs `uv sync --locked` and then `uv run pytest` in `backend/`
- THEN the environment is built from `uv.lock` on Python 3.12, and the tests pass
### Scenario: lock file out of date
- GIVEN `pyproject.toml` was changed without updating `uv.lock`
- WHEN a developer runs `uv lock --check` or `uv sync --locked`
- THEN the command fails
### Scenario: wrong Python version
- WHEN the tests run on any Python other than 3.12
- THEN the PLT-001 test fails

## PLT-002 Layer packages
The `cva` package SHALL contain exactly the five layer packages of CVA-SPEC §8.2: `domain`, `application`, `ports`, `adapters` and `interfaces`. Each one is importable and has a `README.md` that states what the layer contains and which layers it may import (dependencies point inward only, §8.2). Feature modules (M1–M6, ingestion, platform) are packages inside each layer, for example `cva/domain/benchmark/`, never directly under `cva`. Decided in CHG-JG-006; it follows from the ADR-0007 layout, where the five layers sit directly under `cva`. In this change the packages hold no ports and no business code.
### Scenario: normal case
- WHEN the tests import `cva.domain`, `cva.application`, `cva.ports`, `cva.adapters` and `cva.interfaces`
- THEN every import succeeds
### Scenario: missing or extra layer
- GIVEN a layer package is missing, a package (folder) that is not one of the five is added directly under `cva`, or a layer has no `README.md`
- WHEN the tests run
- THEN the PLT-002 test fails

## Change log
- CHG-JG-006 2026-12-21: created; PLT-001 backend project, PLT-002 layer packages (F1a-1a)
