# `cva.application`
Layer of the CVA backend (CVA-SPEC §8.2, ADR-0001).

**Contains:** Use cases (UploadReport, RunChecks, RunBenchmark, IngestFeed …).

**Imports:** dependencies point inward only: interfaces → application → domain; adapters implement ports (§8.2). `application` imports `cva.domain` and `cva.ports`; standard library + Pydantic. (D-21, PLT-004; layer rules checked by import-linter, outside-library rules by the import check in `backend/tests/import_rules.py`).

Feature modules (M1–M6, ingestion, platform) are packages inside this layer, for example `cva/application/benchmark/`, never directly under `cva`. Empty in this version of the skeleton (CHG-JG-006).
