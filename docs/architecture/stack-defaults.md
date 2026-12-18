# Stack defaults (proposals for the ADRs)

These are **proposals, not decisions**. Each `/adr` shows the default for its decision as option 1 and recommends it, unless it fails a constraint in CVA-SPEC.md §8.5 or there is a strong reason not to. A default becomes binding only when its ADR is accepted; the result then goes into `docs/standards/stack.md`.

Source: the earlier full product specification (v3.1.3, §8.3–8.6), kept outside this repo.

| Decision (CVA-SPEC §8.5) | Default |
|---|---|
| Architecture style | Modular monolith, hexagonal (ports and adapters), separate `api` and `worker` processes; layer contracts checked with import-linter |
| Backend language and framework | Python 3.12, FastAPI, Pydantic v2 (strict), SQLAlchemy 2, Alembic (migrations), `uv` (hash-locked dependencies) |
| Database | PostgreSQL 16 (money `numeric(18,2)`, areas `numeric(14,2)`, JSONB for structured columns) |
| Job queue and scheduler | Celery + Redis, JSON serializer only; Celery beat as the single scheduler |
| Object storage | MinIO (S3-compatible) behind the `ObjectStorage` port; application-level encryption |
| PDF text extraction and page rendering | PyMuPDF |
| OCR engine | Tesseract (`eng`, `ara`) via pytesseract |
| Fuzzy text matching | rapidfuzz (token-set ratio) |
| Statistics and charts | pandas, numpy, scipy; matplotlib for server-side SVG charts |
| Synthetic report generation | WeasyPrint, with URL fetching blocked |
| Antivirus scanner | ClamAV (demo environment); `eicar_stub` adapter for dev/CI |
| LLM providers | Anthropic API for the demo (model from config); OpenAI-compatible adapter for bank-hosted/local models; replay and fake providers |
| Frontend | Next.js (App Router), TypeScript strict, Tailwind, shadcn/ui, Recharts |
| Deployment | Docker Compose (profiles: `av`, `observability`, `local-llm`); images Kubernetes-ready; internal networks with `internal: true`; mkcert certificate for TLS on the demo machine |
| Metrics and logs | Structured JSON logs; Prometheus-format `/metrics` |
| Lint, format, types | ruff, mypy `--strict` (domain, application, ports); ESLint + Prettier; pre-commit hooks |
| Test tooling | pytest, Hypothesis, Testcontainers, Schemathesis, Vitest + Testing Library, Playwright, axe-core, k6, OWASP ZAP |
| Security tooling | Semgrep, Bandit, pip-audit, npm audit / OSV-Scanner, gitleaks, Trivy, CycloneDX (SBOM) |
| Repository layout | `backend/` (src/cva: domain, application, ports, adapters, interfaces; migrations; tests), `frontend/`, `sim_external/`, `synthetic/` (generators, R1–R8 templates, answer_keys), `config/defaults/`, `prompts/`, `deploy/`, `perf/`, `quality/`, `docs/` (ADRs in `docs/architecture/adr/`). The CI spec check already uses these folder names |