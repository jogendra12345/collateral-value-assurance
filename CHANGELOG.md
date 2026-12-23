# Changelog

All notable changes to this project are recorded here.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow [Semantic Versioning](https://semver.org/spec/v2.0.0.html) (CVA-SPEC.md ENG-15). The demo release is tagged `v0.1.0-demo`.

Requirement IDs (PLT-nnn) are in `specs/platform/spec.md`; pull requests are on this repository.

## [Unreleased]

### Added
- Backend project on Python 3.12 with uv, and the five layer packages (PLT-001, PLT-002; #6).
- Empty port interfaces for the eleven external systems (PLT-003; #7).
- Layer import rules: import-linter contracts (#8) and the outside-library check (#9) (PLT-004).
- Lint, format and complexity checks with ruff (PLT-005; #10).
- Strict type checking with mypy for domain, application and ports (PLT-006; #11).
- Pre-commit hooks running the four backend checks (PLT-007; #12).
- gitleaks secret scan before every commit (PLT-008; #13).
- Backend checks in CI on every pull request and push to `main`, with actions pinned to commit SHAs and actionlint (PLT-009; #14).
- Full-history secret scan with the checksum-verified gitleaks release: proved by tests (#16), run in CI as the `secrets` job (#17) (PLT-010).
- Coverage measured with branches: 80% overall in `uv run pytest` (#18) and 90% for domain and application together (#19) (PLT-011).
- Weekly Dependabot updates for uv and GitHub Actions with a 7-day cooldown (PLT-012; #20).
- Pull-request template, this changelog and the README (ENG-12, ENG-15; #20).
- Scanner exceptions file and security gate: one time-boxed file, checked on every scan (PLT-013; #21).
- Static analysis in CI with Bandit and Semgrep CE (pinned rules) (PLT-014; #21).
- Dependency scans in CI with pip-audit and OSV-Scanner; every vulnerability blocks (PLT-015; #21).
- Frontend skeleton: Next.js with an empty start page, Node.js and every package pinned and hash-locked, strict TypeScript, ESLint and Prettier with no escape hatches, Vitest tests, telemetry off, the `frontend` CI job and pre-commit hooks; Semgrep, OSV-Scanner and Dependabot cover the frontend (FE-001 to FE-008, PLT-007, PLT-009, PLT-012, PLT-014, PLT-015).
- Local stack: `make secrets` writes random local secrets that reach containers only as Compose secret files; `make up` starts the backend API (`/healthz`, `/readyz`, refusal to start with an unknown `APP_ENV` or a demo-only feature outside demo) and the frontend with Docker Compose; the §22 `make` commands, with "not built yet" for those that have nothing to run; the `images` CI job scans both images with the checksum-verified Trivy release and keeps a CycloneDX SBOM of each (PLT-016 to PLT-020).
- Database: PostgreSQL 16 as the internal-only service `db`, separate migration and runtime roles, Alembic migrations run once by `migrate` before the API starts, the 27 tables of CVA-SPEC.md §9 with append-only audit tables, and a readiness probe that checks the database (DB-001 to DB-012, PLT-012, PLT-016 to PLT-018, PLT-020 to PLT-022).
- Development agents `tester` and `code-reviewer`, hooks that require both before a task is finished or a pull request is opened, and a database standard (WF-001 to WF-005).
- Synthetic data generator (G3): 25,000 sales in 260 weekly bulletins (JSON, CSV, PDF) with planted errors, 12 fictional valuer firms, 2,000 properties with loans, groups and valuations, and the properties behind R1–R8; new CI job `synthetic` (SYN-001 to SYN-012; CHG-US-004).
