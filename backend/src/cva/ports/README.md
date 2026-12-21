# `cva.ports`
Layer of the CVA backend (CVA-SPEC §8.2, ADR-0001).

**Contains:** Interfaces: MarketDataSource, CollateralSystem, ValuerRegistry, LLMProvider, ObjectStorage, JobQueue, IdentityProvider, AVScanner, KeyProvider, Clock, AuditSink.

**Imports:** dependencies point inward only: interfaces → application → domain; adapters implement ports (§8.2). `ports` imports `cva.domain`; standard library only. (D-21, PLT-004; layer rules checked by import-linter, outside-library rules by the import check in `backend/tests/import_rules.py`).

Holds only the CVA-SPEC §8.2 ports, one file each; no feature-module packages (PLT-003).
