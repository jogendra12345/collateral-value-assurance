# Database: PostgreSQL, roles, migrations and tables
Source: CVA-SPEC.md §8.3, §8.4, §9, FR-9-9, FR-AD-6, FR-AD-8, SEC-20, SEC-21, SEC-28, SEC-29, SEC-82, TST-4, TST-12; DB-001 to DB-012
Related ADRs: ADR-0002 (SQLAlchemy 2, Alembic), ADR-0003 (PostgreSQL 16, types, roles), ADR-0013 (sessions), ADR-0014 (audit chain), ADR-0017 (Testcontainers), ADR-0018 (Compose)
Design rules: docs/standards/database.md (WF-005). Compose, secrets, hardening and scans: specs/platform/spec.md (PLT-012, PLT-016 to PLT-018, PLT-020 to PLT-022).

## DB-001 PostgreSQL service
The stack SHALL run PostgreSQL 16 as the service `db`, reachable only on the `internal` network (§8.3, SEC-29, ADR-0003; F2c-1).
- **Image:** `cva/db:local`, built from `deploy/db/Dockerfile` on the Docker Official Image `postgres:16.16-trixie`, pinned by digest, with `gosu` removed (the container starts as user 999, so nothing needs it). It must pass the PLT-020 gate; if it does not, stop and ask.
- **Data** is in the named volume `db_data`. `make down` keeps it.
- **Passwords** are the PLT-016 secret files `db_admin_password`, `db_migration_password` and `db_runtime_password`. Every connection uses `scram-sha-256`, also from inside the container.
### Scenario: not reachable from the host
- GIVEN the stack is up
- WHEN a program on the host connects to port 5432
- THEN nothing answers

## DB-002 Separate database roles
Migrations and the application SHALL use different roles, and neither SHALL be a superuser (SEC-82, ADR-0003; F2c-3b).
- `cva_migration` owns the schema and is used only by Alembic. `cva_runtime` has `SELECT`, `INSERT`, `UPDATE` and `DELETE` on tables and no DDL; DB-010 narrows it for the audit tables, and on Alembic's own `alembic_version` it has only `SELECT`.
- An init script creates both when the volume is first created. The image's own superuser is used only by that script, and no service of ours receives its password.
- `PUBLIC` has no rights on the database or the schema.
### Scenario: runtime role tries DDL
- WHEN `cva_runtime` runs `CREATE`, `ALTER`, `DROP` or `TRUNCATE`
- THEN PostgreSQL refuses it

