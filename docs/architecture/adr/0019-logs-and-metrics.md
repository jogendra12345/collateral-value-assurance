# ADR-0019: Logs and metrics
Status: Accepted        Date: 2026-12-23
## Context
CVA-SPEC.md asks for observability that the existing ADRs do not choose a technology for:
- **NFR-9:** structured JSON logs with `request_id`; `/metrics` with latency, job durations, queue depth, LLM latency and errors, and data-quality counts. Tracing and dashboards are [P].
- **SEC-27:** logs never contain report text, quotes, borrower refs, tokens or secrets. coding-standards §4 adds: no passwords or personal data.
- **SEC-89:** alert rules are [P]; now the underlying counters (failed logins, lockouts, audit verification failure, AV detections, authorisation-denied spikes, LLM errors, data-quality rejection spikes, dead-letters) are exposed on `/metrics`.
- **SEC-90, SEC-48** (SHOULD): security events as structured JSON; JSONL export for SIEM.
- **§4.1, §15:** `/metrics` is reachable on the internal network only, with no sign-in.
- **ADR-0004:** queue depth, job durations and the dead-letter count go on `/metrics`.

§8.5 has no row for this decision. docs/architecture/stack-defaults.md proposes "Structured JSON logs; Prometheus-format `/metrics`".

Project constraint (from the product owner, not CVA-SPEC.md): all components must be free to use.
## Options
1. **Standard-library `logging` with one JSON formatter, and `prometheus-client` for `/metrics`** (stack default).
   - Pros:
     - No new library for logs: uvicorn, SQLAlchemy and Alembic already log through `logging`, so one handler covers them all (NFR-9).
     - The formatter writes only a fixed list of fields and drops everything else, so SEC-27 rests on one small, tested piece of code.
     - `prometheus-client` is the reference library for the Prometheus text format: counters, histograms and gauges for NFR-9, SEC-89 and ADR-0004; one registry per app; no dependencies of its own. Apache-2.0 AND BSD-2-Clause, free.
   - Cons:
     - The JSON formatter and the request context are our code and need tests.
     - Metrics are per process (see Decision).
2. **`structlog` for logs, and `prometheus-client`.**
   - Pros: ready-made processors, context binding and JSON rendering (MIT / Apache-2.0).
   - Cons:
     - A new library that still needs a bridge to `logging` for uvicorn and SQLAlchemy: two log paths to keep free of secrets (SEC-27).
     - Its strength is binding any key to any log call, the opposite of a fixed field list.
     - More to pin, scan and update for little gain at this size.
3. **OpenTelemetry SDK for logs and metrics, with its Prometheus exporter.**
   - Pros: one vendor-neutral API and a path to tracing (NFR-9 [P]). Apache-2.0.
   - Cons:
     - Builds toward a [P] item now.
     - Many packages (API, SDK, exporter, instrumentations), each under the 7-day rule, Trivy, pip-audit and Dependabot.
     - Its Python logs API is less settled than its metrics and traces.
     - Still needs the same fixed field list for SEC-27.
## Decision
Option 1: standard-library `logging` with one JSON formatter, and `prometheus-client` for `/metrics`. It is the stack default, meets every constraint above, adds one small free package, and keeps the secret-free log path in one place.

Recorded rules.

**Logs (NFR-9, SEC-27):**
- One JSON object per line on standard output, through one formatter on the root logger. uvicorn runs without its own log configuration and without its plain-text access log.
- Each line has a fixed list of fields; any other field given to a log call is dropped. Every line carries `request_id` while a request is handled (`null` otherwise); `request_id` is made by the API for each request, never taken from the request.
- Timestamps come from the `Clock` port, in UTC (SEC-46).
- Request lines give the matched route's path template, never the raw path or query string.
- **Unhandled errors:** the log line has `error_type` (the exception's class name) and `error_at` (the module and line number where the exception was raised), and never the exception's message, its traceback, source text or variable values.
- No passwords, tokens, secrets, report text, quotes, borrower refs or personal data in any line. Audit events go to the logs through the `AuditSink` port until F4 connects the audit chain (ADR-0014).

**Metrics (NFR-9, SEC-89, ADR-0004):**
- `GET /metrics` in the Prometheus text format, from `prometheus-client`, with the library's default histogram buckets unless a spec sets others.
- Each process has its own metrics. `GET /metrics` on `api` shows only the `api` process. How `worker` and `scheduler` expose job, queue, LLM and data-quality metrics is decided with F7, on the internal network only.
- `/metrics` is served only on the internal network (§4.1): never through `proxy`, and with no sign-in (§15).
- Labels never hold raw paths, IDs, user names or other request data; routes are labelled by their path template.

**Not now ([P]):** tracing, dashboards and alert rules (NFR-9, SEC-89). No OpenTelemetry, and nothing in the Compose `observability` profile yet.
## Consequences
- Easier:
  - One log path for our code and every library, so the SEC-27 tests cover all of it.
  - Prometheus-format metrics fit common tools and the Celery exporters of F7.
  - SEC-90 and SEC-48 can build on the same JSON lines.
- Harder:
  - We own and test the formatter and the request context.
  - Metrics from several processes are scraped separately; `worker` and `scheduler` need their own way to expose metrics (F7).
  - Running several server processes in one container would need `prometheus-client`'s multiprocess mode; today `api` runs one process and scales by replicas (§8.3).
  - Unhandled-error lines give only the type and place, so finding the cause can take a reproduction.
## Affects
NFR-9, SEC-27, SEC-46, SEC-48, SEC-89, SEC-90, §4.1, §15; ADR-0004, ADR-0014; specs/platform/spec.md (PLT-001, PLT-017, PLT-025 to PLT-029 in CHG-JG-024); docs/standards/stack.md
