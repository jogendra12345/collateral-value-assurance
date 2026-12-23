# Stack (project-specific rules)
Summary of the accepted ADRs (docs/architecture/adr/ADR-0001 to ADR-0019) for CVA. The ADRs are the source; if this file and an ADR disagree, the ADR wins and this file is corrected. Universal rules: docs/standards/coding-standards.md.
Last updated: 2026-12-23. Change a technology only through /adr; change a rule here only through /change.

Rules marked **[Important]** are must-fix in review (REVIEW.md).

## Project overrides
These replace the matching universal rules in coding-standards.md for this project.

1. **Money and areas: exact decimal (D-9, ADR-0003, ADR-0010).** [Important]
   - Replaces coding-standards §5 "whole minor units".
   - **Money:** stored as PostgreSQL `numeric(18,2)` in QAR and handled in Python as `decimal.Decimal`.
   - **Areas:** `numeric(14,2)` in sqm, always stored with an explicit area basis (`plot`, `bua`, `unit`).
   - **No floating point:** never use floating point for money, areas, rates, percentiles, deviations, index values, variances or bootstrap results, in the database or in code. Every value that drives a finding or a band is computed and compared in `Decimal`.
   - **Rounding:** only where the spec fixes a stored or displayed precision, never before a band comparison.
   - **API:** money is sent as decimal strings.
2. **Access rule (D-10, SEC-17, ADR-0013).** [Important]
   - This is "the project's access rule" referred to in REVIEW.md.
   - **Two checks on every request:** role-based access, enforced in the API, with object-level checks. Every request checks that the user's role allows the action **and** that the role may access that specific record.
   - **The user comes from the session**, never from request, URL or form values.
   - **By role, not ownership:** in this version access is by role, not by ownership; for example, a reviewer may open every report. So coding-standards §3 "limited by the identity from the session" means: the session user's role, plus the object-level check.
   - **Route permissions:** every route declares its permission through the shared dependency, matching §4.1 and the role → permission table. Routes not in the table are denied. Nobody can change their own role.
3. **Limits and settings come from configuration (DP4, ENG-6, CLAUDE.md).** [Important]
   - Replaces coding-standards §5 "one named constants location" and the REVIEW.md nit about hard-coded values.
   - **What counts:** thresholds, tolerances, bands, limits, timeouts, retry counts, rate limits, model names, endpoints, seeds and sample counts.
   - **Where they live:** versioned configuration (`config/defaults/` as install defaults, active versions in `config_version`), never as code constants.
   - **Findings:** every finding stores the `ruleset_version` it used.
   - **Unconfirmed values:** values marked [ASSUMPTION — VERIFY] live only in `config/` or `docs/`.
   - **Exception:** fixed definitions in the spec (for example 1 sq ft = 0.09290304 sqm) may be named constants in domain code.

