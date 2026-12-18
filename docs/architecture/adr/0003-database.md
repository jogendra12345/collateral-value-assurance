# ADR-0003: Database
Status: Accepted        Date: 2026-12-18
## Context
CVA-SPEC.md §8.5 requires the database to be decided by ADR. The database must:
- be transactional
- store money and areas as exact decimals (§9, D-9)
- support structured JSON columns (for example `finding.evidence`, `ingestion_run.dq_report`, `config_version.content`, `comparable.adjustments`)
- have separate migration and runtime roles (SEC-82)
- have an append-only audit role (SEC-20)
- support optimistic locking (FR-9-9)

Other requirements that shape the choice:
- audit inserts are serialised for the hash chain (SEC-21), and the chain stays consistent under parallel writes (TST-23)
- versioned migrations, expand → migrate → contract, tested from empty and from the previous release (§8.4, TST-12)
- integration tests against a real database (TST-4)
- `market_transaction` is indexed on (district_id, property_type, area_basis, period_end) (§8.4)
- initial ingestion of about 25k rows in ≤ 2 min (NFR-4)
- clean install + first ingestion in ≤ 10 min and snapshot reset in ≤ 60 s on one demo laptop (NFR-7)
- read replicas are [P]

ADR-0001 gives one shared database for the modular monolith; ADR-0002 gives Python 3.12 with SQLAlchemy 2 and Alembic.

Project constraint (from the product owner, not CVA-SPEC.md): all demo technology must be free to use (open source or free tier).
## Options
1. **PostgreSQL 16** (stack default). Money as `numeric(18,2)`, areas as `numeric(14,2)`, structured columns as JSONB.
   - Pros:
     - `numeric` is an exact decimal and maps to Python `Decimal` (D-9).
     - JSONB can be indexed and queried.
     - DDL is transactional, so migrations roll back cleanly (TST-12).
     - Role model supports a DDL migration role, a DML runtime role and `REVOKE UPDATE, DELETE, TRUNCATE` on `audit_log` (SEC-20, SEC-82).
     - Advisory transaction locks or `FOR UPDATE` on the chain head serialise audit inserts (SEC-21, TST-23).
     - `COPY` loads in bulk fast (NFR-4).
     - Works with Testcontainers (TST-4).
     - Small container; fast snapshot and restore (NFR-7).
     - Streaming replicas cover [P].
     - Free under the PostgreSQL License (permissive).
   - Cons:
     - Some GCC banks allow only SQL Server or Oracle.
     - JSONB, advisory locks and the role/grant scripts are Postgres-specific.
2. **Microsoft SQL Server 2022.**
   - Pros: common in GCC banks; `DECIMAL(18,2)` is exact; mature role model with `DENY`; Linux containers.
   - Cons:
     - Not free for production: Express is capped, Developer edition may not be used in production, and Standard or Enterprise needs licences. This fails the free-technology constraint.
     - JSON is stored as text with functions, not a native indexed type.
     - Heavy container, a risk to NFR-7.
     - Driver friction in CI.
3. **MySQL 8.0 / MariaDB.**
   - Pros: free; `DECIMAL` is exact; native JSON type; lightweight container.
   - Cons:
     - DDL is not transactional, so a failed migration leaves a half-changed schema (weakens TST-12 and expand/contract).
     - JSON indexing only through generated columns.
     - Serialising the audit chain needs table locks.
     - Less common in banks.
## Decision
Option 1: PostgreSQL 16.

The deciding reason is the product owner's constraint that all demo technology must be free to use (open source or free tier). PostgreSQL is free under a permissive licence, and it meets every CVA-SPEC.md §8.5 database constraint. SQL Server fails the free constraint for production use; MySQL/MariaDB weakens migration safety (TST-12).

Recorded rules:
- **Money:** exact decimal, 2 places, QAR (`numeric(18,2)`), never floating point, in the database or in code (D-9, §9).
- **Areas:** exact decimal, 2 places, sqm (`numeric(14,2)`), always stored with an explicit area basis (§9).
- **Structured columns:** JSONB.
- **Roles:** a separate migration role (DDL, used only by Alembic) and runtime role (DML only). No application superuser (SEC-82).
- **Audit log:** append-only for the runtime role. It may only INSERT and SELECT on `audit_log`, with UPDATE, DELETE and TRUNCATE revoked (SEC-20). Inserts into the chain are serialised (SEC-21).
- **Optimistic locking:** an integer `version` column on every mutable business table (FR-9-9), using SQLAlchemy's version column.
## Consequences
- Easier:
  - Exact money and area arithmetic end to end (`numeric` ↔ `Decimal`).
  - Transactional, testable migrations (TST-12).
  - Database-enforced audit append-only (SEC-20).
  - Fast bulk ingestion (NFR-4) and fast snapshot/reset on one laptop (NFR-7).
  - Real-database integration tests with Testcontainers (TST-4).
  - No licence cost for the demo.
- Harder:
  - Role and grant scripts, the audit-chain lock and JSONB queries are PostgreSQL-specific, and must be kept inside adapters and migrations, never in domain or application code.
  - Floating-point types must be blocked in models and in review.
- Pilot item (§7): a bank may only allow SQL Server or Oracle. The ports/adapters design (ADR-0001) keeps such a switch contained: repositories are adapters behind ports, so domain and application code do not change. The repository adapters, migrations, role/grant scripts and the audit-chain locking would have to be rewritten and re-tested for the target database.
- Read replicas, HA and volume encryption are [P] or infrastructure items and are not claimed now (SEC-25 notes volume encryption as infrastructure).
## Affects
§8.4, §8.5, §9; D-9; SEC-20, SEC-21, SEC-82; FR-9-9; TST-4, TST-12, TST-23; NFR-4, NFR-7. Related: ADR-0001, ADR-0002. Specs: no module specs exist yet (specs/ is empty); every future specs/<module>/spec.md with persistence (M1–M6, ingestion, platform/audit) follows these money, area, role and audit rules. Also docs/standards/stack.md (database entry and the money rule, per SPEC §21 step 1).
