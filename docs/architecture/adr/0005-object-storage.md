# ADR-0005: Object storage
Status: Accepted        Date: 2026-12-18
## Context
CVA-SPEC.md §8.5 requires object storage to be decided by ADR. The store must:
- **accept streamed uploads.** Uploaded PDFs are up to 50 MB and 150 pages and are never held whole in API memory (FR-1-1, §8.4).
- **support application-level encryption.** Objects are encrypted with AES-256-GCM envelope encryption via `KeyProvider` (SEC-25).
- **be swappable for the bank's store.** The bank store is [P] (§8.3, DP6).

The store holds PDFs, page images, source documents and audit anchor exports (§9 `report.object_key`, `report_page.image_object_key`, `ingestion_run.source_document_key`, `audit_anchor.export_object_key`; SEC-23).

Other requirements that shape the choice:
- **Keys and quarantine:** random object keys (SEC-32); AV detections quarantined (SEC-31).
- **Downloads:** originals only as authorised, access-logged attachments (SEC-34); the browser never renders untrusted PDFs (SEC-83).
- **Access:** authenticated per service (SEC-82); internal network only (§8.3, SEC-29).
- **Retention:** configurable retention for reports (SEC-49).
- **NFRs:** DB + object-store snapshot and reset in ≤ 60 s on one demo laptop (NFR-7, §8.4); integration tests against a real store (TST-4).
- **Supply chain:** runtime images are scanned in CI (§17.10).

Earlier decisions: hexagonal modular monolith, every external system behind a port (ADR-0001); Python 3.12 (ADR-0002).

Project constraint (from the product owner, not CVA-SPEC.md): all demo technology must be free to use (open source or free tier).

The stack default in docs/architecture/stack-defaults.md is MinIO. MinIO stopped publishing community images and binaries in October 2025, put the open-source project into maintenance mode in December 2025, and archived the repository in February 2026. The maintained product is now the commercial AIStor.
## Options
1. **MinIO (S3-compatible) behind the `ObjectStorage` port** (stack default).
   - Pros: best-known S3-compatible server; full S3 API including multipart; lightweight single container.
   - Cons:
     - No upstream security fixes, so the image-scan gate (§17.10) will fail over time.
     - Staying patched means building and patching it ourselves, trusting a third-party build, or paying for extended support, which conflicts with the free-technology constraint.
     - AGPL-3.0.
2. **SeaweedFS with its S3 gateway, behind the `ObjectStorage` port, through the S3 API.**
   - Pros:
     - Apache-2.0 licence, actively maintained, official images published.
     - S3 API with SigV4 and multipart supports streamed uploads; per-identity S3 credentials (SEC-82).
     - Single container (`weed server -s3`) on a laptop (NFR-7).
     - S3 API means the bank's S3-compatible store is a configuration change (DP6).
   - Cons:
     - Less complete S3 coverage for advanced features (object lock, lifecycle rules); not needed, because retention is application-driven (SEC-49).
     - More complex internals (master, volume, filer) if tuning is ever needed.
3. **Garage (S3-compatible) behind the `ObjectStorage` port.**
   - Pros: very lightweight single binary; actively maintained; S3 API with multipart.
   - Cons:
     - AGPL-3.0.
     - Narrower S3 coverage: no versioning, object lock or lifecycle rules.
     - Smaller community, less familiar to bank infosec.
## Decision
Option 2: SeaweedFS with its S3 gateway, used only through the S3 API behind the `ObjectStorage` port.

The stack default (MinIO) was not chosen because there is a strong reason to depart from it. Upstream is archived, so it would fail the image-scan gate over time, and keeping it patched conflicts with the free-technology constraint. SeaweedFS meets every CVA-SPEC.md §8.5 object-storage constraint, is permissively licensed (Apache-2.0) and is actively maintained.

Recorded rules:
- **S3 API only:** the `ObjectStorage` adapter uses only standard S3 operations (put, multipart upload, get, head, delete, list) with SigV4. It uses no SeaweedFS-specific API, so a bank S3-compatible store, or any other S3 store, is a configuration change of endpoint, bucket and credentials (DP6, §8.3 [P]).
- **Streaming:** uploads stream through the API to the store with S3 multipart and are never held whole in memory (FR-1-1, §8.4).
- **Encryption:** all objects are encrypted in the application before they reach the store, with AES-256-GCM envelope encryption via `KeyProvider` (SEC-25). Encryption is applied in chunks so streaming is preserved. The store holds only ciphertext; store-side encryption is not relied on.
- **Keys:** object keys are random; the sanitised original filename is stored only as metadata in the database (SEC-32).
- **Quarantine:** AV detections go to a separate quarantine bucket or prefix that the processing pipeline never reads (SEC-31).
- **No browser access:** the store is never exposed to the browser or to the host outside `dev`. There are no public buckets and no presigned URLs to the browser. All downloads go through the API, authorised and access-logged (SEC-29, SEC-34, SEC-83).
- **Credentials:** separate S3 credentials per service, with the least privilege each needs (SEC-82). Credentials come from the environment or a secret store (SEC-28).
- **Retention:** deletion for retention is done by the application from configuration, not by store lifecycle rules (SEC-49).
## Consequences
- Easier:
  - Free, permissively licensed, maintained storage with published images for the image-scan gate (§17.10).
  - One small container on a laptop.
  - Snapshot and reset can copy the store's data volume together with the database snapshot (NFR-7).
  - The adapter is plain S3 (boto3), so the same code serves the bank store later.
  - Integration tests can run against a real SeaweedFS container (TST-4).
- Harder:
  - Chunked AES-256-GCM encryption for streamed objects is our own code. It needs property and tamper tests (a changed or reordered chunk must fail to decrypt).
  - Because we use only the common S3 subset, features such as object lock or versioning are not available. Retention and immutability of anchor exports rely on application controls and on forwarding anchor files to an independent store (SEC-23).
  - SeaweedFS tuning and operation are less familiar than MinIO's. For the demo a single-node setup is enough; HA and the bank store are [P].
- If a bank requires its own store, only the adapter configuration changes, plus a contract test run against that store.
- docs/architecture/stack-defaults.md still lists MinIO; it is a proposals file, and this ADR overrides it.
## Affects
§8.3, §8.4, §8.5, §9 (`report`, `report_page`, `ingestion_run`, `audit_anchor` object keys); FR-1-1; SEC-23, SEC-25, SEC-28, SEC-29, SEC-31, SEC-32, SEC-34, SEC-49, SEC-82, SEC-83; DP6; TST-4; NFR-7; §17.10. Related: ADR-0001, ADR-0002. Specs: no module specs exist yet (specs/ is empty); future specs for M1 intake and extraction, the review workspace viewer (§12.9), ingestion (§12.8) and platform audit anchoring follow these storage rules. Also docs/standards/stack.md (object storage entry).
