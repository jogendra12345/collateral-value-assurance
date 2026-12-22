# CHG-JG-023: Internal networks and egress proxy, container hardening, host ports (F1e-2, F1e-4a, F1e-4b)          Status: Done
## Request        what was asked
PR 5, the last F1 pull request (product owner, 22 Dec 2026), fast mode: one approval stop with design and spec diff together, then failing tests, code, reviewer and all results; stop before commit. Estimate: paused (F1). Branch `feat/f1e-egress-hardening`.
1. F1e-2: internal networks and the egress proxy (NFR-8, SEC-56, SEC-57, TST-16, ADR-0018): every service on `internal: true` networks, only `egress-proxy` also outbound; Squid run unmodified with the allow-list from configuration (the Gemini API host only); denied attempts logged without payloads; a proposal for how to get Squid; the egress test.
2. F1e-4a: container hardening (SEC-64), proved by the Compose file and by `docker inspect` of the running containers.
3. F1e-4b: no internal services on host ports outside `dev` (SEC-29); options and a stop if it needs the nginx `proxy` now; a test per `APP_ENV`.
4. Try a slimmer Python base image for the backend (CHG-JG-022 follow-up): Trivy counts before and after; keep it only if every test passes.
5. Dependabot `docker` rules: `python` 3.12 patches only, the `uv` image ignored, the `node` image without majors; tested.
6. Housekeeping: remaining ADR-0007 references point to ADR-0018 (`ci.yml` comment with `test_plt_009`, `specs/platform/spec.md`, `deploy/compose.yaml`).
Facts found (22 Dec 2026):
- On Docker 29.6.2, a container whose only network is `internal: true` has no route out, no DNS for outside names, and its published port does not answer. So `api` and `web` cannot keep their `127.0.0.1` ports once they are on the internal network: SEC-29 needs `proxy` now (decision below).
- No Docker Official Image exists for Squid; `ubuntu/squid` (Canonical) was rebuilt on 21 Dec, under 7 days. Debian trixie ships `squid` 6.13-2+deb13u4.
- The Gemini OpenAI-compatible endpoint is `https://generativelanguage.googleapis.com/v1beta/openai/` (Google's documentation).
- GitHub's Dependabot documentation does not say how tag suffixes such as `-slim-trixie` are read as versions, nor whether a rule with only a name ignores every update; the first Dependabot run is checked against the rules.
Product owner's review of the first design (22 Dec 2026): build the minimal nginx `proxy` now (PLT-023; plain HTTP on 127.0.0.1; TLS, headers and rate limits stay F2), and:
1. `edge` must give `proxy` no route out (bridge option `enable_ip_masquerade` false, published port kept), and the egress test proves `proxy` cannot connect out, shown on Docker 29.6.2.
2. Every base digest at least 7 days old; show the dates of the Debian digest, the `squid` package and the nginx digest.
3. `NO_PROXY` on `api` for localhost, 127.0.0.1 and every service name, tested.
4. README, `make up`'s printed address and the smoke test use the proxy's address; no 3000/8000 host address left.
Facts found for that review (22 Dec 2026, Docker Desktop, engine 29.6.2):
- `enable_ip_masquerade: "false"` on `edge`: the published port answers (200), but `proxy` still connects to example.com:443 and generativelanguage.googleapis.com:443. Docker Desktop's network layer forwards the traffic without Docker's NAT.
- `gateway_mode_ipv4: isolated` (allowed only with `internal: true`): no route out and no DNS, but the published port does not answer.
- Digests and package: `debian:trixie-20261123-slim@sha256:8aa5a7bf…` created 23 Nov 2026; `nginx:1.30.9-alpine-slim@sha256:21922466…` created 9 Dec 2026; `squid` 6.13-2+deb13u4 uploaded 30 Oct 2026 and served from trixie main.
- Trivy (vulnerabilities; "blocking" = high or critical with a fix): current `cva/api:local` (python 3.12.16-slim-trixie, 19 Dec) 217 findings, 6 with a fix, 0 blocking, 202 MB; python 3.12.16-alpine3.24 (12 Nov) 89, 35 blocking, 100 MB; python 3.12.16-alpine3.25 (18 Dec) 20, 4 blocking. Squid on the 23 Nov Debian digest: 382, 9 blocking (libc6, libssl3t64, libzstd1, login.defs and others); on the 20 Dec digest: 335, 0 blocking.
- Slimmer base: not kept. Both Alpine digests fail the gate; the backend stays on slim-trixie.
Product owner's decisions (22 Dec 2026), approved with them: (1) masquerade off on `edge`; nginx's configuration tested everywhere; a CI-only proof step in the `backend` job on Linux Docker Engine (stop and report if it fails); the Docker Desktop gap recorded as D-24 and in PLT-021. (2) Keep PLT-018's base-image rule; the 20 Dec Debian digest with its dated tag. (3) Slimmer base not kept, accepted; build-order line ticked "tried, not kept (CHG-JG-023)". (4) The no-3000/8000 check excludes `docs/changes/` and `docs/plan/estimates.csv`.
During the build (22 Dec 2026): `nginx:1.30.9-alpine-slim` failed the gate (9 high findings with a fix: BusyBox CVE-2026-124747, CVE-2026-140044 and CVE-2026-38754 in busybox, busybox-binsh and ssl_client 1.37.0-r31; the fix 1.37.0-r35 was built on 17 Dec, under 7 days). Measured alternatives: `nginx:1.30.9-trixie` (21 Dec) 454 findings, 0 blocking, 240 MB; Debian's `nginx` 1.26.3-3+deb13u12 (first published 2 Dec) on the pinned 20 Dec Debian base 295 findings, 0 blocking, 133 MB. Product owner's choice: Debian's `nginx` package, version bumped by hand like `squid`; `proxy` runs as user 33; its health check sends a real `GET / HTTP/1.0` through bash's `/dev/tcp` and needs a 2xx or 3xx status line.
## Spec changes   IDs added / changed / removed
- Added (specs/platform/spec.md): PLT-021 internal networks and the egress proxy (F1e-2); PLT-022 container hardening (F1e-4a); PLT-023 host ports and the `proxy` (F1e-4b).
- Changed: PLT-012 (Dependabot `ignore` rules; `/deploy/egress-proxy` and `/deploy/proxy`; hand-updated `squid` and `nginx` versions); PLT-016 (`HTTPS_PROXY` and `NO_PROXY` allowed; four `.dockerignore` files); PLT-018 (networks, services, ports, `APP_ENV` from the shell, smoke test through `proxy`); PLT-009 (backend job steps 14 to 16, the Linux proof that `proxy` has no way out); PLT-020 (four images); docs/spec-questions.md D-24; references to ADR-0007 in the header, PLT-001, PLT-002, PLT-009, PLT-016, PLT-018 and PLT-019 point to ADR-0018.
- CVA-SPEC.md: no change.
## Tasks          checklist, each ends with a passing test
- [x] Networks, Squid image, configuration, allow-list and the egress test (PLT-021): test_platform_egress.py
- [x] Hardening in Compose and `docker inspect` test (PLT-022): test_platform_hardening.py
- [x] nginx `proxy` (Debian package), single published port, test per `APP_ENV`, no old host addresses (PLT-023): test_platform_host_ports.py
- [x] Slimmer Python base image trial, Trivy counts before and after (not kept: see Request)
- [x] Dependabot `ignore` rules and the two `deploy/` folders, tested (PLT-012): test_platform_dependabot.py
- [x] ADR-0007 references point to ADR-0018 (`ci.yml` comment, `test_plt_009`, spec, `deploy/compose.yaml`)
- [x] `NO_PROXY` on `api`, tested with a real request (PLT-021); `make up` prints the proxy address (PLT-018)
- [x] CI proof step: `proxy` has no way out on Linux Docker Engine (PLT-009 steps 14 to 16, D-24)
- [x] Reviewer findings fixed: nginx error log at `crit` (no request paths), Linux claim narrowed (D-24), PLT-009 "Checked by" wording, stale PLT-020 text, Squid listening wording, real `NO_PROXY` request, change log
- [ ] Owner: watch the first CI run's step 15 (`proxy` has no way out); if it fails on Linux, stop and decide
- [ ] Owner: check the first Dependabot run against the `ignore` rules (tag suffixes are not documented)
- [ ] When ADR-0018 is next superseded, record the D-24 gap in it (build-order.md, F2)
## Proof          tests run, pull request link
- Laptop: Windows 10, Docker Desktop (engine 29.6.2), Node.js 26.15.0, uv 0.13.15, 22 Dec 2026.
- `uv run pytest` in three chunks with coverage appended: 192 passed, 192 passed, 215 passed (599 in all); total coverage 85.96% (gate 80%); domain and application 100.00% (gate 90%); security tools 97.01% (gate 90%).
- `ruff check`, `ruff format --check`, `mypy` (no issues), `lint-imports` (5 contracts kept); `pre-commit run --all-files`: every hook passed (ruff, mypy, lint-imports, frontend eslint, prettier and typecheck, gitleaks, actionlint).
- `make security`: exit 0; four images built and scanned, 0 blocking (886 findings without a fix or below high); Semgrep and Bandit found nothing new; only the 13 existing exceptions.
- Container tests (stack up through `make up`): egress test (direct connection and outside DNS fail; allow-listed tunnel 200; other host and plain HTTP 403; log without path or query), `NO_PROXY` real request, `docker inspect` hardening of all four containers, read-only root, start page only through `127.0.0.1:8080`, ports 3000 and 8000 closed on the host.
- Estimate: paused (F1)
- Pull request: not opened yet
## Review         (added by /explain-diff when a human review is done)
