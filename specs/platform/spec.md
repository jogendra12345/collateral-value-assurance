# Platform: backend project and layers
Source: CVA-SPEC.md §8.1, §8.2, ENG-4, ENG-7 (layer check itself comes in a later change); PLT-001 to PLT-003
Related ADRs: ADR-0001 (architecture style), ADR-0002 (backend language and framework), ADR-0007 (deployment and repository layout), ADR-0004 (job queue and scheduler), ADR-0005 (object storage), ADR-0009 (LLM abstraction and replay), ADR-0013 (authentication and sessions), ADR-0014 (audit chain and anchoring), ADR-0015 (encryption and keys), ADR-0016 (antivirus scanner)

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
The `cva` package SHALL contain exactly the five layer packages of CVA-SPEC §8.2: `domain`, `application`, `ports`, `adapters` and `interfaces`. Each one is importable and has a `README.md` that states what the layer contains and which layers it may import (dependencies point inward only, §8.2). Feature modules (M1–M6, ingestion, platform) are packages inside each layer except `ports`, for example `cva/domain/benchmark/`, never directly under `cva`. `cva.ports` holds only the ports (PLT-003). Decided in CHG-JG-006, with the `ports` exception in CHG-JG-007; it follows from the ADR-0007 layout, where the five layers sit directly under `cva`. The packages hold no business code yet.
### Scenario: normal case
- WHEN the tests import `cva.domain`, `cva.application`, `cva.ports`, `cva.adapters` and `cva.interfaces`
- THEN every import succeeds
### Scenario: missing or extra layer
- GIVEN a layer package is missing, a package (folder) that is not one of the five is added directly under `cva`, or a layer has no `README.md`
- WHEN the tests run
- THEN the PLT-002 test fails

## PLT-003 Port interfaces
The `cva.ports` package SHALL hold one interface for each port named in CVA-SPEC §8.2, with exactly these names: `MarketDataSource`, `CollateralSystem`, `ValuerRegistry`, `LLMProvider`, `ObjectStorage`, `JobQueue`, `IdentityProvider`, `AVScanner`, `KeyProvider`, `Clock`, `AuditSink` (ADR-0001).
- One file per port in `backend/src/cva/ports/`, named after the port in snake case (for example `market_data_source.py`, `llm_provider.py`, `av_scanner.py`). `cva/ports/` holds only `README.md`, `__init__.py` and the 11 port files; any other file or folder is not allowed (`__pycache__` aside). `ports/__init__.py` holds only a docstring.
- Each port is a `typing.Protocol` class with a docstring. Reason: adapters satisfy a port by shape, so `simulated_*` and `prod_*` adapters need not inherit from it, and mypy `--strict` (F1b) checks them against it; a Protocol also cannot be instantiated. Decided in CHG-JG-007.
- Port files import only from the Python standard library for now. What ports may import once they get methods (for example `cva.domain` types) is decided with Q-3, before F1a-2.
- No methods or attributes yet. Each port gets its methods in the first change that uses it. SEC-46 (UTC timestamps through `Clock`) comes with F2.
### Scenario: normal case
- WHEN the tests import each of the 11 port modules
- THEN each module defines its port as a class that subclasses `typing.Protocol` directly and has a docstring
### Scenario: no implementation
- WHEN a test tries to instantiate a port, or lists its public members
- THEN instantiation raises `TypeError`, and the port has no public members
### Scenario: wrong set of ports or imports
- GIVEN a port is missing or misnamed, an extra file or folder is added to `cva/ports/`, `ports/__init__.py` holds more than a docstring, or a port file imports something outside the standard library
- WHEN the tests run
- THEN a PLT-003 test fails

## Change log
- CHG-JG-006 2026-12-21: created; PLT-001 backend project, PLT-002 layer packages (F1a-1a)
- CHG-JG-007 2026-12-21: added PLT-003 port interfaces (F1a-1b); PLT-002: no feature-module packages in `ports`, and "no ports" removed now that `cva.ports` holds them
