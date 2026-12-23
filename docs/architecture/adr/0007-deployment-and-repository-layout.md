# ADR-0007: Deployment and repository layout
Status: Superseded by ADR-0018        Date: 2026-12-18
## Context
CVA-SPEC.md §8.5 requires deployment to be decided by ADR. The deployment must:
- run on one demo laptop
- produce images or packages ready for later orchestration
- provide internal networks as in §8.3. Only `proxy` accepts inbound traffic and only `egress-proxy` has outbound access; every other component sits on an internal network with no route out.

Other requirements that shape the choice:
- **Egress:** no egress except the allow-listed LLM endpoint (NFR-8, SEC-56, SEC-57); egress tested (TST-16).
- **Host ports and TLS:** internal services not exposed on host ports outside `dev` (SEC-29); TLS 1.2+ with HSTS at `proxy`, using a locally trusted certificate on the demo machine (SEC-26).
- **`proxy`:** also provides security headers and rate limiting (§8.3, SEC-52, SEC-55).
- **Images:** minimal base images, non-root, read-only root filesystem, dropped capabilities, resource limits and health checks (SEC-64); hash-pinned dependencies (SEC-60); an SBOM per image (SEC-63).
- **Environments and releases:** `dev`, `test`, `demo` and `production`, with the same images promoted (OPS-1); rollback = previous image (OPS-2); runbook (OPS-4).
- **`sim-external`:** a separate application, never in production (§8.3, §10).
- **Speed:** clean install + first ingestion ≤ 10 min, reset ≤ 60 s (NFR-7); fast snapshot/reset (§8.4).
- **Operations:** health and readiness probes, graceful shutdown (NFR-10).
- **Demo features:** enabled only with `APP_ENV=demo` (SEC-88).
- **Commands:** `up · ingest · snapshot · reset · check · golden · security · e2e · record · quality` (§22).

The repository's CI spec check (`.github/workflows/ci.yml`) already treats `backend/`, `frontend/`, `sim_external/` and `synthetic/` as code folders.

Earlier decisions: modular monolith with `api`, `worker` and `scheduler` processes (ADR-0001); Python/FastAPI (ADR-0002); PostgreSQL (ADR-0003); Celery + Redis (ADR-0004); SeaweedFS (ADR-0005); Next.js (ADR-0006).

Project constraint (from the product owner, not CVA-SPEC.md): all demo technology must be free to use (open source or free tier). The demo machine runs Windows. Docker Desktop is free only for personal use, education and small businesses (under 250 employees and under $10M revenue).
## Options
1. **Docker Compose with profiles (`av`, `observability`, `local-llm`), Kubernetes-ready images, internal networks with `internal: true`, mkcert TLS on the demo machine** (stack default).
   - Pros:
     - One command brings up the §8.3 topology on a laptop (NFR-7).
     - `internal: true` networks and a single egress component enforce and test the egress rule (NFR-8, TST-16).
     - Profiles keep optional parts off.
     - OCI images can later go to Kubernetes (OPS-1).
     - Supports SEC-64 hardening settings.
     - Only `proxy` is published to the host (SEC-29).
     - mkcert gives a trusted local certificate (SEC-26).
     - Compose and mkcert are free.
   - Cons:
     - Docker Desktop needs a paid subscription above the small-business limits; a free runtime must be named.
     - Compose is not production orchestration; Kubernetes manifests are [P].
2. **Local Kubernetes (k3d or kind) with Helm charts.**
   - Pros: same orchestration as production; precise NetworkPolicies.
   - Cons: heavier on a laptop, slower install and reset (risk to NFR-7); much more to build now for value that only arrives in [P].
3. **Native processes without containers.**
   - Pros: fastest inner loop.
   - Cons:
     - Cannot enforce the §8.3 internal networks or the egress rule (NFR-8, TST-16).
     - No images for later orchestration.
     - No SEC-64 hardening.
     - Fails the §8.5 constraint.

Repository layout:
- **A: monorepo with the stack-default layout.**
  - Pros: matches the CI spec check; one spec and one change history; `sim_external` stays a separate application.
  - Cons: CI needs path filters to stay fast.
