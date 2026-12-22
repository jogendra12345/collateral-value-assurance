# CHG-JG-022: Local secrets, one-command stack, Makefile, image scan (F1e-4c, F1e-1, F1e-3)          Status: Done
## Request        what was asked
PR 4 of the rest of F1 (product owner, 22 Dec 2026): F1e-4c + F1e-1 + F1e-3 (SEC-28, OPS-1, SEC-88, NFR-10, SPEC §22, ADR-0007; Estimate: paused (F1)), one change record. Fast mode: design and spec diff in one stop, covering:
1. F1e-4c local secrets: a git-ignored secrets folder, a make target that generates random local secrets, Compose secret files only (never environment variables or images), and a test that scans the repository, Compose files and built images for secrets.
2. F1e-1 `make up` with Docker Compose starting only what exists now (ADR-0007): a minimal backend API with `/healthz` and `/readyz`, the frontend, and any service needed now, each image free and pinned by digest; a health-check smoke test; the `APP_ENV` startup check that refuses demo-only features outside demo (OPS-1, SEC-88).
3. F1e-3 Makefile targets from §22 (`up`, `ingest`, `snapshot`, `reset`, `check`, `golden`, `security`, `e2e`, `record`, `quality`), with "not built yet" stubs where nothing exists, and a test that each target runs.
4. CI builds the images and scans them (Trivy or equivalent, pinned; critical and high block unless excepted) and writes an SBOM per image (SEC-63); say whether this fits in PR 4 or must wait for PR 5.
5. How it runs on the Windows laptop (Docker Desktop, make) and in CI.
6. Hardening (non-root, read-only), the egress proxy and closed host ports stay for PR 5 unless they are free to do now.
Facts checked for the design (22 Dec 2026, 7-day cut-off 15 Dec):
- fastapi 0.168.1 and uvicorn 0.57.0 (14 Dec), httpx 0.29.0 (26 Nov); Trivy v0.77.0 (1 Dec); `actions/upload-artifact` v7.0.2 (7 Oct).
- Base images, scanned with Trivy 0.77.0 for high and critical findings:
  - `python:3.12.16-slim-trixie`: 53, none with a fix. Its digest was rebuilt on 19 Dec, so it is 3 days old.
  - `node:26.15.0-trixie-slim`: 80, 27 of them with a fix. Its digest is from 9 Dec.
  - `node:26.15.0-alpine3.25`: 26, 25 with a fix.
  - `gcr.io/distroless/cc-debian13:nonroot`: 1 (libc6), with no fix.
  - `gcr.io/distroless/nodejs26-debian13`: 1, but it does not say which Node.js version it holds.
