# Collateral Value Assurance (CVA)

CVA gives a bank's valuation team continuous assurance on the collateral behind its loan book. In this version (Demo 1), a reviewer uploads an external valuation report and sees every finding with its page number and a verbatim quote as evidence: completeness, policy and method checks; recalculated arithmetic with worked formulas; the report's position against independent market evidence; variance against previous and second valuations; and panel governance flags. The Head of Valuation also sees an evidence-based valuer scorecard across the portfolio. CVA supports professional judgement; it never claims to know a "true" value. Everything runs on synthetic data and simulated feeds, labelled "Simulated feed".

What to build is defined in [CVA-SPEC.md](CVA-SPEC.md); why decisions were made is in [docs/architecture/adr/](docs/architecture/adr/); the build plan is [docs/plan/build-order.md](docs/plan/build-order.md); changes are recorded in [CHANGELOG.md](CHANGELOG.md).

## Repository layout (ADR-0007)

| Folder | Holds | Status |
|---|---|---|
| `backend/` | Python backend: `src/cva/{domain,application,ports,adapters,interfaces}`, `tests/`, later `migrations/` | started |
| `frontend/` | web front end (Next.js, an empty start page) | started |
| `sim_external/` | simulated external systems (a separate application) | later |
| `synthetic/` | data generators, report templates, `answer_keys/` | later |
| `config/defaults/`, `prompts/`, `deploy/`, `perf/`, `quality/` | configuration, LLM prompts, Compose and proxy configuration, performance and quality reports | later |
| `specs/` | what each module does now (`specs/<module>/spec.md`) | started |
| `docs/` | ADRs, standards, change records, plan | started |

## Setup (today: backend and frontend checks)

Needs git and network access. The full stack (`make up`, with Rancher Desktop) comes in F1e.

1. Install [uv](https://docs.astral.sh/uv/) 0.13.15 (it also installs Python 3.12).
2. Install Node.js 26.15.0 exactly (it brings npm 11.21.3; any other version makes `npm ci` stop). On Windows: download `node-v26.15.0-x64.msi` and `SHASUMS256.txt` from `https://nodejs.org/dist/v26.15.0/`, check the installer with `Get-FileHash node-v26.15.0-x64.msi -Algorithm SHA256` in PowerShell against its line in `SHASUMS256.txt`, then run it (it replaces an older Node.js). On Linux or macOS use the matching file from the same folder, checked the same way.
3. Clone the repository and open a terminal in its root folder.
4. Install the locked dependencies: `uv sync --locked --directory backend` and `npm ci --prefix frontend` (npm installs only what `frontend/package-lock.json` holds and runs no install scripts).
5. Install the git hooks: `uv run --directory backend pre-commit install`
6. Run every hook once: `uv run --directory backend pre-commit run --all-files` (the first run builds gitleaks and actionlint, which takes a few minutes).
7. In `backend/`, run the tests with the 80% coverage gate: `uv run pytest` (offline: `uv run pytest -m "not network"` skips the tests that reach advisory databases or download scanners; CI always runs them).
8. Then the 90% gates for domain and application, and for the security tools: `uv run coverage report --include="src/cva/domain/*,src/cva/application/*" --fail-under=90` and `uv run coverage report --include="tools/security_gate.py,tools/verified_binary.py" --fail-under=90`
9. Any check on its own, in `backend/`: `uv run ruff check`, `uv run ruff format --check`, `uv run mypy`, `uv run lint-imports`; in `frontend/`: `npm run lint`, `npm run format:check`, `npm run typecheck`, `npm test`, `npm run build`; `npm run dev` serves the app locally. Next.js telemetry is off through `frontend/telemetry.env`.
10. For the spec-driven workflow with Claude Code (`/estimate`, `/change`), set your initials once: `git config user.initials XX`.

CI runs the same checks on every pull request, plus the scans: `backend`, `spec-check`, `secrets`, `sast`, `dependency-scan` and `frontend` must pass before merge. Scanner exceptions live only in `config/security-exceptions.yaml` (time-boxed, at most 90 days).
