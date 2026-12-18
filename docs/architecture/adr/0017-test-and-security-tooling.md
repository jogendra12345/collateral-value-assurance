# ADR-0017: Test and security tooling
Status: Accepted        Date: 2026-12-18
## Context
CVA-SPEC.md §8.5 requires test tooling to be decided by ADR. It must cover unit, property-based, integration against real dependencies, contract, API fuzz, browser E2E, accessibility and DAST testing. SEC-61 leaves the security scanning tools to ADR.

docs/architecture/stack-defaults.md proposes:
- **Tests:** pytest, Hypothesis, Testcontainers, Schemathesis, Vitest + Testing Library, Playwright, axe-core, k6, OWASP ZAP.
- **Security:** Semgrep, Bandit, pip-audit, npm audit / OSV-Scanner, gitleaks, Trivy, CycloneDX.
- **Lint, format and types:** ruff, mypy `--strict`, ESLint + Prettier, pre-commit (already implied by ADR-0001, ADR-0002 and ADR-0006).

The gates to cover (§18.1):
- **TST-1:** unit tests; coverage ≥ 90% domain + application, ≥ 80% overall.
- **TST-2:** frontend unit tests; ≥ 70% on logic components.
- **TST-3:** property-based tests.
- **TST-4:** integration, including the full ingestion path against `sim-external`.
- **TST-5:** API fuzz, nightly and non-blocking.
- **TST-6:** adapter contracts.
- **TST-7:** golden, replay in CI and live nightly.
- **TST-8:** LLM evaluation and adversarial.
- **TST-9:** authorisation matrix.
- **TST-10:** upload security.
- **TST-11:** accessibility on S3–S6 and S10.
- **TST-12:** migrations.
- **TST-15:** resilience.
- **TST-16:** egress.
- **TST-18:** DAST baseline, nightly.
- **TST-19:** E2E demo storyline, three times in a row.
- **TST-21:** independent review.
- **TST-22:** audit tamper.
- **TST-23:** concurrency.
- **TST-26:** access logging.
- **TST-27:** simulation fidelity.
- **TST-28:** valuation-domain rules, including a string scan for "forced sale value" / "FSV".

Test names include the requirement ID.

Other requirements:
- **§18.2:** a quality-report command produces one report.
- **§18.3:** no real external services in tests except the nightly live-LLM golden run; flaky tests quarantined with a ticket within 24 h.
- **§18.4:** the demo-ready definition.
- **ENG:** strict typing (ENG-1, ENG-2); complexity ≤ 10 (ENG-3); layer contracts (ENG-7); pre-commit lint/format/types/secret scan (ENG-11).
- **CI order (§19):** blocking on every pull request and `main`; DAST, API fuzz and live-LLM golden run nightly.
- **Supply chain:**
  - SEC-60: hash-pinned lock files and automated dependency-update pull requests.
  - SEC-61: SAST, dependency vulnerabilities, secrets, image and configuration scanning, and a licence check.
  - SEC-62: build fails on critical/high findings unless a documented, time-boxed exception exists.
  - SEC-63: SBOM per deployable image.
- **Performance:** NFR-1 and NFR-4 are measured and recorded in a performance report.

Earlier decisions:
- Python 3.12 with `uv` (ADR-0002); PostgreSQL (ADR-0003); Celery + Redis (ADR-0004); SeaweedFS (ADR-0005); Next.js (ADR-0006).
- Compose, nginx and Squid; CI on GitHub Actions Linux runners (ADR-0007).
- Replay and fake LLM providers; the Gemini free tier only in the nightly live run (ADR-0009).
- `sim-external` (ADR-0011); audit chain (ADR-0014); Tink, with crypto tests in Linux containers (ADR-0015); `eicar_stub` (ADR-0016).

The default leaves three SEC/§18 items without a tool: a licence check (SEC-61), automated dependency-update pull requests (SEC-60) and the quality report (§18.2). The repository is public on GitHub, so GitHub Actions minutes on standard runners are free.

Project constraint (from the product owner, not CVA-SPEC.md): all components must be free to use.
## Options
1. **Stack default with the gaps filled: Trivy licence scanning, Dependabot, and our own quality-report script; k6 left out.**
   - Pros: covers every TST and SEC gate; standard tool for each job; all free (MIT, Apache-2.0, BSD, MPL-2.0, LGPL).
   - Cons:
     - Many tools to configure and run.
     - Overlapping dependency scanners (pip-audit, OSV-Scanner, Trivy).
     - Semgrep registry rules are under Semgrep's own rules licence (internal use allowed).
2. **Smaller, Trivy-centred security set:** Trivy for dependencies, secrets, licences, configuration, images and SBOM; Semgrep CE, Bandit; gitleaks for pre-commit.
   - Pros: fewer tools, less duplication, faster CI, one severity policy.
   - Cons: more reliance on one tool, with no second dependency scanner.
3. **GitHub-native security (CodeQL, secret scanning, Dependabot alerts) with Option 1's test tools.**
   - Pros: built into GitHub with good alert handling; free for public repositories.
   - Cons: becomes paid (GitHub Advanced Security) if the repository is made private; ties security gates to GitHub.
## Decision
Option 1: the stack-default tools, with the three gaps filled and k6 left out. It meets every §18.1 gate and SEC-60 to SEC-63 with standard, free tools.

