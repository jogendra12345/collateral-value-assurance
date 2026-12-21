# `cva.application`
Layer of the CVA backend (CVA-SPEC §8.2, ADR-0001).

**Contains:** Use cases (UploadReport, RunChecks, RunBenchmark, IngestFeed …).

**Imports:** dependencies point inward only: interfaces → application → domain; adapters implement ports (§8.2). The exact rule for each layer is set by the import-linter contracts in F1a-2 (ENG-7).

Feature modules (M1–M6, ingestion, platform) are packages inside this layer, for example `cva/application/benchmark/`, never directly under `cva`. Empty in this version of the skeleton (CHG-JG-006).