## DB-003 Migrations
Alembic migrations in `backend/migrations/` SHALL be the only way the structure changes (§8.4, TST-12; F2c-3a).
- The one-off Compose service `migrate` runs `alembic upgrade head` as `cva_migration`; `api` starts only after it succeeds.
- There is exactly one Alembic head. Upgrade from empty, downgrade to empty and upgrade again all work.
- The SQLAlchemy models in `cva.adapters` and the migrated database do not differ (Alembic's autogenerate finds nothing).
- The migrations insert no business data. The only row they insert is the `audit_chain_head` row (DB-010).

## DB-004 Rules for every table
- **Common columns** on all 27 tables: `id` uuid primary key; `created_at` and `updated_at` timestamptz, not null, UTC; `created_by` and `updated_by` uuid, null, foreign keys to `user`. They are null when a background job, an install step or a request with no logged-in user writes the row.
- **`version`** integer, not null, starts at 1 (optimistic locking, FR-9-9), on the tables marked **[v]** below.
- **Not marked [v]:** `config_version`, whose own `version` is the configuration's version number; and tables that hold sessions, feed rows, system records or append-only records.
- **Types:** *money* and rates per sqm are `numeric(18,2)` in QAR; *area* is `numeric(14,2)` in sqm; *exact* is `numeric` with no fixed scale; structured columns are `jsonb`. No floating point. Every money, area and rate column, and `area_source_value`, refuses `NaN` (D-27).
- **Foreign keys** are all `ON DELETE RESTRICT`, and each has an index unless it is the first column of another index.
- **Null:** columns below are not null unless marked *null*.
- **Fixed lists** below are check constraints. A status or type whose values CVA-SPEC.md does not list has no check yet (marked *open list*); the feature that defines the values adds it.
- **Shared lists:** *property type* = `vacant_land`, `residence`, `residential_building`, `residential_unit`, `commercial_admin_building`, `commercial_shop`, `service_building`. *Area basis* = `plot`, `bua`, `unit`.

## DB-005 Login tables
| Table | Columns | Rules |
|---|---|---|
| `user` **[v]** | username text; email text; name text; role text; password_hash text; mfa_secret bytea *null*; status text *open list*; failed_logins integer; locked_until timestamptz *null*; last_login_at timestamptz *null* | username and email each unique, ignoring case; role in the five of §4; failed_logins ≥ 0 |
| `session` | user_id → `user`; token_hash text; csrf_token_hash text; last_seen_at timestamptz; expires_at timestamptz; ip inet *null*; user_agent text *null* | token_hash unique. `created_at` is the common column |

## DB-006 Place and valuer tables
| Table | Columns | Rules |
|---|---|---|
| `municipality` **[v]** | name text | name unique |
| `district` **[v]** | name text; municipality_id → `municipality` | (municipality_id, name) unique |
| `valuer_firm` **[v]** | code text; name text; on_panel boolean; panel_expiry_date date; rics_regulated boolean; source_ref text; ingestion_run_id → `ingestion_run` | code unique; source_ref unique |
| `valuer` **[v]** | firm_id → `valuer_firm`; name text; registration_no text; registration_expiry date; ingestion_run_id → `ingestion_run` | registration_no unique |

## DB-007 Portfolio tables
| Table | Columns | Rules |
|---|---|---|
| `borrower_group` **[v]** | ref text; source_ref text; ingestion_run_id → `ingestion_run` | ref unique; source_ref unique |
| `property` **[v]** | ref text; source_ref text; district_id → `district`; property_type text; plot_area_sqm area *null*; bua_sqm area *null*; unit_area_sqm area *null*; plot_no text *null*; pin text *null*; ingestion_run_id → `ingestion_run` | ref unique; source_ref unique; property type list; areas > 0; index on pin and on plot_no (FR-1-10) |
| `loan` **[v]** | ref text; source_ref text; borrower_ref text; borrower_group_id → `borrower_group`; borrower_category text; purpose text; origination_value money; property_id → `property`; outstanding_amount money; start_date date; ingestion_run_id → `ingestion_run` | ref unique; source_ref unique; borrower_category and purpose lists of §9; amounts ≥ 0 |
| `valuation` **[v]** | property_id → `property`; valuer_firm_id → `valuer_firm` *null*; valuer_id → `valuer` *null*; instruction_date, inspection_date, valuation_date, report_date date *null*; approach text *null*; method text *null*; market_value money *null*; adopted_rate_sqm money *null*; rate_basis text *null*; restricted_marketing_value money *null*; restricted_marketing_period_days integer *null*; reinstatement_value money *null*; is_second_valuation boolean; status text; origin text; historic_defect_count integer *null*; source_ref text *null*; ingestion_run_id → `ingestion_run` *null* | see below |

Rules for `valuation`:
- status in `current`, `superseded`, `second`, `uploaded`; origin in `collateral_system`, `uploaded_report`; approach in `market`, `income`, `cost`, `other`; method in the list of §3; rate_basis is an area basis.
- status is `uploaded` exactly when origin is `uploaded_report`.
- A `collateral_system` row has source_ref, ingestion_run_id, valuer_firm_id, valuation_date and market_value. An `uploaded_report` row has no source_ref and no ingestion_run_id, and its other values may be null, because a report may not state them (FR-1-9).
- On a `collateral_system` row: adopted_rate_sqm has a rate_basis (D-30); market_value and adopted_rate_sqm are > 0, and restricted_marketing_value, restricted_marketing_period_days, reinstatement_value and historic_defect_count are ≥ 0 (D-31). An `uploaded_report` row keeps what the report says; a rate with no basis is never compared.
- A row with status `second` has is_second_valuation true (D-32).
- source_ref unique (FR-AD-8). At most one `current` valuation per property (§12.10).

## DB-008 Market data tables
| Table | Columns | Rules |
|---|---|---|
| `data_source` **[v]** | name text; adapter text; schedule text *null*; last_success_at timestamptz *null*; last_error text *null*; record_count integer | name unique, in `moj_weekly`, `collateral_system`, `valuer_registry`; adapter in `simulated`, `prod`; record_count ≥ 0 |
| `ingestion_run` | data_source_id → `data_source`; started_at timestamptz; finished_at timestamptz *null*; status text *open list*; received, loaded, rejected integer; dq_report jsonb *null*; source_document_key text *null*; source_sha256 text *null* | counts ≥ 0 |
| `market_transaction` | data_source_id → `data_source`; source_reference text; transaction_ref text; parcel_ref text; municipality_id → `municipality`; district_id → `district`; source_property_label text; source_planning_label text *null*; property_type text; area_source_value exact; area_source_unit text; area_basis text; area_sqm area; value_qar money; shares_sold integer *null*; shares_total integer *null*; share_area_sqm area *null*; share_value_qar money *null*; is_partial_share boolean; rate_sqm money; period_start date; period_end date; transaction_date date *null*; ingestion_run_id → `ingestion_run` | (data_source_id, source_reference) unique; property type and area basis lists; area_source_value, area, value and rate > 0 (D-29); period_start ≤ period_end; is_partial_share is true exactly when shares_sold < shares_total, and false when they are null; shares_sold, shares_total, share_area_sqm and share_value_qar are all present or all null, and when present shares_sold is > 0 and ≤ shares_total and the share area and value are > 0 (D-28); index (district_id, property_type, area_basis, period_end) (§8.4); index on transaction_ref (FR-4-6) |
| `market_rejected_row` | ingestion_run_id → `ingestion_run`; raw jsonb; reasons jsonb | |
| `district_index` | district_id → `district`; property_type text; area_basis text; quarter date; median_rate_sqm money; index_value exact; n integer; method text *open list*; confidence text | (district_id, property_type, area_basis, quarter) unique; quarter is the first day of a quarter; confidence in `high`, `medium`, `low`; n ≥ 0 |
| `valuer_scorecard` | valuer_firm_id → `valuer_firm`; refreshed_at timestamptz; volume integer; value_share_pct exact; deviation_count integer; mean_deviation_pct, deviation_ci_lower_pct, deviation_ci_upper_pct, over_10_pct exact *null*; mean_second_valuation_variance_pct exact *null*; historic_defect_count integer; median_turnaround_days exact *null*; over_sla_pct exact *null*; rotation_count integer; is_flagged boolean | valuer_firm_id unique; counts ≥ 0; lower bound ≤ upper bound. A measure is null when the firm has no valuation to compute it from. Red findings per uploaded report and the panel status are read from their own tables (D-26) |

## DB-009 Report tables
| Table | Columns | Rules |
|---|---|---|
| `report` **[v]** | ref text; valuation_id → `valuation` *null*; object_key text; sha256 text; original_filename_sanitised text; size_bytes bigint; page_count integer *null*; av_status text *open list*; processing_status text *open list*; pipeline_version text *null*; uploaded_by → `user` | ref unique; size_bytes > 0; object_key unique; valuation_id unique (null when no property matched, FR-1-10) |
| `report_page` | report_id → `report`; page_no integer; text text; is_ocr boolean; image_object_key text; words jsonb | (report_id, page_no) unique; page_no ≥ 1 |
| `extracted_field` | report_id → `report`; field_key text; value_raw text *null*; value_normalised jsonb *null*; page_no integer *null*; quote text *null*; citation_verified boolean; status text | (report_id, field_key) unique; status in `found`, `not_found`; a `found` row has page_no and quote |
| `comparable` **[v]** | report_id → `report`; position integer; page_no integer *null*; quote text *null*; citation_verified boolean; source_reference text *null*; district_id → `district` *null*; property_type text *null*; date date *null*; area_sqm area *null*; area_basis text *null*; price money *null*; rate_sqm money *null*; adjustments jsonb *null*; adjusted_rate_sqm money *null*; matched_transaction_id → `market_transaction` *null*; match_status text *null*, *open list* | (report_id, position) unique; position ≥ 1; a row with citation_verified true has page_no and quote; property type and area basis lists. Values are null when the report does not state them. Citation columns: D-25 |
| `finding` **[v]** | report_id → `report`; rule_id text; ruleset_version text; severity text; title text; short_title text; explanation text; page_no integer *null*; quote text *null*; evidence jsonb *null*; reviewer_status text; reviewer_reason text *null*; reviewed_by → `user` *null*; reviewed_at timestamptz *null* | severity in `red`, `amber`, `info`; reviewer_status is `open`. evidence holds the figures, the further page citations and the notes shown with the finding. page_no and quote are null when the finding is about something absent from the report |

## DB-010 Audit tables
| Table | Columns | Rules |
|---|---|---|
| `audit_log` | seq bigint; category text; actor_id → `user` *null*; action text; entity text *null*; entity_id text *null*; before jsonb *null*; after jsonb *null*; ip inet *null*; request_id text *null*; occurred_at timestamptz; prev_hash text; row_hash text | seq unique, ≥ 1; category in `change`, `security`, `access`; hashes are 64 lowercase hex characters; actor_id is null for a system action or an unknown login |
| `audit_anchor` | seq_upto bigint; head_hash text; written_at timestamptz; export_object_key text | hash format as above |
| `audit_chain_head` | head_seq bigint; head_hash text | exactly one row; the migration inserts it with head_seq 0 and 64 zeros (ADR-0014) |

- `audit_log` and `audit_anchor` SHALL be append-only: `cva_runtime` has only `SELECT` and `INSERT`, and triggers reject `UPDATE`, `DELETE` and `TRUNCATE` for every role (SEC-20, ADR-0014).
- `cva_runtime` has only `SELECT` and `UPDATE` on `audit_chain_head`.
- Writing the chain, anchoring and verification are F4, not this change.
### Scenario: audit row changed
- WHEN any role runs `UPDATE`, `DELETE` or `TRUNCATE` on `audit_log` or `audit_anchor`
- THEN PostgreSQL refuses it

## DB-011 System tables
| Table | Columns | Rules |
|---|---|---|
| `job` | type text *open list*; idempotency_key text; entity_id uuid *null*; status text *open list*; attempts integer; progress_pct integer; error text *null*; dead_lettered boolean | idempotency_key unique (ADR-0004); progress_pct 0 to 100; attempts ≥ 0 |
| `config_version` | name text; version integer; content jsonb; changed_by → `user` *null*; reason text; active boolean | (name, version) unique; at most one active row per name; changed_by is null for install defaults |
| `llm_call` | prompt_id text; prompt_version integer; input_hash text; provider text; model text; latency_ms integer; tokens_in integer *null*; tokens_out integer *null*; response jsonb *null* | counts ≥ 0 |

`job.entity_id` and `audit_log.entity_id` are not foreign keys: they name records of different kinds.

## DB-012 Tests
The tests SHALL run against a real PostgreSQL 16 in a container (TST-4, TST-12, ADR-0017) and carry the `container` marker (PLT-018).
- Exactly the 27 tables above exist, and each column's type and null rule, foreign key, unique rule, check and index is as above.
- Each check, unique rule and trigger is proved by a write that is refused.
- `cva_runtime` can read and write ordinary tables, and is refused DDL and the audit writes in DB-010.
- Migrations: upgrade, downgrade, upgrade; one head; no difference from the models.

## Change log
- CHG-US-003 2026-12-23: created; DB-001 to DB-012
