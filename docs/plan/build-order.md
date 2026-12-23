# Build order

The order in which this version (CVA-SPEC v1.0, Demo 1) is built. **This is a plan, not a requirement:** what to build is defined in CVA-SPEC.md (§21 lists the phases and slices). This file can be updated at any time without `/change`.

Every item goes through: `/change` → build and tests → tester and code-reviewer agents → review → merge. `/estimate` and `/record-actual` are paused (below).

**Estimates paused** from F1f-1g-2 to the end of F1 (decided 21 Dec 2026; change records write `Estimate: paused (F1)`), and again from F2 on (decided 23 Dec 2026; CLAUDE.md: estimation off on this branch; change records write `Estimate: off (branch)`).

**Rest of F1 in 5 pull requests** (decided 21 Dec 2026): PR 1: F1f-1f + F1f-2; PR 2: F1f-1c + F1f-1d + F1f-1e; PR 3: F1d; PR 4: F1e-4c + F1e-1 + F1e-3; PR 5: F1e-2 + F1e-4a + F1e-4b. Each pull request has one change record and is still built in the order below.

Current team: two developers in two parallel tracks (decided 23 Dec 2026): JG as Developer 1 and Dev 2 as Developer 2 (CVA-SPEC §21). The order each one builds in is under **Two tracks**; who owns which table is under **Shared database**.

---

## Two tracks

Decided 23 Dec 2026.

**Track JG (Developer 1), in order:**
1. F2
2. G0, together with Dev 2
3. F3
4. F4a
5. F4b
6. F6
7. F5
8. G1
9. G2
10. A1 to A10

**Track Dev 2 (Developer 2), in order:**
1. G3
2. G4
3. F7
4. G0, together with JG
5. B1 to B4: the calculations on sample data
6. G5
7. G6
8. B1 to B4 finished on real data
9. B6
10. B7
11. B8
12. B5
13. B9

**Together, last:** Step 12.

**Shared pieces:**
- F2c-2 (Redis) is in F2 PR 3. If Dev 2 needs it for F7 before then, Dev 2 builds it as its own small pull request.
- G0 is done after F2, or earlier if Dev 2 finishes G3, G4 and F7 first. G0 must be merged before G5 or any B slice. `finding` and `valuation` already exist (CHG-US-003); G0 may still change them, through a new migration.

**Waits:**

| Item | Waits for |
|---|---|
| F7 | F2c-2 (Redis) |
| G5 | F6 and F7; built against the `AuditSink` port after F2 PR 1, finished only after F4a |
| F2e-4 | F2c-2 (Redis) |
| A1 | F7 |
| F4b | F7 |
| G1 | G3 |
| A4 | G5 |
| B items on real extraction output | A3 to A5 |
| B5, B9 | the F2h frontend base |

G5 is finished only after F4a because every state change has an audit entry in the same transaction (SEC-22, ADR-0014), and ingestion changes state. F4a has no wait on F7.

---

## Shared database

- Each developer runs their own local PostgreSQL. The structure is shared only through Alembic migrations in git; the data comes from seed 7319 through ingestion.
- **JG owns:** `user`, `session`, `audit_log`, `audit_anchor`, `audit_chain_head`, `report`, `report_page`, `extracted_field`, `comparable`, `finding`, `llm_call`.
- **Dev 2 owns:** `municipality`, `district`, `valuer_firm`, `valuer`, `borrower_group`, `property`, `loan`, `valuation`, `data_source`, `ingestion_run`, `market_transaction`, `market_rejected_row`, `district_index`, `job`, `config_version`.
- `finding` and `valuation` are written by both; their shape is agreed in G0.
- CHG-US-003 (23 Dec 2026): Dev 2 creates all 27 tables in one change, while JG is not available, including JG's tables, `audit_chain_head` and the new `valuer_scorecard` (Dev 2 owns it). It replaces, for creating the tables only, the order above (G0, G5, the report tables piece) and the table parts of later items. Ownership does not change: JG reviews their tables and the shape of `finding` and `valuation` before the merge, and G0 still agrees that shape; a correction is a new migration.
- Only the owner changes a table. No manual changes to any database. Never edit a merged migration. Pull `main` before creating a migration.
- There is always exactly one Alembic head (checked by the F2c-3a test).

---

## Items by step

