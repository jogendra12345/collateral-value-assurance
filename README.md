# Collateral Value Assurance (CVA)

CVA gives a bank's valuation team continuous assurance on the collateral behind its loan book. In this version (Demo 1), a reviewer uploads an external valuation report and sees every finding with its page number and a verbatim quote as evidence: completeness, policy and method checks; recalculated arithmetic with worked formulas; the report's position against independent market evidence; variance against previous and second valuations; and panel governance flags. The Head of Valuation also sees an evidence-based valuer scorecard across the portfolio. CVA supports professional judgement; it never claims to know a "true" value. Everything runs on synthetic data and simulated feeds, labelled "Simulated feed".

What to build is defined in [CVA-SPEC.md](CVA-SPEC.md); why decisions were made is in [docs/architecture/adr/](docs/architecture/adr/); the build plan is [docs/plan/build-order.md](docs/plan/build-order.md); changes are recorded in [CHANGELOG.md](CHANGELOG.md).

## Repository layout (ADR-0018)

| Folder | Holds | Status |
|---|---|---|
| `backend/` | Python backend: `src/cva/{domain,application,ports,adapters,interfaces}`, `tests/`, later `migrations/` | started |
| `frontend/` | web front end (Next.js, an empty start page) | started |
| `sim_external/` | simulated external systems (a separate application) | later |
| `synthetic/` | the synthetic data generator (specs/synthetic/spec.md); later report templates and `answer_keys/` | started |
| `config/defaults/`, `prompts/`, `deploy/`, `perf/`, `quality/` | configuration, LLM prompts, Compose and proxy configuration, performance and quality reports | later |
| `specs/` | what each module does now (`specs/<module>/spec.md`) | started |
| `docs/` | ADRs, standards, change records, plan | started |

## Setup

Needs git and network access.

1. Install Docker Desktop (if your company's licence allows it; on Windows with WSL 2) or Docker Engine on Linux, and start it before make up.
2. Install GNU Make: on Windows `winget install ezwinports.make` (then open a new terminal); on Linux your distribution's `make`.
3. Install [uv](https://docs.astral.sh/uv/) 0.13.15 (it also installs Python 3.12).
4. Install Node.js 26.15.0 exactly (it brings npm 11.21.3; any other version makes `npm ci` stop). On Windows: download `node-v26.15.0-x64.msi` and `SHASUMS256.txt` from `https://nodejs.org/dist/v26.15.0/`, check the installer with `Get-FileHash node-v26.15.0-x64.msi -Algorithm SHA256` in PowerShell against its line in `SHASUMS256.txt`, then run it (it replaces an older Node.js). On Linux or macOS use the matching file from the same folder, checked the same way.
5. Clone the repository, open a terminal in its root folder, and install the locked dependencies: `uv sync --locked --directory backend`, `uv sync --locked --directory synthetic` and `npm ci --prefix frontend` (npm installs only what `frontend/package-lock.json` holds and runs no install scripts).
6. Install the git hooks and run each once: `uv run --directory backend pre-commit install`, then `uv run --directory backend pre-commit run --all-files` (the first run builds gitleaks and actionlint, which takes a few minutes).
7. Create your local secrets, then start the stack: `make secrets` (random values in the git-ignored `secrets/` folder; only their names are printed), then `make up`. `make up` prints the app's address, `http://127.0.0.1:8080/`: the only host port, served by `proxy` (nginx), which forwards `/api/v1/` to the API (PLT-023). The API's health probes are reached only inside the stack (`docker compose -f deploy/compose.yaml exec api …`). Only `egress-proxy` can reach the internet, and only the hosts in `config/defaults/egress-allow-list.txt` (PLT-021). `make down` stops the stack and keeps the database (the `db_data` volume).
   The database takes its passwords from `secrets/` only when it is first created. If you delete `secrets/` and create new ones, delete the local database too: `docker compose -f deploy/compose.yaml down --volumes` (this deletes all its data).
8. Run every check: `make check` (the backend, generator and frontend checks of CI, without the generator's PDF tests, which need its image, including the 80% and 90% coverage gates). Without a running Docker engine or network, in `backend/`: `uv run pytest -m "not network and not container"`; CI always runs every test.
9. Run every security scan: `make security` (Bandit, Semgrep, pip-audit, OSV-Scanner, and Trivy on the built images; scanner programs are checksum-checked into the git-ignored `.cache/`; the Semgrep rules are downloaded into a temporary folder for each run and deleted afterwards). `make ingest`, `snapshot`, `reset`, `golden`, `e2e`, `record` and `quality` say "not built yet" and fail until their features exist.
10. For the spec-driven workflow with Claude Code (`/estimate`, `/change`), set your initials once: `git config user.initials XX`. Open the repository folder itself in Claude Code and trust it, otherwise the agents and completion hooks do not load (specs/workflow/spec.md).

CI runs the same checks on every pull request, plus the scans: `backend`, `spec-check`, `secrets`, `sast`, `dependency-scan`, `frontend`, `synthetic` (the data generator) and `images` (builds and scans the images and keeps an SBOM of each) must pass before merge. Scanner exceptions live only in `config/security-exceptions.yaml` (time-boxed, at most 90 days).