- **B: polyrepo.**
  - Pros: independent release cycles.
  - Cons: breaks the CI spec check and the single-spec SDD setup; changes that cross the frontend and backend need coordinated pull requests; no benefit for two developers.
## Decision
Option 1 for deployment and layout A for the repository. It meets every CVA-SPEC.md §8.5 deployment constraint, it matches the folder names the CI spec check already uses, and all components are free. It is the default in docs/architecture/stack-defaults.md, completed with the choices below.

Deployment rules:
- **Compose:** Docker Compose runs the §8.3 components: `proxy`, `web`, `api`, `worker`, `scheduler`, `db`, `queue`, `objectstore`, `egress-proxy`, `sim-external`, `av`.
  - Profiles: `av` (antivirus), `observability` and `local-llm` are optional.
  - `sim-external` is never part of a `production` configuration.
  - `api`, `worker` and `scheduler` run from one backend image with different commands (ADR-0001).
- **Container runtime on the demo machine (Windows):** Rancher Desktop (Apache-2.0) with the `dockerd` (moby) engine, so the standard `docker` and `docker compose` CLIs work unchanged. Docker Desktop is not used. CI runs on Linux runners with Docker Engine.
- **Networks:** every component except `proxy` and `egress-proxy` is attached only to networks with `internal: true`. `egress-proxy` is the only component also attached to an outbound network (§8.3, SEC-56).
- **`proxy`: nginx.** It terminates TLS 1.2+ with HSTS (SEC-26); sets the SEC-52 security headers, with the per-request CSP nonce coming from `web`; applies global and per-route rate limits and request size limits (SEC-55); and serves UI and API on a single origin (SEC-53). It is the only service published on a host port outside `dev` (SEC-29).
- **`egress-proxy`: Squid**, run unmodified. It forwards only to hosts on the allow-list from configuration profiles (the LLM endpoint) and denies everything else (NFR-8, SEC-57). Denied attempts are logged without payloads.
- **TLS on the demo machine:** mkcert issues a locally trusted certificate for `proxy` (SEC-26). The mkcert root CA key never leaves the demo machine and is never committed.
- **Images:** OCI images with minimal base images, running as non-root, with a read-only root filesystem, dropped capabilities, no privileged mode, resource limits and health checks (SEC-64). One image per deployable, promoted unchanged across environments (OPS-1). An SBOM per image (SEC-63). Images are ready for Kubernetes; manifests or Helm charts are [P].
- **Environment:** `APP_ENV` selects the environment (OPS-1, SEC-88). Secrets come from environment variables or a secret store and are never committed (SEC-28).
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
  - No licence cost for the runtime.
- Harder:
  - Rancher Desktop is less familiar than Docker Desktop. Install steps (WSL2, choosing the `dockerd` engine) go in the README and runbook (OPS-4) and must fit the ≤ 10-step setup (§19).
  - nginx and Squid configurations are security-relevant code. They need review and tests: header checks, TST-16 egress, TST-18 DAST.
  - Squid is GPL-2.0, used unmodified as a separate service, so our code is not affected.
  - Compose is a demo deployment, not production orchestration. Kubernetes manifests, internal TLS (SEC-39) and HA are [P].
  - The monorepo needs CI path filters so a frontend change does not run every backend job.
- docs/architecture/stack-defaults.md does not list `proxy`, `egress-proxy` or the container runtime; this ADR adds them.
## Affects
§8.3, §8.4, §8.5, §10, §19 (README setup), §22; NFR-7, NFR-8, NFR-10; SEC-26, SEC-28, SEC-29, SEC-39, SEC-52, SEC-53, SEC-55, SEC-56, SEC-57, SEC-60, SEC-63, SEC-64, SEC-88; OPS-1, OPS-2, OPS-4; TST-16, TST-18. Related: ADR-0001 to ADR-0006. Specs: no module specs exist yet (specs/ is empty); future specs for the platform layer (deployment, ingestion from `sim-external`) and every module follow this layout. Also docs/standards/stack.md (deployment and repository layout entries) and .github/workflows/ci.yml (`CODE_PATHS` already matches).
