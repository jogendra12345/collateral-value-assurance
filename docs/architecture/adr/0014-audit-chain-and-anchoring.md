# ADR-0014: Audit chain and anchoring
Status: Accepted        Date: 2026-12-18
## Context
CVA-SPEC.md lists "audit chain + anchoring" among the ADRs for this version (§8.5, ENG-13). docs/architecture/stack-defaults.md has no default for it.

The spec fixes the requirements (§17.5):
- **Append-only:** `audit_log` is append-only; the runtime database role can only insert and read it, and update, delete and truncate are revoked (SEC-20).
- **Hash chain:** `row_hash = sha256(prev_hash ‖ canonical_json(row))`, with inserts serialised (SEC-21). `audit_log` has `seq` (monotonic), `category`, `actor_id`, `action`, `entity`, `entity_id`, `before`, `after`, `ip`, `request_id`, `occurred_at`, `prev_hash`, `row_hash` (§9).
- **Categories:** `change` (every state change), `security` (security events), `access` (reads and downloads of reports, pages and originals, loan data; every export) (SEC-22).
- **Anchoring (SEC-23):**
  - hourly and on-demand anchor records (seq, head hash, time), stored in `audit_anchor` (`seq_upto`, `head_hash`, `written_at`, `export_object_key`)
  - exported as a downloadable JSONL anchor file, intended for forwarding to an independent store
  - `/audit/verify` checks the chain against an anchor file supplied from outside the database
  - independent WORM/SIEM anchoring is [P]
- **Display:** the verification result is shown on S10 (SEC-24). S10 is a read-only audit list with filters, for the Auditor only (§13.2, §4.1); `/audit/verify`, `/audit/anchors` and `/audit/anchors/export` are for Auditor and Admin (§4.1).
- **Related security rules:**
  - timestamps in UTC through the `Clock` port (SEC-46)
  - audit payloads redacted per SEC-27; retention configurable, default no purge (SEC-47)
  - JSONL export for SIEM, SHOULD and on the cut list (SEC-48)
  - the `AuditSink` port (§8.2)
  - security events from authentication (ADR-0013)
- **Tests:**
  - TST-22: modify, delete or reorder rows, and a full-chain rewrite as database superuser, are all detected (by the chain or by the external anchor file).
  - TST-23: the audit chain stays consistent under parallel writes.
- **Demo:** step 7 shows the access entries and audit verification green (§20).

Earlier decisions:
- ADR-0001: ports and adapters, pure domain.
- ADR-0003: PostgreSQL with separate DDL/DML roles; append-only audit role; serialised chain inserts.
- ADR-0004: Celery beat as the single scheduler.
- ADR-0005: SeaweedFS object storage.
- ADR-0013: security events.

Project constraint (from the product owner, not CVA-SPEC.md): all components must be free to use.
## Options
1. **Chain computed in the application, in the same transaction as the change; anchors exported to object storage.**
   - Pros:
     - Meets SEC-20 to SEC-24, TST-22 and TST-23 with components we already run.
     - Every audit entry commits atomically with its change.
     - Plain-Python chain logic is easy to property-test.
     - Writer and verifier share one canonical-JSON function.
     - Free.
   - Cons:
     - Audit inserts are serialised on one lock (throughput limit).
     - Full verification from seq 1 slows as the log grows.
     - A rewrite between two anchors is caught only by the chain itself.
2. **Chain computed in the database by a PL/pgSQL `BEFORE INSERT` trigger.**
   - Pros: no application path can skip hashing; serialisation in the database.
   - Cons:
     - Canonical JSON would come from PostgreSQL's `jsonb` text form, which is not a standard; the verifier must reproduce it exactly.
     - Harder to property-test.
     - Ties the audit design more tightly to PostgreSQL.
3. **Separate tamper-evident store (for example immudb).**
   - Pros: cryptographic proofs built in.
   - Cons:
     - A new database container (NFR-7, SEC-62).
     - Audit no longer in the same transaction as the change.
     - The spec defines `audit_log` and `audit_anchor` as our tables (§9).
     - Independent anchoring is [P].
## Decision
Option 1: the hash chain is computed in application code behind the `AuditSink` port, written in the same database transaction as the change it records. Anchors are written hourly and on demand to `audit_anchor` and exported as a JSONL file to object storage. It meets every §17.5 requirement and both tests with the PostgreSQL, Celery and SeaweedFS already chosen, keeps audit atomic with business changes, and keeps the chain logic testable.

Recorded rules.

**Write path (SEC-22):**
- `change` entries are written by the `AuditSink` adapter in the same database transaction as the state change, so a change never commits without its entry.
- `security` entries (ADR-0013) and `access` entries (reads and downloads of reports, pages and originals, loan data; every export) are written in their own transaction when the event happens.
- `actor_id` always comes from the session (SEC-17). `occurred_at` comes from the `Clock` port in UTC (SEC-46).

**Redaction (SEC-47):**
- `before` and `after` payloads never contain report text, quotes, borrower refs, tokens or secrets (SEC-27). They hold IDs, field names and non-sensitive values only.
- Redaction is applied before hashing, so the chain covers exactly what is stored.

