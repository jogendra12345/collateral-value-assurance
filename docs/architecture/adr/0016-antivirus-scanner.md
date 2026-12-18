# ADR-0016: Antivirus scanner
Status: Accepted        Date: 2026-12-18
## Context
CVA-SPEC.md §8.5 requires the antivirus scanner to be decided by ADR. The constraint: a real scanner in the demo environment, and a test-signature stub in dev/CI (SEC-31). docs/architecture/stack-defaults.md proposes ClamAV (demo environment) with an `eicar_stub` adapter for dev/CI.

Requirements:
- **Scanning:** every upload is scanned through the `AVScanner` port before processing; detections are quarantined, audited and the user is informed (SEC-31).
- **Order:** the upload security pipeline (SEC-30 to SEC-35) completes before any parsing (FR-1-2).
- **Tests:** an antivirus test file is rejected or quarantined (TST-10), as part of the malicious-file corpus (SEC-35).
- **Runtime component:** `av` is required in the demo environment (§8.3).
- **Upload size:** up to 50 MB and 150 pages, streamed (FR-1-1).
- **Egress:** no egress except the allow-listed LLM endpoint (NFR-8, SEC-56, TST-16).
- **Install time:** clean install + first ingestion ≤ 10 min on one demo laptop (NFR-7).
- **Images:** minimal, non-root, read-only images with health checks and resource limits (SEC-64); image scanning and an SBOM (SEC-61, SEC-63).
- **Demo features:** demo-only features disabled unless `APP_ENV=demo` (SEC-88).
- **Determinism:** deterministic demo (DP9).

Earlier decisions:
- ADR-0004: Celery workers with retries and dead-letter.
- ADR-0005: quarantine is a separate bucket/prefix the pipeline never reads.
- ADR-0007: `av` is a Compose profile; internal networks; CI on Linux runners.
- ADR-0008: the order is magic bytes and size → AV → pikepdf structural check → PDFium; parsing runs in worker child processes.
- ADR-0014: security events are audited.
- ADR-0015: objects are stored encrypted.

Two points need settling for ClamAV:
1. Its updater (`freshclam`) downloads signatures from the internet at runtime, which NFR-8 does not allow.
2. clamd's default stream limit (`StreamMaxLength`, 25 MB) is below the 50 MB upload limit.

Project constraint (from the product owner, not CVA-SPEC.md): all components must be free to use.
## Options
1. **ClamAV (`clamd` container) with signatures baked into the image at build time; `eicar_stub` for dev/CI** (stack default).
   - Pros: a real, widely used scanner; free (GPL-2.0, used unmodified as a separate service); no runtime egress (NFR-8); matches SEC-31; reproducible, scannable image.
   - Cons:
     - About 1.5–2 GB RAM and a signature-loading delay at startup (NFR-7).
     - Signatures only as fresh as the last image build.
     - Weaker PDF-malware coverage than commercial engines.
2. **ClamAV with `freshclam` at runtime and the signature host on the Squid allow-list.**
   - Pros: always-current signatures without rebuilds.
   - Cons:
     - Breaks NFR-8/SEC-56 as written, so it needs a spec change.
     - More egress to justify.
     - Less deterministic (DP9).
3. **YARA rules only, no antivirus engine.**
   - Pros: light, fast, offline, our own rules.
   - Cons: a pattern matcher, not an antivirus scanner; fails SEC-31.
## Decision
Option 1: ClamAV's `clamd`, run unmodified in its own container on the internal network, with virus signatures baked into the image at build time; and an `eicar_stub` adapter for dev and CI. It meets SEC-31 with a real, free scanner, keeps NFR-8 intact by having no runtime egress, and is the stack default.

Recorded rules.

**Image and signatures:**
- The `av` image is built in CI, where internet access is allowed. `freshclam` runs only during the build, so the signature database is inside the image.
- At runtime `freshclam` is disabled and the container has no egress (NFR-8).
- The image is rebuilt on a schedule (nightly CI) to refresh signatures, and the signature version is recorded in the image labels and shown in the health output.
- The image follows SEC-64 (non-root, read-only root filesystem except clamd's working directory, resource limits, health check) and is scanned with an SBOM like every image (SEC-61, SEC-63).

**Limits:**
- clamd's `StreamMaxLength`, `MaxFileSize` and `MaxScanSize` are set above the upload limit (FR-1-1, 50 MB) from configuration.
- A file that exceeds a scan limit is treated as a scan error, never as clean.

**Client:**
- The `AVScanner` adapter for ClamAV is a small client of our own. It streams the decrypted upload (ADR-0015) to `clamd` over TCP on the internal network using the `INSTREAM` command, with a timeout from configuration.
- No third-party clamd client library is used.
- The scan runs in `worker`, after the magic-byte and size checks and before the pikepdf structural check (ADR-0008, FR-1-2).

**Results (SEC-31):**
- **Clean:** processing continues.
- **Infected:**
  - the object is moved to quarantine (ADR-0005) and never parsed
  - a `security` audit entry records the report ID and signature name, but never file content (ADR-0014, SEC-27)
  - the report shows as rejected by the virus scan, and the user is informed
- **Scanner error, timeout or limit exceeded:**
  - fails closed: the file is never processed unscanned
  - the job retries with backoff and is dead-lettered after the configured attempts (ADR-0004)
  - the report shows the scan as failed

**Stub:**
- `eicar_stub` reports "infected" for files containing the EICAR test string, and "clean" otherwise. It is used in dev and CI (SEC-31, TST-10).
- It is refused at startup when `APP_ENV` is `demo` or `production`, so a demo can never run without the real scanner (SEC-88).

**Demo profile:**
- In the demo environment the `av` Compose profile (ADR-0007) is required, not optional.
- The worker's readiness check fails if `clamd` is not reachable (NFR-10).
## Consequences
- Easier:
  - A real scanner with no runtime egress.
  - Deterministic signatures per image version, which helps the demo (DP9).
  - Fast, dependency-free tests with the stub.
  - One small, testable client.
  - The scanner can later be swapped for the bank's own engine through a new `AVScanner` adapter.
- Harder:
  - `clamd` needs about 1.5–2 GB RAM and takes time to load signatures. The demo laptop's memory and NFR-7 timings must be measured with the `av` profile on.
  - Signature freshness depends on rebuilding and redeploying the image. A stale image is a known risk and the runbook (OPS-4) must say how often to rebuild.
  - The stub means CI never exercises the real engine. A real-engine check (EICAR through `clamd`) runs in the nightly image build so the adapter is still tested end to end.
  - ClamAV is one layer. The pikepdf structural checks (SEC-30) remain the main defence against malicious PDFs.
  - ClamAV is GPL-2.0. It is used unmodified as a separate service, so our code is not affected.
- The ADR-0007 `av` profile is optional in general, but required in the demo environment (recorded here; ADR-0007 is not changed).
## Affects
§8.3, §8.5, §17.7; SEC-27, SEC-30, SEC-31, SEC-35, SEC-56, SEC-61, SEC-63, SEC-64, SEC-88; FR-1-1, FR-1-2; NFR-7, NFR-8, NFR-10; TST-10, TST-16; DP9; OPS-4. Related: ADR-0004, ADR-0005, ADR-0007, ADR-0008, ADR-0014, ADR-0015. Specs: no module specs exist yet (specs/ is empty); the future M1 intake spec (upload security pipeline) follows these rules. Also docs/standards/stack.md (antivirus entry) and the runbook (signature rebuild frequency).