## Technology
| Area | Choice | ADR |
|---|---|---|
| Architecture | Modular monolith, hexagonal (ports and adapters); processes `api`, `worker`, `scheduler` | 0001 |
| Backend | Python 3.12, FastAPI, Pydantic v2 (strict), SQLAlchemy 2, Alembic, `uv` (hash-locked) | 0002 |
| Database | PostgreSQL 16; JSONB for structured columns | 0003 |
| Job queue / scheduler | Celery + Redis, JSON serializer only; Celery beat (single instance) | 0004 |
| Object storage | SeaweedFS through the S3 API only | 0005 |
| Frontend | Next.js (App Router), TypeScript strict, Tailwind, shadcn/ui, Recharts | 0006 |
| Deployment | Docker Compose v2 (profiles `av`, `observability`, `local-llm`); Docker only: Docker Desktop on developer laptops and demos from them (within its licence; WSL 2 on Windows), Docker Engine on Linux inside the bank and in CI; secrets as Compose secret files from `make secrets`; nginx (`proxy`); Squid (`egress-proxy`); mkcert TLS | 0018 |
| PDF and OCR | pypdfium2 (text, word boxes, rendering); pikepdf (structural checks); Tesseract `eng`+`ara` via pytesseract; rapidfuzz `token_set_ratio` | 0008 |
| LLM | Own `LLMProvider` port; `openai_compatible` adapter for the Gemini API free tier (demo) and Ollama (local / bank-hosted); replay and fake providers | 0009 |
| Statistics | Own Decimal statistics module in `domain/` (standard library only) | 0010 |
| Synthetic reports | WeasyPrint (URL fetching blocked); scanned page via pypdfium2 + pikepdf | 0010 |
| Simulated systems | Separate FastAPI app `sim_external/` serving pre-generated data | 0011 |
| Benchmark applicability | One versioned comparability policy and one domain function | 0012 |
| Authentication | Own `local` `IdentityProvider`; argon2id via `argon2-cffi`; opaque server-side sessions; `oidc` and TOTP MFA are documented designs only [P] | 0013 |
| Audit | Application-computed hash chain (RFC 8785 via `rfc8785`), hourly + on-demand anchors to object storage | 0014 |
| Encryption | Google Tink: Streaming AEAD `AES256_GCM_HKDF_1MB` for objects, AEAD `AES256_GCM` for columns; KEKs via `KeyProvider` (`env` now, `kms` [P]) | 0015 |
| Antivirus | ClamAV `clamd`, signatures baked in at image build; `eicar_stub` in dev/CI | 0016 |
| Tests | pytest, pytest-cov, Hypothesis, Testcontainers, Schemathesis, Vitest + Testing Library, Playwright + axe-core, OWASP ZAP | 0017 |
| Lint, format, types | ruff (incl. complexity ≤ 10), mypy `--strict` (domain, application, ports), import-linter; ESLint + Prettier; pre-commit | 0001, 0002, 0006, 0017 |
| Logs and metrics | Standard-library `logging` with one JSON formatter; `prometheus-client` for `/metrics` (internal network only); tracing and dashboards [P] | 0019 |
| Security scanning | Semgrep CE, Bandit, pip-audit, OSV-Scanner, gitleaks, Trivy (images, config, licences), CycloneDX SBOM; Dependabot | 0017 |

All components are free to use (product-owner constraint). GPL/AGPL software is used only unmodified as separate services: Redis, Squid and ClamAV.

## Layout and boundaries
**Layout:** a monorepo (ADR-0018) containing:
- `backend/src/cva/{domain,application,ports,adapters,interfaces}`, `backend/migrations/`, `backend/tests/`
- `frontend/`
- `sim_external/`
- `synthetic/`, with `synthetic/replay/` for the LLM replay cache
- `config/defaults/`, `prompts/`, `deploy/`, `perf/`, `quality/`, `docs/`

**Rules:**
- **Inward dependencies only** (interfaces → application → domain; adapters implement ports), checked by import-linter in CI. [Important]
- **Pure domain:** `domain/` has no I/O and no framework imports (SPEC §8.2). The domain statistics module uses the standard library only (ADR-0010). [Important]
- **Adapters only:** FastAPI, SQLAlchemy, Celery, boto3, Tink, pypdfium2, pikepdf, Tesseract, rapidfuzz and HTTP clients appear only in adapters or interfaces.
- **Ports for every external system:** every external system goes through a port with `simulated_*` and `prod_*` adapters; `prod_*` are documented stubs in this version. Business data arrives only via ingestion from `sim-external`, never by direct DB seeding.
- **`sim_external` is separate:** it shares no code, database or credentials with `cva`, and imports in either direction are forbidden.
- **Long-running work** runs in `worker` via the `JobQueue` port. The API returns `202` + `job_id` and stays stateless.

## Rules by area
**Backend and API (ADR-0002):**
- OpenAPI is generated from code.
- One error mapper produces RFC 9457 errors with `request_id`, and no internals.
- Pydantic strict models validate all input.
- Every mutable record uses optimistic locking (`version` + `If-Match` → 409).

**Database (ADR-0003):**
- Migrations use the DDL role; the application uses a DML-only role. No superuser. [Important]
- Migrations follow expand → migrate → contract and are tested from empty and from the previous release.
- Queries are parameterised only.
- Table design follows docs/standards/database.md (WF-005).

