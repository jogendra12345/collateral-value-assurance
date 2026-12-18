# ADR-0002: Backend language and framework
Status: Accepted        Date: 2026-12-18
## Context
CVA-SPEC.md §8.5 requires the backend language and framework to be decided by ADR. The choice must give strict typing on domain, application and ports (ENG-1), generate OpenAPI from code (§15), and return RFC 9457 errors through one error-mapping layer (ENG-5). ADR-0001 uses import-linter to check layer contracts in CI (ENG-7), and that assumes a Python backend.

Other requirements shape the choice:
- money and areas are exact decimals, never floating point (D-9, §9)
- optimistic locking: version + If-Match → 409 (§15)
- versioned migrations, expand → migrate → contract, run under a separate role (§8.4, TST-12)
- LLM output is validated against a JSON schema (§14.1)
- job-queue payloads are JSON only and carry IDs (SEC-81)
- deterministic domain maths with property-based tests (DP3)
- the language needs good libraries for PDF/OCR in English and Arabic, seeded bootstrap statistics (FR-4) and token-set fuzzy matching (FR-1-7)
- hash-locked install as the first CI step (§19)
- performance: NFR-1, NFR-4

All components must be free to use commercially inside a bank's environment.
## Options
1. **Python 3.12, FastAPI, Pydantic v2 (strict), SQLAlchemy 2, Alembic, `uv`** (stack default).
   - Pros:
     - FastAPI generates OpenAPI from typed routes (§15); RFC 9457 needs only one exception-handler layer (ENG-5).
     - mypy `--strict` covers ENG-1, and import-linter keeps ADR-0001 valid (ENG-7).
     - `Decimal` plus `numeric` gives exact money and areas (D-9).
     - Best library fit for the rest of the default stack: OCR, fuzzy matching, numpy/scipy seeded bootstrap, Hypothesis (DP3).
     - Pydantic strict validates LLM output (§14.1) and job payloads (SEC-81).
     - SQLAlchemy `version_id_col` gives optimistic locking; Alembic supports expand/contract under a separate migration role.
     - `uv` gives hash-locked installs.
     - All components are under permissive licences (PSF, MIT, Apache-2.0).
   - Cons:
     - Keeping the domain free of framework imports needs discipline (enforced by import-linter).
     - Lower raw throughput than JVM or Go; low risk, because heavy work runs in the worker and NFR-1 is bound by the LLM.
     - The frontend is in a different language, so OpenAPI-generated types must connect the two.
2. **Python 3.12 with Django and Django REST Framework (drf-spectacular).**
   - Pros: same Python libraries; import-linter still works; mature tooling for auth, admin and migrations.
   - Cons:
     - The ORM and app model mix persistence into models, which works against the pure domain in §8.2; a separate domain model plus mapping is needed.
     - Weaker mypy strict support (django-stubs).
     - OpenAPI comes from a plugin rather than typed signatures.
     - Built-in sessions and admin would need disabling or hardening.
3. **TypeScript (Node 22) with NestJS or Fastify, Zod, Prisma or Drizzle.**
   - Pros: one language with the frontend; strict TypeScript meets ENG-1; OpenAPI from Zod schemas; high I/O throughput.
   - Cons:
     - No native exact decimal, a constant risk to D-9.
     - Thinner PDF/OCR support, including Arabic OCR.
     - Less mature seeded bootstrap statistics (FR-4).
     - ADR-0001 would have to be superseded (dependency-cruiser instead of import-linter), and several later default-stack ADRs would change.
## Decision
Option 1: Python 3.12 with FastAPI, Pydantic v2 in strict mode, SQLAlchemy 2, Alembic for migrations, and `uv` for hash-locked dependencies. It meets every §8.5 constraint, keeps ADR-0001 valid as written, and fits the domain's needs for exact decimals, statistics, OCR and property-based testing. It is the default in docs/architecture/stack-defaults.md, and no constraint gave a reason to depart from it.
## Consequences
- Easier:
  - The OpenAPI contract comes from code, and the frontend can generate types from it.
  - One RFC 9457 error mapper (ENG-5).
  - Strict typing checked by mypy `--strict` on domain, application and ports (ENG-1).
  - The import-linter layer contracts from ADR-0001 work unchanged (ENG-7).
  - Exact decimal arithmetic in domain code (D-9, DP3).
  - Pydantic strict models validate LLM output and job payloads (§14.1, SEC-81).
  - Optimistic locking through SQLAlchemy version columns.
  - Reproducible, hash-locked installs.
- Harder:
  - FastAPI, Pydantic and SQLAlchemy must stay in interfaces, adapters and application. Domain entities and value objects are plain Python, and mapping to persistence models lives in adapters. This adds some mapping code.
  - Keeping functions at cyclomatic complexity ≤ 10 (ENG-3) needs a lint rule (ruff) set up with the skeleton.
  - Dependency licences must still be checked per library. This decision is permissive throughout, but later ADRs may add copyleft libraries (for example, PyMuPDF is AGPL-3.0) and must assess them.
- Follow-on ADRs (database, job queue, PDF extraction, OCR, statistics, test tooling) should assume Python 3.12.
## Affects
§8.5, §9, §14.1, §15; ENG-1, ENG-3, ENG-5, ENG-6, ENG-7, ENG-11; D-9; DP3; SEC-81; TST-12; FR-1-7, FR-4; NFR-1, NFR-4. Related: ADR-0001. Specs: no module specs exist yet (specs/ is empty); every future specs/<module>/spec.md assumes Python 3.12 + FastAPI. Also docs/standards/stack.md (backend language and framework entry) and docs/standards/coding-standards.md (type checking and lint settings).