**Test tools:**
| Gate | Tool |
|---|---|
| TST-1 unit, coverage | pytest, pytest-cov (coverage.py); thresholds enforced in CI |
| TST-2 frontend unit | Vitest + Testing Library, with Vitest coverage; threshold enforced |
| TST-3 property-based | Hypothesis |
| TST-4 integration, TST-12 migrations, TST-22 audit tamper, TST-23 concurrency | pytest + Testcontainers (PostgreSQL, Redis, SeaweedFS) and a running `sim-external` |
| TST-5 API fuzz | Schemathesis against the generated OpenAPI document (nightly, non-blocking) |
| TST-6 adapter contract, TST-27 simulation fidelity | pytest port-contract suites run against `simulated_*` adapters and `prod_*` stubs; Schemathesis / schema checks against `sim-external` |
| TST-7 golden, TST-8 LLM evaluation | pytest with the replay provider in CI; the live Gemini run only in the tagged nightly job (ADR-0009) |
| TST-9 authorisation, TST-26 access logging | pytest, generated from the role → permission table (ADR-0013) |
| TST-10 upload security | pytest with a committed malicious-file corpus and `eicar_stub` (ADR-0016) |
| TST-11 accessibility | Playwright + axe-core on S3–S6 and S10 |
| TST-15 resilience | pytest with the fake LLM and the `sim-external` chaos profile |
| TST-16 egress | a test inside the Compose stack that every outbound attempt except the allow-listed host is refused by Squid |
| TST-18 DAST | OWASP ZAP baseline scan (nightly) |
| TST-19 E2E | Playwright running the §20 storyline in replay mode |
| TST-28 domain rules | pytest, including a string scan of UI strings and export templates for "forced sale value" / "FSV" |
| NFR-1, NFR-4 timings | pytest-based timing runs recorded in the performance report |

k6 is not used: there is no load-test requirement in this version. It is added by a new ADR if a load target appears.

**Lint, format and types:**
- ruff (lint and format, including the ENG-3 complexity limit), mypy `--strict` on domain, application and ports (ENG-1), import-linter (ENG-7, ADR-0001, ADR-0011).
- ESLint + Prettier with strict TypeScript (ENG-2).
- All run in pre-commit and CI (ENG-11).

**Security tools (SEC-61):**
| Scan | Tool |
|---|---|
| SAST | Semgrep Community Edition (with Opengrep as a drop-in if the rules licence becomes a problem) and Bandit (Python) |
| Dependency vulnerabilities | pip-audit (Python, from the `uv` lock file) and OSV-Scanner (Python and npm lock files) |
| Secrets | gitleaks in pre-commit and CI, including history |
| Images and configuration | Trivy (images, Dockerfiles, Compose and other configuration) |
| Licences | Trivy licence scanning with a configured allow-list. AGPL/GPL libraries imported into our code fail the check; GPL/AGPL services run unmodified (Redis, Squid, ClamAV) are listed as accepted, with the ADR that accepted them |
| SBOM (SEC-63) | CycloneDX, one SBOM per deployable image, kept as a build artifact |

**Supply chain (SEC-60, SEC-62):**
- Lock files are hash-pinned (`uv` for Python, the npm lock file with integrity hashes for the frontend).
- Dependabot opens dependency-update pull requests for Python, npm, Docker base images and GitHub Actions.
- Third-party GitHub Actions are pinned to commit SHAs.
- Every scanner fails the build on critical or high findings. Exceptions live in one file in the repository, each with an owner, reason, scope and expiry date. An expired exception fails the build again.

**Quality report (§18.2):** a small script of our own, run by `make quality`, combines the tools' JSON outputs into one report:
- golden scoreboard
- coverage
- security scans by severity
- authorisation matrix
- accessibility
- latest DAST and API-fuzz results
- open exceptions

**CI layout (§19):**
- Blocking on every pull request and `main`, in the §19 order.
- Nightly: ZAP, Schemathesis, the live-LLM golden run and the real-ClamAV EICAR check (ADR-0016).
- No test calls a real external service except the tagged nightly live-LLM run (§18.3).
- Flaky tests are quarantined with a ticket within 24 h (§18.3).
## Consequences
- Easier:
  - Every gate has a named, free tool.
  - The quality report gives the product owner one view.
  - Matrix and access-logging tests are generated from the same permission table as the code.
  - Licence problems are caught automatically.
- Harder:
  - Many tools: CI configuration, run time and a severity threshold per tool. Duplicate dependency findings between pip-audit, OSV-Scanner and Trivy must be triaged once.
  - The full-stack jobs (Compose up, E2E, egress, accessibility) are the slowest. They run on GitHub-hosted runners, which are free for this public repository. If the repository becomes private, minute limits apply and a self-hosted runner may be needed.
  - Semgrep's registry rules are under Semgrep's own licence (internal use allowed); Opengrep is the fallback.
  - The quality-report script is our own code to maintain.
  - The repository is public. Secret scanning (gitleaks in pre-commit and CI) and the rule that only synthetic data is ever committed (§11) are essential.
- Load testing is not covered; it needs a new ADR if a load target is added.
## Affects
§8.5, §11, §18.1–18.4, §19; TST-1 to TST-12, TST-15, TST-16, TST-18, TST-19, TST-21, TST-22, TST-23, TST-26, TST-27, TST-28; SEC-60, SEC-61, SEC-62, SEC-63; ENG-1, ENG-2, ENG-3, ENG-7, ENG-11; NFR-1, NFR-4. Related: ADR-0001, ADR-0002, ADR-0006, ADR-0007, ADR-0009, ADR-0011, ADR-0013, ADR-0014, ADR-0015, ADR-0016. Specs: no module specs exist yet (specs/ is empty); every module spec's tests use these tools. Also docs/standards/stack.md (test and security tooling entries), docs/standards/coding-standards.md (lint, type and test settings) and .github/workflows/ci.yml (the CI jobs).