- The laptop has Docker Desktop (stopped; its WSL distribution `docker-desktop`), no GNU Make, and 16 GB of memory. ADR-0007 names Rancher Desktop and says Docker Desktop is not used.
Product owner decisions (22 Dec 2026):
1. Container runtime: Docker only. Developer laptops and demos from them use Docker Desktop (within its licence); an installation inside the bank uses Docker Engine on Linux (free, no licence limits); CI uses Docker Engine. README setup step: "Install Docker Desktop (if your company's licence allows it; on Windows with WSL 2) or Docker Engine on Linux, and start it before make up." No Rancher Desktop anywhere. **ADR-0007 and docs/standards/stack.md still name Rancher Desktop and must be amended; they are not changed in this pull request: the product owner runs `/adr` right after merge.**
2. Unfixed base-image findings: fixable critical and high findings block; unfixed ones are printed with a count on every run and block automatically once a fix is published. Written into PLT-020 openly as our reading of SEC-62 ("block what can be acted on"). PR 5 follow-up: try a slimmer Python base image.
3. Base-image digests under 7 days old: approved; base-image rebuilds are treated like security updates. Dependabot's `docker` entries keep the 7-day cooldown.
4. Trivy only as the checksum-verified release binary from the official GitHub release, at least 7 days old; never `aquasecurity/trivy-action`, `aquasecurity/setup-trivy` or the Docker Hub `trivy` image (all compromised in March 2026). Added to PLT-020.
5. Container tests follow the network-test rule: a test proves CI never deselects them. Watch the 30-minute job timeout with image builds and say if a job needs more.
Design and spec approved (product owner, 22 Dec 2026) with these choices.
Product owner decisions after the first full run (22 Dec 2026):
6. Unknown Trivy severity counts as high/critical: it blocks once a fixed version exists; unfixed ones are printed with a count (PLT-020).
7. Q-4 approved as D-23: `CVA_REQUIRED_SECRETS` carries the secret names to the API, and the API refuses to start without it or `CVA_SECRETS_DIR` (PLT-016 to PLT-018).
8. Reviewer finding 1: `make secrets` makes `secrets/` `0700` and each file `0644`, so the container's user 10001 can read its bind-mounted secret on Linux; the folder protects the files on the host (PLT-016).
9. The Node.js binary and `libatomic.so.1` in the `web` image are copied by hand and not listed by Trivy; tracked by hand (Node.js via FE-002; `libatomic` moves with the pinned Debian base's digest) (PLT-020).
10. Keep `httpx`; the `httpx2` warning is a follow-up after F1 (build-order).
11. SEC-62 in CVA-SPEC.md amended in this change (decision 2, D-22).
12. The `backend` job's timeout is 45 minutes; every other job stays at 30 (PLT-009).
13. `make security` downloads the Semgrep rules into a temporary folder deleted after every run (never kept in the project, as the rules' licence requires); the verified scanner programs stay in `.cache/bin` (PLT-019).
Housekeeping: F1d ticked in docs/plan/build-order.md; CHG-JG-021 #22 (merged).
## Spec changes   IDs added / changed / removed
- Added (specs/platform/spec.md):
  - PLT-016 local secrets from Compose secret files (F1e-4c);
  - PLT-017 backend API health and environment check (F1e-1);
  - PLT-018 one-command stack, `make up` (F1e-1);
  - PLT-019 Makefile commands (F1e-3);
  - PLT-020 image scan and SBOM.
- Changed:
  - PLT-001 adds the first runtime dependencies;
  - PLT-009 adds the `images` job, the seventh required check and the `upload-artifact` pin;
  - PLT-012 adds Dependabot `docker` entries;
  - PLT-013 adds scanner `trivy` and its scopes;
  - PLT-006, PLT-011 and PLT-015: the tool modules `stack`, `osv_release` (moved from `backend/tests/`) and `trivy_release` are type-checked and measured; PLT-014: Bandit runs with `-q`;
  - PLT-009: `backend` job timeout 45 minutes (decision 12).
- CVA-SPEC.md: SEC-62 amended to "Build fails on any critical/high finding unless a documented, time-boxed exception exists. A known vulnerability in an image's base packages that has no fixed version yet is reported on every run and blocks as soon as a fix is published (D-22)." (decision 11), with a change-log line.
- docs/spec-questions.md: D-22 (SEC-62 reading) and D-23 (was Q-4) decided. ADR-0007 and stack.md: to be amended by `/adr` after merge (decision 1).
## Tasks          checklist, each ends with a passing test
- [x] Secrets folder, `config/defaults/secrets.yaml`, generator and tests (PLT-016)
- [x] FastAPI app with `/healthz`, `/readyz`, route table and startup check, with tests (PLT-017)
- [x] Dockerfiles, `.dockerignore`, `deploy/compose.yaml`, `make up`/`down`, smoke test (PLT-018)
- [x] Makefile with the §22 targets and the stubs, with tests (PLT-019)
- [x] Trivy gate, SBOMs, `images` CI job, with tests (PLT-020)
- [x] Dependabot `docker` entries (PLT-012), `trivy` in the exceptions schema (PLT-013)
- [x] README setup (runtime, make, `make secrets`, `make up`), within 10 steps
- [x] Product owner: spec question Q-4 answered (D-23)
- [ ] Owner: run `/adr` to amend ADR-0007 and stack.md for the Docker-only runtime (after merge)
- [ ] Owner: add `images` to the required checks of ruleset "main" (after merge)
- Also in this change: `backend/tests/osv_release.py` moved to `backend/tools/` (used by `make security`); Bandit runs with `-q` (above 50 files its progress bar broke the JSON); `frontend/Dockerfile` copies Debian's `libatomic.so.1` from the build stage (Node.js 26 needs it; distroless cc lacks it); `make security` fetches the Semgrep rules into a temporary folder deleted after each run (decision 13); the tests start `make` without an outer make's `MAKELEVEL`/`MAKEFLAGS`, so `make check` can run them.
## Proof          tests run, pull request link
- `make security` (22 Dec 2026, Windows laptop, Docker Desktop 29.6.2): exit 0. Bandit 0 blocking; Semgrep 0 blocking, 1 excepted, 1 not blocking; pip-audit and OSV-Scanner 0 blocking, 6 excepted each; Trivy 0 blocking, 258 not blocking (`cva/api:local` 217, `cva/web:local` 41). Afterwards `.cache/` holds only `bin/` and `trivy/`.
- Then `make check`: exit 0 in about 21 minutes. `uv sync --locked`, `uv lock --check`, ruff, ruff format, mypy, lint-imports clean; `uv run pytest`: 575 passed (including the network and container tests), coverage 87.18% (gate 80%); domain + application 100.00%, security tools 97.01% (gates 90%); frontend `npm ci`, lint, format:check, typecheck, test (39 passed), build: all exit 0.
- `make secrets`, `make up` (healthy in 13 s with built images; `/healthz` 200, `/readyz` 200, start page heading), `make ingest` (exit 2 with its message), `make down`: as specified.
- Linux check of decision 8 in Docker Desktop's Linux VM: a `0700` folder owned by uid 1001 with a `0644` secret file, bind-mounted into `cva/api:local` as user 10001: ready; the same with `0600`: not ready.
- `pre-commit run --all-files`: all hooks passed.
- Estimate: paused (F1)
- Pull request: not opened yet
## Review         (added by /explain-diff when a human review is done)
