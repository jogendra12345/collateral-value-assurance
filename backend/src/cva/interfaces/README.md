# `cva.interfaces`
Layer of the CVA backend (CVA-SPEC §8.2, ADR-0001).

**Contains:** HTTP routes, worker task entry points, command-line tools.

**Imports:** dependencies point inward only: interfaces → application → domain; adapters implement ports (§8.2). `interfaces` imports `cva.application`, `cva.ports` and `cva.domain`; libraries in `stack.md`. Only `cva.interfaces.platform.wiring` may import `cva.adapters`: it builds the simulated or production adapters from configuration at startup and passes them to the use cases (DP6). FastAPI and SQLAlchemy appear only here and in `cva.adapters`. (D-21, PLT-004; layer rules checked by import-linter, outside-library rules by the import check in `backend/tests/import_rules.py`).

Feature modules (M1–M6, ingestion, platform) are packages inside this layer, for example `cva/interfaces/benchmark/`, never directly under `cva`. Holds only `platform/wiring.py` (docstring only) so far (CHG-JG-008).