**Serialisation and `seq` (SEC-21, TST-23):**
- Each insert locks a one-row `audit_chain_head` table (head `seq`, head hash) with `SELECT … FOR UPDATE`, sets `seq` to head + 1, computes the hash, inserts the row and updates the head, all in one transaction.
- This gives a gap-free `seq`. A PostgreSQL sequence is not used, because a rolled-back insert would leave a gap that looks like a deletion.
- The head table is a convenience only; verification never trusts it.

**Hash (SEC-21):**
- `canonical_json(row)` is RFC 8785 (JSON Canonicalization Scheme), via the `rfc8785` library (Apache-2.0).
- The row covers every `audit_log` column except `row_hash`, including `seq` and `prev_hash`.
- Decimals, timestamps and UUIDs are stored as strings in the canonical form, so the hash never depends on number formatting.
- The hash input is the 32 raw bytes of `prev_hash` followed by the UTF-8 bytes of the canonical JSON. Because `prev_hash` has a fixed length, `‖` is unambiguous.
- The first row's `prev_hash` is 32 zero bytes.
- Hashes are stored as lowercase hex.
- One pure domain function computes the hash and is used by both the writer and the verifier.

**Append-only (SEC-20):**
- The runtime role has INSERT and SELECT on `audit_log` and `audit_anchor`, and UPDATE, DELETE and TRUNCATE are revoked (ADR-0003).
- As a second guard, triggers reject UPDATE, DELETE and TRUNCATE on both tables for every role.
- Only migrations (the DDL role) can change the triggers.

**Anchoring (SEC-23):**
- Celery beat queues an anchor job hourly (ADR-0004). On-demand anchoring queues the same job.
- The job reads the current head, inserts an `audit_anchor` row (`seq_upto`, `head_hash`, `written_at`) and writes the anchor as a line to the JSONL anchor file in object storage (ADR-0005), recording its `export_object_key`.
- Creating an anchor is itself an audited `change` event.
- The anchor file contains only seq numbers, hashes and times, with no business data.
- `/audit/anchors/export` downloads the file. It is restricted to Auditor and Admin (§4.1) and access-logged (SEC-22).

**Verification (SEC-23, SEC-24, TST-22):**
1. Recompute the chain from `seq` 1, checking that `seq` has no gaps, that every `prev_hash` equals the previous `row_hash`, and that every `row_hash` matches its recomputed value.
2. Check every anchor in the anchor file read from object storage, which is outside the database, against the recomputed hash at that `seq`.
3. A database-only rewrite of the whole chain, even by a superuser, fails step 2.

- The result (pass or fail, first failing `seq`, anchors checked, time) is stored and shown on S10.
- Verification runs on request through `/audit/verify` (Auditor, Admin) and after each anchor job.
- Each verification is audited.

**Retention (SEC-47):**
- Retention is configurable, default no purge. No purge is implemented in this version.
- Any later purge needs its own design: it must keep the chain verifiable from an anchor.

**SIEM export (SEC-48, SHOULD):**
- If built, a JSONL export of audit entries, redacted as above. It is first in line to be cut under §21.
## Consequences
- Easier:
  - Every state change has an audit entry or none at all; there is no partial state.
  - Tamper detection covers row changes, deletions and reordering (chain) and full rewrites (external anchor file).
  - Chain logic is a pure function with property-based tests: any change to a field, any deletion and any reordering must fail verification.
  - No new components.
- Harder:
  - Audit inserts are serialised on one lock. This is acceptable at demo volume, but frequent `access` events (for example, every page image view) add contention and must be measured.
  - Full verification from `seq` 1 grows with the log. This is acceptable at demo scale; verifying from the last trusted anchor is a later optimisation.
  - A rewrite between two anchors (up to one hour) is caught only by the chain, not by the anchor file. Independent WORM/SIEM anchoring is [P] (§17.14).
  - The anchor file in object storage is outside the database but inside the same deployment. An attacker with both database and object-store access could defeat it, which is why forwarding it to an independent store is intended (SEC-23).
- Open point: SEC-23 says the anchor file is "supplied from outside the database", but `/audit/verify` is a `GET`. This ADR reads the exported file from object storage. Whether that meets the intent, or the auditor must upload a file (a new route and a spec change), is raised in docs/spec-questions.md.
## Affects
§4.1, §8.2, §9 (`audit_log`, `audit_anchor`), §13.2 (S10), §17.5, §17.14, §20; SEC-17, SEC-20, SEC-21, SEC-22, SEC-23, SEC-24, SEC-27, SEC-46, SEC-47, SEC-48; DP8; ENG-13; TST-22, TST-23. Related: ADR-0001, ADR-0003, ADR-0004, ADR-0005, ADR-0013. Specs: no module specs exist yet (specs/ is empty); the future platform/audit spec (audit chain, anchoring, S10) and every module spec that changes state or reads reports, pages, originals or loan data follow these rules. Also docs/spec-questions.md (verify-input question) and docs/standards/stack.md (audit entry).
