# ADR-0018: Deployment and repository layout (Docker runtime)
Status: Accepted        Date: 2026-12-22
## Context
This ADR replaces ADR-0007 in full. It keeps every ADR-0007 decision except two, each marked **Changed from ADR-0007**:
- the container runtime;
- how secrets reach the containers.

Everything else is restated unchanged, so this is the one current deployment decision.

CVA-SPEC.md §8.5 requires deployment to be decided by ADR. The deployment must:
- run on one demo laptop
- produce images or packages ready for later orchestration
- provide internal networks as in §8.3. Only `proxy` accepts inbound traffic and only `egress-proxy` has outbound access; every other component sits on an internal network with no route out.

Other requirements that shape the choice:
- **Egress:** no egress except the allow-listed LLM endpoint (NFR-8, SEC-56, SEC-57); egress tested (TST-16).
- **Host ports and TLS:** internal services not exposed on host ports outside `dev` (SEC-29); TLS 1.2+ with HSTS at `proxy`, using a locally trusted certificate on the demo machine (SEC-26).
- **`proxy`:** also provides security headers and rate limiting (§8.3, SEC-52, SEC-55).
- **Images:** minimal base images, non-root, read-only root filesystem, dropped capabilities, resource limits and health checks (SEC-64); hash-pinned dependencies (SEC-60); an SBOM per image (SEC-63).
- **Secrets:** only from environment or a secret store; `.env` git-ignored; secret scanning in CI (SEC-28).
- **Environments and releases:** `dev`, `test`, `demo` and `production`, with the same images promoted (OPS-1); rollback = previous image (OPS-2); runbook (OPS-4).
- **`sim-external`:** a separate application, never in production (§8.3, §10).
- **Speed:** clean install + first ingestion ≤ 10 min, reset ≤ 60 s (NFR-7); fast snapshot/reset (§8.4).
- **Operations:** health and readiness probes, graceful shutdown (NFR-10).
- **Demo features:** enabled only with `APP_ENV=demo` (SEC-88).
- **Commands:** `up · ingest · snapshot · reset · check · golden · security · e2e · record · quality` (§22).
- **Setup:** at most 10 steps in the README (§19).

Earlier decisions: modular monolith with `api`, `worker` and `scheduler` processes (ADR-0001); Python/FastAPI (ADR-0002); PostgreSQL (ADR-0003); Celery + Redis (ADR-0004); SeaweedFS (ADR-0005); Next.js (ADR-0006); test and security tooling (ADR-0017).