Rule: data first, then the engine, then the screens. Never build something before its input exists. The steps group the items; each track's order is under **Two tracks**.

### Step 1 — Foundation (SPEC §21 phase 2)

- [x] **F1 Scaffold**, split for `/estimate`:
  - [x] F1a-1a Backend project and layer packages: `backend/pyproject.toml` (Python 3.12 pinned, `uv.lock` committed), `backend/src/cva/{domain,application,ports,adapters,interfaces}` with a README each, `backend/tests/`; test: every layer package imports (ADR-0007, stack.md)
  - [x] F1a-1b Empty port interfaces: the 11 ports named exactly as SPEC §8.2, one file each, standard-library imports only, no methods yet; test: each port is an interface with no implementation. `/estimate` after F1a-1a is merged
  - [x] F1a-2a Layer contracts within `cva`: `import-linter` development dependency with the contracts between `cva` layers, including the `cva.interfaces.platform.wiring` exception; test: the current tree passes and a forbidden `cva` import in each layer is caught (ENG-7, D-21)
  - [x] F1a-2b Outside-library rules: standard library only for `domain` and `ports`, standard library + Pydantic for `application`, FastAPI and SQLAlchemy only in `adapters` and `interfaces`; test: a forbidden outside import in each layer is caught (D-21); change the PLT-003 port import check so ports may import cva.domain (D-21), and update PLT-003's 'standard library only for now' sentence to match. `/estimate` after F1a-2a is merged
  - [x] F1b-1 Ruff lint, format and complexity ≤ 10: ruff pinned, rules E, W, F, I, B, UP, C90 (max-complexity 10) and ruff format on `backend/src` and `backend/tests`; existing code formatted and fixed with no behaviour change; test: the current tree passes, complexity 11 is caught and 10 passes (ENG-3, ADR-0017)
  - [x] F1b-2 mypy `--strict` on `cva.domain`, `cva.application` and `cva.ports`; test: a type error in each strict layer is caught (ENG-1, ADR-0017). `/estimate` after F1b-1 is merged
  - [x] F1c-1 pre-commit with the four backend hooks: pre-commit as a backend development dependency and a repo-root `.pre-commit-config.yaml` running `uv run` ruff check, ruff format --check, mypy and lint-imports in `backend/`; test: a lint error and a type error are each blocked and a clean commit passes (ENG-11, ADR-0017)
  - [x] F1c-2 gitleaks secret scan in pre-commit, version pinned; test: a fake secret is blocked and a clean commit passes (SEC-28, ENG-11). `/estimate` after F1c-1 is merged
  - [x] F1f-1 CI pipeline (§19, ADR-0017), split for `/estimate` and built in this order; Trivy, image scans and SBOM (SEC-63, SEC-64) come with F1e when images exist:
    - [x] F1f-1a Backend checks in CI: `ci.yml` job on every pull request and `main` with hash-locked install, ruff check, ruff format --check, mypy, lint-imports and pytest; third-party actions pinned to commit SHAs; add `config/`, `prompts/` and `deploy/` to `CODE_PATHS` and fix its §8.6 comment; test: actionlint, and proof that a pull request with a lint error fails CI (ENG-7, ENG-11, ADR-0017)
    - [x] F1f-1b gitleaks in CI, full history, version pinned (SEC-28, SEC-61, ADR-0017), split for `/estimate`:
      - [x] F1f-1b-1 gitleaks release download, checked against SHA-256 checksums pinned in the repo, for the machine running the tests (Windows and Linux); test: on a temporary repository a fake secret in an earlier commit, deleted later, is found by `gitleaks git --redact` with the default rules, and a clean history passes
      - [x] F1f-1b-2 `secrets` job in `ci.yml` on every pull request and `main`, full history, using exactly the same download, checksum and command, with no `GITLEAKS_` environment variable; test: the job matches the spec and sets no `GITLEAKS_` variable; afterwards `secrets` is a required check in the ruleset
    - [x] F1f-1g Coverage gate with the TST-1 thresholds (≥ 90% domain + application, ≥ 80% overall) in CI (TST-1, ADR-0017), split for `/estimate`:
      - [x] F1f-1g-1 Coverage measured, overall gate: pytest-cov configured in `backend/pyproject.toml`, `src/cva` only with branch coverage, fail-under 80, run by `uv run pytest` and so by the backend CI job; test: a temporary copy below 80% fails and at or above passes
      - [x] F1f-1g-2 Domain + application gate: ≥ 90% for the two together, passing while they hold no executable code; tests: below fails, at or above passes, empty layers pass
    - [x] F1f-1f Dependabot for uv and GitHub Actions; test: the configuration is valid and lists both (SEC-60)
    - [x] F1f-1c Scanner exceptions file: one file, each entry with owner, reason, scope and expiry; an expired or incomplete entry fails the build; test: each case fails (SEC-62). Before F1f-1d and F1f-1e
    - [x] F1f-1d SAST: Semgrep CE and Bandit in CI, failing on high or critical unless excepted; test: a known-bad pattern is caught (SEC-61, SEC-62)
    - [x] F1f-1e Dependency scans: pip-audit and OSV-Scanner from `uv.lock` in CI; test: a known-vulnerable pin is caught (SEC-61, SEC-62)
  - [x] F1f-2 Pull request template, CHANGELOG and README start (documents only; ENG-12, ENG-15)
  - [x] F1d Frontend skeleton with strict typing and lint, with a test (ENG-2)
  - [x] F1e-4c Secrets from Compose secret files (SEC-28): local secrets setup (git-ignored secrets folder and a make target that generates local random secrets), and a test that scans the repository and any compose files and images that exist for secrets. Creates the first Makefile. Before F1e-1, which uses these secret files
  - [x] F1e-1 One-command stack (`make up`) using the F1e-4c secret files, with a health-check smoke test; runs the F1e-4c no-secret test once images exist
  - [x] F1e-3 Makefile targets from SPEC §22 (stubs where nothing exists yet), extending the F1e-4c Makefile, with a test that each target runs
  - [x] F1e-2 Internal network with no route out and the egress proxy with its allow-list, with the egress test (NFR-8, TST-16)
  - [x] F1e-4a Container hardening (SEC-64), with a test: non-root, read-only root filesystem
  - [x] F1e-4b No internal services on host ports outside dev (SEC-29), with a test
  - [x] With PR 5's `/change`, point the remaining ADR-0007 references to ADR-0018 (superseded by ADR-0018): the `ci.yml` comment "(ADR-0007 repository layout)" together with `test_plt_009`, which checks it; `specs/platform/spec.md` (Related ADRs, PLT-001, PLT-009, PLT-016, PLT-018, PLT-019); the `deploy/compose.yaml` header comment Done in CHG-JG-023.
  - [x] Try a slimmer Python base image for the backend (fewer unfixed findings than `python:3.12-slim`; CHG-JG-022, PLT-020), with PR 5 Tried, not kept (CHG-JG-023).
  - Exit: CI green on the skeleton; the stack starts with one command.
