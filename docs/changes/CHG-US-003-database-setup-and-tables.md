# CHG-US-003: Database setup and all 27 tables (F2c-1, F2c-3a, F2c-3b)          Status: Approved
## Request        what was asked
Developer 2 (US), 23 Dec 2026: set up PostgreSQL, its roles and Alembic, and create all 26 tables of SPEC §9 and ADR-0014 in one change, because JG is not available. Estimate: off (branch). Branch `Dev_work_US-23/12/16`.
Asked for with it:
1. `ingestion_run_id` on `property`, `loan`, `borrower_group`, `valuation`, `valuer_firm` and `valuer` (FR-AD-6: every record is linked to its run).
2. `source_ref` on `valuation` (FR-AD-8: ingestion is idempotent on the source reference).
3. `csrf_token_hash` on `session` (ADR-0013 stores it there).
4. `created_by` and `updated_by` are foreign keys to `user`, null when a background job writes the row.
5. Left out: the borrower group's name, the loan's as-of date, and a place to store the audit verification result (F4).
6. The columns must fit the version 2 screens of the "Collateral Value Assurance — Wireframes" canvas (https://claude.ai/artifact/B3AhFFjBQXMM6kRyVSpV5i, read 23 Dec 2026). Added for them:
   - `user.username`: S1 signs in with it and S10 lists it (also ADR-0013 and F2d-1 in build-order.md).
   - `report.ref` and `report.size_bytes`: S3 and S4 show "R1" and "24 pages, 6.2 MB".
   - `finding.short_title`: S3 shows a short label such as "Value off by 6.25%" beside the full title.
   - `comparable.position`, `page_no`, `quote` and `citation_verified`: S4 shows "Comparable 1" and its page (D-25).
   - No column needed: percentages, percentiles, turnaround, recalculated values and concentration shares are computed. The last audit check on S10 can be read from its own `audit_log` entry, because every check is audited (ADR-0014).

Differences from docs/plan/build-order.md, to be agreed with JG: this change creates JG's tables; it creates `finding` and `valuation` before G0 agrees their shape; and it creates the tables before the features that use them. A later correction is a new migration.
## Spec changes   IDs added / changed / removed
- CVA-SPEC.md §9: the columns in points 1 to 3 and 6, and the `created_by` / `updated_by` rule.
- Added: specs/database/spec.md, DB-001 to DB-012.
- Changed (specs/platform/spec.md): PLT-001 dependencies; PLT-012 `/deploy/db`; PLT-016 three database secrets, each service gets only its own; PLT-017 `/readyz` checks the database; PLT-018 services `db` and `migrate`; PLT-020 `cva/db:local`; PLT-021 `NO_PROXY`; PLT-022 user, limits, writable paths and the one-off exception.
- docs/spec-questions.md: D-25 (citation columns on `comparable`) and D-26 (new table `valuer_scorecard`).
- Approved by US on 23 Dec 2026, with D-25 and D-26.
- After approval, from the reviewer agent, confirmed by US on 23 Dec 2026: DB-002 says that `cva_runtime` only reads `alembic_version`; CVA-SPEC.md §9 marks `market_rejected_row.reasons` and `audit_log.before` / `after` as structured (they were already `jsonb` in DB-008 and DB-010); DB-001 says that connections from inside the container need a password too.

New packages, all released at least 7 days ago: `sqlalchemy` 2.0.59 (MIT), `alembic` 1.20.1 (MIT), `psycopg[binary]` 3.3.10 (LGPL-3.0, used unmodified); development: `testcontainers` 4.15.0 (Apache-2.0).
## Table diagram
Every table also has `created_by` and `updated_by` → `user` (not drawn). `audit_anchor`, `audit_chain_head`, `job` and `llm_call` have no other links.
```mermaid
erDiagram
    municipality ||--o{ district : municipality_id
    district ||--o{ property : district_id
    property ||--o{ loan : property_id
    borrower_group ||--o{ loan : borrower_group_id
    property ||--o{ valuation : property_id
    valuer_firm ||--o{ valuer : firm_id
    valuer_firm |o--o{ valuation : valuer_firm_id
    valuer |o--o{ valuation : valuer_id
    valuer_firm ||--o| valuer_scorecard : valuer_firm_id

    data_source ||--o{ ingestion_run : data_source_id
    data_source ||--o{ market_transaction : data_source_id
    ingestion_run ||--o{ market_transaction : ingestion_run_id
    ingestion_run ||--o{ market_rejected_row : ingestion_run_id
    ingestion_run ||--o{ property : ingestion_run_id
    ingestion_run ||--o{ loan : ingestion_run_id
    ingestion_run ||--o{ borrower_group : ingestion_run_id
    ingestion_run |o--o{ valuation : ingestion_run_id
    ingestion_run ||--o{ valuer_firm : ingestion_run_id
    ingestion_run ||--o{ valuer : ingestion_run_id
    municipality ||--o{ market_transaction : municipality_id
    district ||--o{ market_transaction : district_id
    district ||--o{ district_index : district_id

    valuation |o--o| report : valuation_id
    report ||--o{ report_page : report_id
    report ||--o{ extracted_field : report_id
    report ||--o{ comparable : report_id
    report ||--o{ finding : report_id
    district |o--o{ comparable : district_id
    market_transaction |o--o{ comparable : matched_transaction_id

    user ||--o{ session : user_id
    user ||--o{ report : uploaded_by
    user |o--o{ finding : reviewed_by
    user |o--o{ config_version : changed_by
    user |o--o{ audit_log : actor_id
```
## Tasks          checklist, each ends with a passing test
- [x] `db` in Compose with its secrets, hardening and image scan (DB-001, PLT-012, PLT-016, PLT-018, PLT-020 to PLT-022)
- [x] The two roles (DB-002)
- [x] SQLAlchemy engine, Alembic and the `migrate` service; `/readyz` checks the database (DB-003, PLT-017)
- [x] Login and system tables (DB-005, DB-011)
- [x] Market data, place, valuer and portfolio tables (DB-006 to DB-008)
- [x] Report tables (DB-009)
- [x] Audit tables, grants and triggers (DB-010)
- [x] docs/plan/build-order.md, README and CHANGELOG
- [ ] JG reviews the ownership change and the shape of `finding` and `valuation` before merge
## Proof          tests run, pull request link
Run on 23 Dec 2026 on the developer's laptop, with Docker Desktop (engine 29.10.2):
- `uv run pytest tests/test_database_roles.py tests/test_database_tables.py`, on the real `cva/db` image: 359 passed.
- `uv run pytest -m container` on test_platform_stack.py and test_platform_hardening.py: 9 passed. test_platform_egress.py and test_platform_host_ports.py passed in the run before.
- `uv run pytest -m container tests/test_platform_image_scan.py` (Trivy on the five images, with `cva/db:local`): 2 passed.
- `ruff check`, `ruff format --check`, `mypy` and `lint-imports`: pass.
- Still open: the complete suite in one run. 16 tests need Node.js 26.15.0; the laptop has 24.19.0.

Found by the first run on Docker and fixed: on Windows `make secrets` ended each file with a carriage return, which PostgreSQL took as part of the password (PLT-016).

Agents: reviewer (8 points, all handled). Tester round 1: no bugs, questions Q-7 and Q-8. Code-reviewer round 1: three Important findings and Q-12. Questions Q-7 to Q-12 were approved by US on 23 Dec 2026 and built (D-27 to D-32); the readiness probe logs the error's type, and one index name was too long for PostgreSQL. Tester round 2: no bugs, question Q-13 (open). Code-reviewer round 2: PASS, no Important finding; from its nits, database errors now hide row values, and four are left for later (a time limit on the readiness query, comparing check names between models and database, `median_rate_sqm` > 0, splitting the long table test file).
## Review         (added by /explain-diff when a human review is done)