**Jobs (ADR-0004):**
- Payloads are JSON only and carry IDs only, never data or code. [Important]
- Idempotency comes from a unique `job.idempotency_key`.
- Dead-lettering is recorded in `job.dead_lettered`.
- `acks_late` is on, and tasks must be safe to redeliver.

**Storage and encryption (ADR-0005, ADR-0015):**
- Every stored object and designated column is encrypted with Tink via `KeyProvider` before it leaves the application. [Important]
- Object keys are random.
- No public buckets, and no presigned URLs to the browser.
- Downloads go through the API and are access-logged.

**Frontend (ADR-0006):**
- The Next.js server is thin: no secrets and no direct database, queue or storage access.
- No authorisation in Next.js middleware or server components. [Important]
- No tokens in browser storage.
- Nonce-based CSP.
- No `dangerouslySetInnerHTML`.
- No external CDNs, and telemetry is off.
- Charts have table alternatives (WCAG 2.1 AA).
- Layouts use logical properties (RTL-ready).

**Documents (ADR-0008):**
- Order: magic bytes/size → antivirus → pikepdf structural check → PDFium.
- Parsing and OCR run only in worker child processes, with time and memory limits.
- Word boxes are stored per page (FR-1-3).
- Quote location follows D-17.

**LLM (ADR-0009):**
- The LLM does no arithmetic. [Important]
- The model gets no tools and no network.
- Document text goes in delimited data blocks.
- Output is validated against the schema, with one retry.
- Every call is logged in `llm_call`, and payloads never go to logs.
- CI and the demo run in `replay` mode.
- A replay miss, or a model that does not match, is an error.
- Only synthetic data is sent to the Gemini free tier.

**Statistics (ADR-0010, D-13 to D-16):**
- One percentile function: linear interpolation, as Excel `PERCENTILE.INC`.
- The percentile among peers is the mid-rank.
- Bootstrap: resample count and seed from configuration; the seed is derived per firm; it runs only in the background refresh job.

**Benchmark (ADR-0012):**
- One comparability policy and one function.
- No conversion between area bases. [Important]

**Authentication and sessions (ADR-0013):**
- Passwords: argon2id via `argon2-cffi`, minimum length 12, checked against the bundled common-password list.
- Sessions: 256-bit token, stored hashed; idle timeout 15 min, absolute 8 h; rotation and server-side revocation.
- CSRF token on state-changing requests, plus an `Origin` check.
- Lockout after 5 failures.

**Audit (ADR-0014):**
- Each `change` entry is written in the same transaction as its change. [Important]
- `access` entries are written for reads and downloads of reports, pages and originals, loan data, and every export.
- `audit_log` and `audit_anchor` are append-only, enforced by REVOKE and triggers.
- Payloads are redacted.

**Logging:**
- Never log report text, quotes, borrower refs, tokens or secrets. [Important]
- Structured JSON logs carry `request_id`.

**Naming:**
- Never use "forced sale value" or "FSV".
- UI copy follows SPEC §2.1.
- Simulated data is always labelled "Simulated feed".

## Strictest checks and tools
- **Python:** mypy `--strict` on domain, application and ports; ruff lint + format; import-linter contracts.
- **TypeScript:** `strict`; ESLint + Prettier.
- **Pre-commit:** lint, format, types and gitleaks.
- **CI:** fails on any critical/high security finding unless a time-boxed exception is recorded (SEC-62). Third-party GitHub Actions are pinned to commit SHAs.
- **Tests:** test names include the requirement ID; maths uses property-based tests (Hypothesis).

## Open items affecting the stack
- Q-1 and Q-2 were decided as D-18 and D-19.
- **Values marked [ASSUMPTION — VERIFY] in configuration:**
  - MoJ area basis per type (V-1); the area unit is verified as sqm (D-20)
  - district and label mappings (V-2)
  - session rotation interval and lockout duration (ADR-0013)