- [ ] **F2** Login screen S1 and sessions (§17.2, ADR-0013), split into pieces (product owner, 23 Dec 2026). Login events go through the `AuditSink` port to the JSON logs, with no passwords or tokens; F4 connects the audit chain. Each piece's last task is its test.
  - Estimates paused (23 Dec 2026). F2 in 4 pull requests: PR 1 F2a + F2b; PR 2 F2d + F2e-1 + F2e-2; PR 3 F2c-2 + F2f + F2e-3 + F2e-4 + F2e-5 + F2g; PR 4 F2h + F2i.
  - Done by Dev 2 in CHG-US-003 (PR #34); F2d-1 checked against §9 (`user.username` unique, `session` with `csrf_token_hash`):
    - [x] F2c-1 `db` (PostgreSQL) in Compose: digest-pinned, internal network only, PLT-022 hardening, password as a secret file; test: the PLT-021/022 tests and the health check cover `db`
    - [x] F2c-3b Separate migration and runtime roles: runtime role DML only (§8.4, SEC-82, ADR-0003); test: runtime role refused CREATE/DROP/ALTER, allowed SELECT/INSERT/UPDATE/DELETE
    - [x] F2c-3a SQLAlchemy and Alembic: engine adapter, empty first migration run by the migration role in a one-off step; test: upgrade and downgrade on the real `db`, and exactly one Alembic head
    - [x] F2d-1 `user` and `session` tables (§9) with a unique username (spec change shown first); test: columns and constraints match §9
  - PR 1:
    - [ ] F2a-1 Follow-ups: ruff `extend-immutable-calls` for `fastapi.Depends` (PLT-005); Pydantic mypy plugin (PLT-006); test: a `Depends` default is not flagged and a Pydantic model type error is caught. With it: tick F1 Scaffold, F1e-2, F1e-4a, F1e-4b; CHG-JG-023 "#30 (merged)"
    - [ ] F2a-2 Replace `httpx` with `httpx2` in the backend dev dependencies, hash-locked: Starlette warns that its test client wants `httpx2` (follow-up after F1; CHG-JG-022, PLT-017); test: the warning is gone and the suite passes
    - [ ] F2b-1 `Clock` port in UTC with a system adapter and a fixed test adapter (SEC-46); test: always timezone-aware UTC, naive times refused
    - [ ] F2b-2a Structured JSON logs with `request_id`, never tokens or secrets (NFR-9, SEC-27); test: one JSON line per event with `request_id`, a planted token is not logged
    - [ ] F2b-2b `AuditSink` adapter writing security events to the JSON logs, no passwords or tokens (SEC-27); test: an event is written, a password or token field is not
    - [ ] F2b-3a RFC 9457 error mapper, no stack traces or internals in responses (§15, SEC-54); test: an unhandled error returns problem+json without a trace
    - [ ] F2b-3b Strict request validation (SEC-50); test: unknown or wrongly typed fields refused
    - [ ] F2b-4 `/metrics` on `api`, internal network only (NFR-9); test: reachable inside the stack, not through `proxy`
  - PR 2:
    - [ ] F2d-2a argon2id hashing with `argon2-cffi`, parameters from config, rehash check (SEC-11); test: hash and verify, wrong password fails, a parameter change triggers a rehash
    - [ ] F2d-2b Password policy: minimum length 12 and a bundled offline breached-password list (SEC-11); test: short or listed passwords refused
    - [ ] F2e-1a `IdentityProvider`: `local` adapter and an `oidc` stub that fails with "not implemented" (SEC-10); test
    - [ ] F2e-1b Login use case: `failed_logins`, lockout after 5 failures, `last_login_at`, login events through `AuditSink` (SEC-13); test: property-based with the fixed Clock
    - [ ] F2e-1c Progressive delay after failed logins, from config (SEC-13); test: the delay grows with failures and resets after a success
    - [ ] F2e-2a Server-side sessions: 256-bit token stored hashed, 15-min idle and 8-h absolute limits from config (SEC-14); test: each limit before, at and after its boundary
    - [ ] F2e-2b Token rotation at login and at a configured interval (SEC-14); test: the old token is refused after rotation
    - [ ] F2e-2c Server-side revocation on logout and on lockout (SEC-14); test: revoked sessions refused
  - PR 3:
    - [ ] F2c-2 `queue` (Redis) in Compose with the same rules as `db`, password as a secret file; test: the PLT-021/022 tests and the health check cover `queue`
    - [ ] F2f-1 mkcert pinned by checksum (7-day rule); `make certs` writes the certificate as Compose secret files (SEC-26); test: checksum checked, nothing written to the repository
    - [ ] F2f-2 TLS 1.2+ and HSTS at `proxy`; the https address in README, `make up` and PLT-023 (SEC-26); test: real handshake, TLS 1.1 refused, HSTS present
    - [ ] F2e-3a Login, logout and `GET /auth/me` routes; cookie `HttpOnly`, `Secure`, `SameSite=Strict` (SEC-14; `/auth/me` spec change shown first); test
    - [ ] F2e-3b CSRF protection on state-changing requests (SEC-15); test: a missing or wrong token is refused
    - [ ] F2e-3c Origin check on state-changing requests (ADR-0013, SEC-53); test: a foreign or missing Origin is refused
    - [ ] F2e-4 Rate limits per IP and per account with Redis counters (SEC-13); test: over the limit refused
    - [ ] F2e-5 Demo seed users only when `APP_ENV=demo`, passwords generated at seed time and printed once, never committed (§4, SEC-88); test: no users outside demo, passwords not in the repository or logs
    - [ ] F2g-1a Static security headers at `proxy`: `frame-ancestors 'none'`, `Referrer-Policy` and the rest of SEC-52; test
    - [ ] F2g-1b Nonce-based CSP from Next.js middleware (SEC-52); test: the nonce changes per request, an inline script without it is blocked
    - [ ] F2g-2 Global and per-route rate limits and request size limits at `proxy` (SEC-55); test: over the limits gives 429 or 413
  - PR 4:
    - [ ] F2h-1a Login screen S1: form, its states, §2.1 copy; test (Vitest)
    - [ ] F2h-2 Frontend coverage gate: Vitest coverage at least 70% on logic components, threshold enforced in CI (TST-2; deferred from F1d by CHG-JG-021 because the start page has no logic component); test: below fails, at or above passes
    - [ ] F2h-1b Session handling in the frontend: redirect to S1 without a session, logout; test
    - [ ] F2i-1 Threat model start and data classification in `docs/security.md` (SEC-1, SEC-3); test: the required sections are present
    - [ ] F2i-2 Controls matrix in `docs/security.md` (SEC-2); test: every §17 SEC- MUST appears once
    - [ ] F2i-3 OIDC and MFA design documents (SEC-10, SEC-12, [P]); test: the `oidc` stub's message points to an existing design document
  - [ ] When ADR-0018 is next superseded, record the D-24 Docker Desktop gap in it (product owner, 22 Dec 2026; CHG-JG-023)
- [ ] **F3** Authorisation and the §4.1 permissions, with the matrix test (SEC-16 to SEC-19)
- [ ] **F4** Audit chain and anchoring (§17.5, ADR-0014), in two parts:
  - [ ] F4a Audit chain: `audit_log` hash chain and the `AuditSink` adapter for it (SEC-20 to SEC-22); no wait on F7
  - [ ] F4b Anchoring: hourly and on-demand anchors and their export (SEC-23); waits for F7 (scheduler, object storage)
- [ ] **F5** Audit log screen S10 (SEC-24)
- [ ] **F6** Application-level encryption via `KeyProvider` (SEC-25, ADR-0015). Must be done before A1 stores the first upload
- [ ] **F7** Celery worker and scheduler with the `job` table (ADR-0004); SeaweedFS object storage (ADR-0005). Split into pieces before it starts


### Step 2 — Shared contracts (SPEC §21 phase 3)

- [ ] **G0** Shared contracts (§12.10) in one `/change`

### Step 3 — Market and portfolio data (SPEC §21 phase 3)

- [ ] **G3** Synthetic generator, seed 7319 (FR-SX-1, §11)
- [ ] **G4** `sim-external`: MX-1 in the real MoJ format (`docs/data-sources.md`), MX-4, MX-5 (§10.3, ADR-0011)
- [ ] **G5** Ingestion, data-quality checks and lineage (FR-AD, FR-11)
- [ ] **G6** District index (FR-8-4, FR-8-5)

### Step 4 — Demo reports (SPEC §21 phase 3)

- [ ] **G1** R1–R8 and answer keys (§11.5). Product owner reviews them

### Step 5 — Getting reports in (SPEC §21 phase 4)

- [ ] **A1** Upload and security pipeline (FR-1-1, FR-1-2, SEC-30 to SEC-35)
- [ ] **A2** Pages, page images, word positions and OCR (FR-1-3, FR-1-4, FR-1-11)

### Step 6 — LLM layer (SPEC §21 phase 3)

- [ ] **G2** LLM layer and replay (ADR-0009)

### Step 7 — Reading the report

- [ ] **A3** Field extraction with citations (FR-1-5, FR-1-7, FR-1-9)
- [ ] **A4** Normalisation, property matching, method classification (FR-1-8, FR-1-10, FR-1-12)
- [ ] **A5** Comparables extraction (FR-1-6)

### Step 8 — Benchmark

- [ ] **B1** Applicability, peer set, fallback, subject rate (FR-4-0 to FR-4-3)
- [ ] **B2** Distribution, percentile, BM-01 bands (FR-4-4, FR-4-5)
- [ ] **B3** Comparable verification and selective comparables (FR-4-6, FR-4-7)
- [ ] **B4** Market drift (FR-4-8; uses G6)

### Step 9 — Report QA rules and recalculation

- [ ] **A6** Rule engine core and deterministic rules (FR-2-1 to FR-2-4, FR-2-6)
- [ ] **A7** Reference, method and LLM-judgement rules (FR-2-2 remaining types, CK rules listed in §21)
- [ ] **A8** Comparison recalculation (FR-3-1 to FR-3-3, FR-3-6)
- [ ] **A9** Investment recalculation, value in words, restricted-marketing display (FR-3-4, FR-3-5, FR-3-7)

### Step 10 — Variance, scorecard, governance

- [ ] **B6** Variance (FR-5-1 to FR-5-3)
- [ ] **B7** Scorecard metrics and flag (FR-6-1 to FR-6-8)
- [ ] **B8** Panel governance (FR-6-11 to FR-6-13)

### Step 11 — Screens

- [ ] **A10** Inbox, review workspace and viewer (S3, S4, FR-9-1)
- [ ] **B5** Benchmark panel and lineage (FR-4-10, FR-11-4, S5)
- [ ] **B9** Scorecard screen and export (FR-6-9, FR-6-10, S6)

### Step 12 — Integration (SPEC §21 phase 5)

- [ ] Both features in one processing job
- [ ] Replay cache recorded
- [ ] Golden tests R1–R8 green
- [ ] E2E storyline 3× green; TST-21 review
- [ ] Tag `v0.1.0-demo`

---

## Cross-cutting checklist

Requirements that are not a slice of their own. Build each with the slice named, and tick it there.

| Item | Spec | Built with |
|---|---|---|
| [ ] `Clock` port, all timestamps in UTC | SEC-46 | F2 |
| [ ] Environments via `APP_ENV`; demo-only features refused outside demo (startup check) | OPS-1, SEC-88 | F1e-1 |
| [ ] Health and readiness probes; internal services not on host ports outside dev | NFR-10, SEC-29 | F1e-1 (probes), F1e-4b (host ports) |
| [ ] Hash-pinned lock files, automated dependency-update pull requests | SEC-60 | F1f-1 |
| [ ] Migration test (from empty and from the previous release); API fuzz (nightly) | TST-12, TST-5 | F1f-1, growing with each slice |
| [ ] Structured JSON logs with `request_id`, `/metrics`; logs never contain report text or secrets | NFR-9, SEC-27 | F2 |
| [ ] Security headers, CSP, rate limits, request limits, no stack traces | SEC-50 to SEC-55 | F2 |
| [ ] Image hardening, SBOM per image | SEC-63, SEC-64 | F1e-4a (hardening), F1f-1 (SBOM) |
| [ ] Optimistic locking (version + `If-Match` → 409) | FR-9-9 | F2/F3, as a shared pattern |
| [ ] Audit retention setting; audit payload redaction | SEC-47 | F4 |
| [ ] Application-level encryption; key rotation procedure documented | SEC-25, SEC-85 | F6 |
| [ ] Snapshot, fast reset, first-start ingestion | NFR-7, FR-11-6, §8.4 | G5 |
| [ ] Resilience: retries, `Retry-After`, worker restart resumes the job | TST-15 | G5 and G2 |
| [ ] AI model card, LLM call log, adversarial LLM tests, prompt-change rule | SEC-91, SEC-92, SEC-93, TST-8 | G2 |
| [ ] Retention settings for reports, page text and LLM logs | SEC-49 | A2 and G2 |
| [ ] Accessibility check (no serious or critical issues) | TST-11 | Each screen: F5, A10, B5, B9 |
| [ ] Independent review in a fresh Claude Code session | TST-21 | After each step |
| [ ] Threat model, controls matrix (`docs/security.md`), data classification | SEC-1, SEC-2, SEC-3 | Started in F2; completed in Step 12 |
| [ ] Alert rules (failed logins, lockouts, audit verification failure, AV detections …) | SEC-89 | Step 12 |
| [ ] DAST scan | TST-18 | Step 12 |
| [ ] Demo storyline and E2E | §20, TST-19 | Step 12 |
| [ ] Performance measurement: report ≤ 90 s / ≤ 10 s replay, ingestion ≤ 2 min, install ≤ 10 min | NFR-1, NFR-4, NFR-7 | Step 12 |
| [ ] README (≤ 10-step setup), runbook, CHANGELOG | §19, OPS-2, OPS-4 | README started in F1f-2; the rest in Step 12 |
| [ ] SIEM export, security-event JSON (on the cut list) | SEC-48, SEC-90 | Step 12, last |

If time runs short, cut only in the order of the SPEC §21 cut list. Never cut the items on its "never cut" list.

