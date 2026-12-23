# `cva.adapters`
Layer of the CVA backend (CVA-SPEC §8.2, ADR-0001).

**Contains:** `simulated_*` and `prod_*` implementations, repositories, storage, queue …

**Imports:** dependencies point inward only: interfaces → application → domain; adapters implement ports (§8.2). `adapters` imports `cva.ports` and `cva.domain`; libraries in `stack.md`. FastAPI and SQLAlchemy appear only here and in `cva.interfaces`. (D-21, PLT-004; layer rules checked by import-linter, outside-library rules by the import check in `backend/tests/import_rules.py`).

Feature modules (M1–M6, ingestion, platform) are packages inside this layer, for example `cva/adapters/benchmark/`, never directly under `cva`. Built so far: `database/`, the PostgreSQL engine and the 27 table models (specs/database/spec.md, CHG-US-003).
