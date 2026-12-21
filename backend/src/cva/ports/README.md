# `cva.ports`
Layer of the CVA backend (CVA-SPEC §8.2, ADR-0001).

**Contains:** Interfaces: MarketDataSource, CollateralSystem, ValuerRegistry, LLMProvider, ObjectStorage, JobQueue, IdentityProvider, AVScanner, KeyProvider, Clock, AuditSink.

**Imports:** dependencies point inward only: interfaces → application → domain; adapters implement ports (§8.2). The exact rule for each layer is set by the import-linter contracts in F1a-2 (ENG-7).

Feature modules (M1–M6, ingestion, platform) are packages inside this layer, for example `cva/ports/benchmark/`, never directly under `cva`. Empty in this version of the skeleton (CHG-JG-006).
