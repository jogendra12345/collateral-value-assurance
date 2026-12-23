# CHG-JG-024: F2 PR 1, follow-ups and backend plumbing (F2a, F2b)          Status: Done
## Request        what was asked
Product owner, 23 Dec 2026: F2 PR 1 of 4, fast mode. Branch `feat/f2-pr1-plumbing`. Estimate: off (branch).
1. F2a-1: ruff `extend-immutable-calls` for `fastapi.Depends` (PLT-005); Pydantic mypy plugin (PLT-006). F2a-2: `httpx` → `httpx2`, hash-locked.
2. F2b-1 `Clock` in UTC, system and fixed adapters, naive times refused (SEC-46). F2b-2a structured JSON logs with `request_id`, never tokens or secrets (NFR-9, SEC-27). F2b-2b `AuditSink` adapter to the JSON logs, no passwords or tokens (SEC-27). F2b-3a RFC 9457 errors with `request_id`, no traces (§15, SEC-54). F2b-3b strict request validation (SEC-50). F2b-4 `/metrics` on `api`, internal network only, not through `proxy` (NFR-9).
3. `docs/plan/build-order.md` (plan only): estimates paused from F2; F2 in 4 pull requests; tick F2c-1, F2c-3a, F2c-3b, F2d-1 after PR #34 (CHG-US-003), F2d-1 checked against §9; `audit_chain_head` owned by JG; the report tables piece and its waits removed; new waits; the F1 exit line moved under F1.
No login, session or password code. No suppressions; exact pins and the 7-day rule.

Approved 23 Dec 2026 with decisions and corrections:
- Decisions: (1) logs and metrics decided in ADR-0019 (option 1); (2) `ip` is not written to the JSON logs; (3) the F2c-2 fallback stays; (4) replaced by G below.
- A. `method` is one of seven HTTP methods, otherwise `OTHER`, in logs and metrics (PLT-025, PLT-029).
- B. Strict mode refuses UUID, date, datetime, Decimal and enum as JSON strings; a shared field type comes with the first body that needs one; `StrictModel` is never loosened; path and query parameters with their first routes (PLT-028).
- C. Fixed `event` texts in `cva` code; loggers outside `cva` and `uvicorn` at `WARNING` and above; the startup refusal as a JSON line (PLT-025).
- D. `request_failed` has `error_type` and `error_at` (PLT-025, PLT-027).
- E. The error mapper keeps the HTTP error's headers (PLT-027).
- F. `pydantic==2.14.4` a direct runtime dependency (PLT-001, PLT-028).
- G. F4 split into F4a (audit chain, no wait on F7) and F4b (anchoring, waits for F7); G5 built against `AuditSink` after F2 PR 1, finished after F4a (build-order.md).
- H. Usernames typed at login never go to the JSON logs (PLT-026).
- I. F2c-1, F2c-3b, F2c-3a and F2d-1 each appear once in build-order.md.
- J. ADR-0019 cited in the header, PLT-001, PLT-025 and PLT-029.

New packages (coding-standards §7):
- `httpx2==2.18.1` (development; BSD-3-Clause; 7 Dec 2026): Starlette's test client warns when it gets `httpx` instead. New with it: `httpcore2==2.18.1` (BSD-3-Clause, 7 Dec 2026) and `truststore` (MIT; 0.10.5 of 12 Oct 2026). `httpx` is removed.
- `prometheus-client==0.27.0` (runtime; Apache-2.0 AND BSD-2-Clause; 15 Dec 2026): Prometheus text format for `/metrics` (stack-defaults.md: "Prometheus-format `/metrics`"); a histogram by hand would be more code to own.
- `pydantic==2.14.4` (runtime; MIT): already locked through FastAPI, now direct (correction F). The Pydantic mypy plugin is part of it.
## Spec changes   IDs added / changed / removed
- specs/platform/spec.md:
  - Added: PLT-024 Clock in UTC, PLT-025 structured JSON logs, PLT-026 audit events to the JSON logs, PLT-027 RFC 9457 errors, PLT-028 strict request validation, PLT-029 metrics.
  - Changed: PLT-001 (dependencies), PLT-003 (`Clock` and `AuditSink` methods), PLT-005 (`extend-immutable-calls`), PLT-006 (Pydantic plugin), PLT-017 (`httpx2`, `/metrics` route, three routes).
- docs/architecture/adr/0019-logs-and-metrics.md (new, Accepted) and docs/standards/stack.md row.
- No table, view or function changes.
## Tasks          checklist, each ends with a passing test
- [x] F2a-1 ruff `extend-immutable-calls` for `fastapi.Depends`; test: `Depends` default passes, a call to an ordinary function is `B008` (PLT-005)
- [x] F2a-1 Pydantic mypy plugin with the three settings; test: `model_construct` misuse caught, and not caught on a copy without the plugin (PLT-006)
- [x] F2a-2 `httpx2==2.18.1` replaces `httpx`, hash-locked; test: dependency list, `uv lock --check` (PLT-001, PLT-017)
- [x] F2b-1 `Clock.now()`, `as_utc`/`NaiveTime`, `SystemClock`, `FixedClock`, wiring; tests: UTC, offsets, naive refused (PLT-024)
- [x] F2b-2a JSON logs: fixed fields, fixed events, method label, `error_type`/`error_at`, request id, level floor on the handler, startup refusal as JSON; tests in test_platform_logs.py and test_platform_plumbing_edges.py (PLT-025)
- [x] F2b-2b `AuditEvent`, `AuditSink.record`, `LogAuditSink` without `ip`; tests (PLT-026)
- [x] F2b-3a RFC 9457 mapper with headers kept, 500 without internals; tests (PLT-027)
- [x] F2b-3b `StrictModel`, every body strict; tests (PLT-028)
- [x] F2b-4 `/metrics` with `prometheus-client==0.27.0`, per-app registry, bounded labels; tests; container test written (PLT-029)
- [x] PLT-003 ports test checks each port's exact members; PLT-004 wiring sentence; `engine.py` log line is a fixed event
- [x] build-order.md: estimates paused, F2 in 4 pull requests, PR #34 ticks, F4a/F4b, waits, shared database
- [x] ADR-0019 and the stack.md row
- [x] Spec question Q-14 (§15 OpenAPI in `dev` versus PLT-017), raised by the reviewer agent
- [x] Container tests (PLT-025 api logs, PLT-029 inside/outside the stack, PLT-018/PLT-023 with the new 404 body)
## Proof          tests run, pull request link
- Estimate: off (branch)
- 23 Dec 2026, laptop, in `backend/`:
  - `uv run ruff check src tests tools`: no issues; `uv run ruff format --check src tests tools`: 94 files already formatted
  - `uv run mypy`: no issues; `uv run lint-imports`: 5 kept, 0 broken
  - `uv lock --check` and `uv sync --locked` with uv 0.13.15 (the CI version): pass; only `httpx`/`httpcore` removed and the five new packages added
  - `uv run pytest -m "not container" --cov-append` in three chunks: 184 + 230 + 401 passed, 0 failed; combined coverage 90.60%
  - `uv run pytest -m container --cov-append tests`: 358 passed; 14 stack tests stopped in setup because host port 8080 was held by another program; combined coverage 93.53%
  - The 14 stack tests again once 8080 was free: `14 passed, 10 deselected in 143.95s`
- Agents: reviewer (11 findings, 10 fixed, Q-14 raised); tester round 1 (one bug, the level floor, fixed), round 2 PASS; code-reviewer PASS with 4 nits, left open
- Pull request: not opened yet
## Review         (added by /explain-diff when a human review is done)
