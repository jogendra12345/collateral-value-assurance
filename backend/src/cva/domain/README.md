# `cva.domain`
Layer of the CVA backend (CVA-SPEC §8.2, ADR-0001).

**Contains:** Pure code: entities, value objects, recalculation, benchmark statistics, district index, rules engine, governance checks, scoring. **No I/O, no framework imports** (§8.2).

**Imports:** dependencies point inward only: interfaces → application → domain; adapters implement ports (§8.2). `domain` imports nothing from `cva` outside `cva.domain`; standard library only. (D-21, PLT-004; layer rules checked by import-linter, outside-library rules by the import check in `backend/tests/import_rules.py`).

Feature modules (M1–M6, ingestion, platform) are packages inside this layer, for example `cva/domain/benchmark/`, never directly under `cva`. Empty in this version of the skeleton (CHG-JG-006).
