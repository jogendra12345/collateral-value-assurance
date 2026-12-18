# ADR-0004: Job queue and scheduler
Status: Accepted        Date: 2026-12-18
## Context
CVA-SPEC.md §8.5 requires the job queue to be decided by ADR. The job queue must:
- carry JSON-only payloads with IDs, never data or code (SEC-81)
- support retries, dead-letter and an idempotency key per job
- resume jobs after a restart

Other requirements that shape the choice:
- **Long-running work:** always in `worker` through the `JobQueue` port; the API returns `202` + `job_id`; exponential backoff; dead-letter after N attempts (§8.4).
- **Scheduler:** a single `scheduler` instance runs scheduled jobs such as hourly audit anchoring (SEC-23) and refreshes (§8.3).
- **Queue component:** also holds rate-limit counters and a short-lived cache (§8.3, SEC-13, SEC-55).
- **Job table:** `job` has `idempotency_key`, `attempts`, `status`, `progress_pct`, `error` and `dead_lettered` (§9).
- **Authentication:** the queue is authenticated per service (SEC-82).
- **Worker limits:** parsing and OCR only in `worker`, with a timeout and memory limit per job (SEC-33).
- **Concurrency:** processing the same report twice at the same time gives one identical result (TST-23).
- **Metrics:** queue depth and job durations on `/metrics` (NFR-9).
- **Shutdown:** graceful shutdown and job resumption (NFR-10).
- **Performance and footprint:** end-to-end time (NFR-1) and running on one demo laptop (NFR-7).

Earlier decisions: hexagonal modular monolith with `api`, `worker` and `scheduler` processes (ADR-0001); Python 3.12 (ADR-0002); PostgreSQL 16 (ADR-0003).

Project constraint (from the product owner, not CVA-SPEC.md): all demo technology must be free to use (open source or free tier).
## Options
1. **Celery + Redis, JSON serializer only; Celery beat as the single scheduler** (stack default).
   - Pros:
     - JSON-only serialisation rejects pickle (SEC-81).
     - Exponential backoff with jitter via `autoretry_for`.
     - `acks_late` + `reject_on_worker_lost` resume interrupted jobs (NFR-10).
     - Soft and hard time limits per task, and memory recycling per worker child (SEC-33).
     - Celery beat runs as one scheduler instance (§8.3).
     - One Redis serves as broker, rate-limit counters and cache (§8.3).
     - Redis ACL users per service (SEC-82).
     - Mature Prometheus exporters (NFR-9).
     - Free: Celery is BSD-3; Redis 8 is AGPL-3.0, used unmodified as a separate service.
   - Cons:
     - No built-in dead-letter queue on the Redis broker.
     - Idempotency is not provided by Celery.
     - The Redis visibility timeout must exceed the longest job, or an unacknowledged task is delivered again.
     - Large library with weak typing.
2. **Postgres-backed queue (Procrastinate, MIT) with its built-in periodic tasks.**
   - Pros: no separate broker; a job is queued in the same transaction as its report; JSON payloads, retries, and resumption via `SKIP LOCKED`.
   - Cons:
     - §8.3 still needs somewhere for rate-limit counters and cache, so either Postgres takes them or Redis is still run.
     - Smaller community and less metrics tooling.
     - Extra database load during ingestion and OCR bursts (NFR-4).
3. **Dramatiq + Redis/Valkey, with APScheduler as the scheduler.**
   - Pros: simpler than Celery; built-in dead-letter queue; JSON default; built-in backoff; Prometheus middleware.
   - Cons:
     - No built-in scheduler, so APScheduler needs its own single-instance process and lock.
     - Dramatiq is LGPL-3.0.
     - Smaller community than Celery.
## Decision
Option 1: Celery with Redis as broker, using the JSON serializer only, and Celery beat as the single scheduler. It meets every CVA-SPEC.md §8.5 job-queue constraint. One Redis also covers the rate-limit and cache roles in §8.3. All components are free to use. It is the default in docs/architecture/stack-defaults.md, and no constraint gave a reason to depart from it.

Recorded rules:
- **Payloads:** JSON only (`task_serializer`, `result_serializer` and `accept_content` set to JSON). Payloads carry IDs only (job ID, entity ID), never report text, data or code (SEC-81).
- **Idempotency:** each job has an `idempotency_key`, unique in the `job` table (PostgreSQL). A repeated request returns the existing job. Work on one report is serialised so concurrent runs give one identical result (TST-23).
- **Retries:** exponential backoff with jitter; the maximum attempts and backoff values come from configuration (ENG-6).
- **Dead-letter:** after the configured maximum attempts, the job is marked `dead_lettered = true` with its error, and is not retried. The dead-letter count is exposed on `/metrics` (NFR-9, SEC-89 counters).
- **Resumption:** `acks_late` and `reject_on_worker_lost` are on. Tasks are idempotent so a redelivery is safe. The Redis visibility timeout is configured above the longest job time limit (NFR-10).
- **Limits:** soft and hard time limits per task and a memory limit per worker child, all from configuration (SEC-33).
- **Scheduler:** Celery beat runs as exactly one instance (§8.3) and only enqueues jobs. Work runs in `worker`.
- **Security:** Redis requires authentication with ACL users per service (SEC-82) and sits on the internal network only (§8.3, SEC-29).
- **Boundaries:** Celery and Redis are used only in adapters and interfaces behind the `JobQueue` port (ADR-0001). The `job` table in PostgreSQL is the source of truth for job status and progress.
## Consequences
- Easier:
  - Mature, well-documented retries, time limits and scheduling.
  - One extra component (Redis) covers broker, rate limits and cache.
  - Swapping the queue later touches only the `JobQueue` adapter.
- Harder:
  - Dead-letter handling and idempotency are our own code on the `job` table, and must be covered by tests (TST-4 integration, TST-23 concurrency).
  - The visibility timeout and the task time limits must be kept consistent in configuration.
  - Celery's weak typing means its use stays in adapters and interfaces, outside mypy `--strict` scope (ENG-1).
- Redis is a single instance in this version; HA is [P] (§8.3). If it is lost, queued messages are lost, but the `job` table keeps status, so unfinished jobs can be found and re-enqueued.
- Licence: Redis 8 is AGPL-3.0. It is used unmodified as a separate service, so our code is not affected. If a bank requires a permissive licence, Valkey (BSD-3) is a drop-in replacement with no code change.
## Affects
§8.3, §8.4, §8.5, §9 (`job`); SEC-13, SEC-23, SEC-29, SEC-33, SEC-55, SEC-81, SEC-82, SEC-89; ENG-1, ENG-6; TST-4, TST-23; NFR-1, NFR-7, NFR-9, NFR-10. Related: ADR-0001, ADR-0002, ADR-0003. Specs: no module specs exist yet (specs/ is empty); future specs that run background work (M1 intake/extraction, ingestion, M6 scorecard refresh, platform audit anchoring) follow these job rules. Also docs/standards/stack.md (job queue and scheduler entry).