What changed since ADR-0007 (18 Dec 2026):
- **Built stack:** CHG-JG-022 (PR #26, 22 Dec 2026) built the first stack:
  - `make secrets`, `make up`, the §22 Makefile and the `images` CI job;
  - `specs/platform/spec.md` PLT-016 to PLT-020.
- **Runtime decision:** the product owner decided on 22 Dec 2026 to use Docker only, with no Rancher Desktop.
  - The developer laptops already run Docker Desktop.
  - CI's Ubuntu runners come with Docker Engine.
  - An installation inside the bank would run Linux.
- **Secrets:** PLT-016 passes secrets to containers only as Compose secret files, never as environment variables.
  - ADR-0007's wording ("environment variables or a secret store") no longer matches what is built.

Project constraint (from the product owner, not CVA-SPEC.md): all demo technology must be free to use (open source or free tier).

Licences of the runtimes considered, checked on 22 Dec 2026:
- **Docker Desktop** (docs.docker.com/subscription/desktop-license):
  - free for small businesses ("fewer than 250 employees AND less than $10 million in annual revenue"; both must hold), personal use, education and non-commercial open-source projects;
  - a paid subscription is needed for professional use in larger organizations, for government entities and for commercial use beyond those limits;
  - the binding terms are the Docker Subscription Service Agreement.
- **Docker Engine** (`moby/moby`), the **Docker CLI** (`docker/cli`) and **Docker Compose** v2 (`docker/compose`): Apache-2.0, per their repositories' licence files. Docker states that the Engine's licensing and distribution terms are not changed by the Desktop terms.
- **Rancher Desktop** (`rancher-sandbox/rancher-desktop`): Apache-2.0.
- **Podman** (`containers/podman`) and **Podman Desktop** (`containers/podman-desktop`): Apache-2.0.
## Options
Container runtime (the only open question; everything else is as in ADR-0007):
1. **Docker Desktop everywhere** (laptops, demos and inside the bank).
   - Pros:
     - One product on every Windows and macOS machine.
     - Already installed on our laptops.
     - The standard `docker` and `docker compose` CLIs.
   - Cons:
     - Inside the bank, a large company (and possibly a government entity), it needs a paid subscription, which fails the free-to-use constraint.
     - A bank server would run Linux, where Docker Desktop adds a VM for no benefit.
2. **Rancher Desktop with the `dockerd` (moby) engine** (ADR-0007's choice).
   - Pros:
     - Apache-2.0 with no company-size limit.
     - The same `docker` and `docker compose` CLIs.
   - Cons:
     - A second runtime product alongside the Docker Desktop already installed on our laptops.
     - Extra install steps: WSL 2 and choosing the `dockerd` engine. These count against the ≤ 10-step setup (§19).
     - It is a different product from what CI and a Linux bank installation run, so laptop-only differences are possible (WSL integration, file sharing, bind-mount permissions).
3. **Podman** (Podman Desktop on laptops; Podman on Linux).
   - Pros:
     - Apache-2.0, no company-size limit.
     - Rootless by default.
   - Cons:
     - Compose runs through `podman compose`, or through `docker compose` against Podman's Docker-compatible socket. Either way, CI would need it installed in place of the Docker Engine that the runners provide.
     - Rootless networking and file ownership differ from Docker's. That matters for the §8.3 internal networks, the TST-16 egress test and the Compose secret-file mounts (PLT-016) that are already built and tested on Docker.
     - It would mean re-proving all of that on a second engine for no demo benefit.
4. **Docker only: Docker Desktop on our laptops and demos from them, within its licence; Docker Engine on Linux inside the bank and in CI** (product owner decision).
   - Pros:
     - One engine family everywhere, with the same `docker` and `docker compose` CLIs.
     - What is tested on laptops and in CI (PLT-018, PLT-020) is what a bank installation runs.
     - Docker Engine on Linux is Apache-2.0 with no limits.
     - Nothing extra to install on our laptops.
   - Cons:
     - Docker Desktop's licence limits apply to each company that runs it. A developer at a company above the limits needs a subscription or must use Docker Engine on Linux. The README says so.
## Decision
Option 4 for the container runtime. All other ADR-0007 decisions stay: Docker Compose deployment (ADR-0007 option 1) and the monorepo layout (ADR-0007 layout A). Option 4 meets every CVA-SPEC.md §8.5 deployment constraint. It keeps laptops, CI and a bank installation on one engine family, and it stays free to use: Docker Desktop within its licence, Docker Engine everywhere else.

Deployment rules:
- **Compose:** Docker Compose runs the §8.3 components: `proxy`, `web`, `api`, `worker`, `scheduler`, `db`, `queue`, `objectstore`, `egress-proxy`, `sim-external`, `av`.
  - Profiles: `av` (antivirus), `observability` and `local-llm` are optional.
  - `sim-external` is never part of a `production` configuration.
  - `api`, `worker` and `scheduler` run from one backend image with different commands (ADR-0001).
- **Container runtime: Changed from ADR-0007.** Docker only, with Compose v2:
  - Docker Desktop on developer laptops and for demos run from them, within its licence; on Windows with WSL 2.
  - Docker Engine on Linux for an installation inside the bank.
  - Docker Engine on CI's Linux runners.
  - Rancher Desktop is not used.
  - README setup step: "Install Docker Desktop (if your company's licence allows it; on Windows with WSL 2) or Docker Engine on Linux, and start it before make up."
- **Networks:** every component except `proxy` and `egress-proxy` is attached only to networks with `internal: true`. `egress-proxy` is the only component also attached to an outbound network (§8.3, SEC-56).
- **`proxy`: nginx.** It terminates TLS 1.2+ with HSTS (SEC-26); sets the SEC-52 security headers, with the per-request CSP nonce coming from `web`; applies global and per-route rate limits and request size limits (SEC-55); and serves UI and API on a single origin (SEC-53). It is the only service published on a host port outside `dev` (SEC-29).
- **`egress-proxy`: Squid**, run unmodified. It forwards only to hosts on the allow-list from configuration profiles (the LLM endpoint) and denies everything else (NFR-8, SEC-57). Denied attempts are logged without payloads.
- **TLS on the demo machine:** mkcert issues a locally trusted certificate for `proxy` (SEC-26). The mkcert root CA key never leaves the demo machine and is never committed.
- **Images:** OCI images with minimal base images, running as non-root, with a read-only root filesystem, dropped capabilities, no privileged mode, resource limits and health checks (SEC-64). One image per deployable, promoted unchanged across environments (OPS-1). An SBOM per image (SEC-63). Images are ready for Kubernetes; manifests or Helm charts are [P].
- **Environment:** `APP_ENV` selects the environment (OPS-1, SEC-88).
- **Secrets: Changed from ADR-0007.** Secrets reach containers only as Compose secret files, read at `/run/secrets/<name>`, never as environment variables and never built into images (SEC-28, PLT-016).
  - On developer machines, `make secrets` generates them into the git-ignored `secrets/` folder, which is never committed.
  - [P] A `production` installation supplies the same files from the bank's secret store.
- **Data:** named volumes for `db` and `objectstore`, so the snapshot and reset commands can save and restore them together (§8.4, NFR-7).
- **Commands:** a root `Makefile` provides the §22 commands (`up`, `ingest`, `snapshot`, `reset`, `check`, `golden`, `security`, `e2e`, `record`, `quality`).

Repository layout (monorepo):
- `backend/`: `src/cva/{domain,application,ports,adapters,interfaces}`, `migrations/`, `tests/`.
- `frontend/`.
- `sim_external/`: separate application.
- `synthetic/`: generators, R1–R8 templates, `answer_keys/`.
- `config/defaults/`, `prompts/`, `deploy/` (Compose files, nginx and Squid configuration), `perf/`, `quality/`.
- `docs/`: ADRs in `docs/architecture/adr/`.
## Consequences
- Easier:
  - One command brings up the full topology on a laptop.
  - The egress rule is enforced by the network, not just by code, and can be tested (TST-16).
  - The same images move to later orchestration.
  - One repository, one spec, one change history.
  - The CI spec check works without changes.
  - One engine family on laptops, CI and a bank installation: what PLT-018 and PLT-020 test is what runs.
  - Nothing extra to install on our laptops.
- Harder:
  - **Docker Desktop's licence is a per-company condition.**
    - Each developer must check that their company is within the limits. A company above them, or a government entity, needs a paid subscription, or must use Docker Engine on Linux.
    - An installation inside the bank uses Docker Engine on Linux, never Docker Desktop.
  - **Bind-mounted secret files keep their host permissions on Linux.** PLT-016 therefore makes the `secrets/` folder `0700` and each file `0644`, so the containers' non-root users can read them. This was checked on Docker's Linux VM on 22 Dec 2026 (CHG-JG-022).
  - **Security-relevant configuration:** the nginx and Squid configurations need review and tests: header checks, TST-16 egress, TST-18 DAST.
  - **Squid licence:** Squid is GPL-2.0, used unmodified as a separate service, so our code is not affected.
  - **Not production orchestration:** Compose is a demo deployment. Kubernetes manifests, internal TLS (SEC-39) and HA are [P].
  - **CI speed:** the monorepo needs CI path filters, so a frontend change does not run every backend job.
- On how secrets are delivered, this ADR supersedes ADR-0015's mention of environment variables: secrets are Compose secret files (PLT-016); ADR-0015's key rules are unchanged.
- docs/architecture/stack-defaults.md does not list `proxy`, `egress-proxy` or the container runtime; this ADR adds them.
## Affects
§8.3, §8.4, §8.5, §10, §19 (README setup), §22; NFR-7, NFR-8, NFR-10; SEC-26, SEC-28, SEC-29, SEC-39, SEC-52, SEC-53, SEC-55, SEC-56, SEC-57, SEC-60, SEC-63, SEC-64, SEC-88; OPS-1, OPS-2, OPS-4; TST-16, TST-18.
- Supersedes ADR-0007. Related: ADR-0001 to ADR-0006, ADR-0017.
- Specs: specs/platform/spec.md (PLT-016 secrets, PLT-018 stack and runtime, PLT-019 Makefile, PLT-020 images).
- Also docs/standards/stack.md (Deployment row), README.md (setup) and .github/workflows/ci.yml (`CODE_PATHS` already matches).
