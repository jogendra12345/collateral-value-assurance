# ADR-0015: Encryption and keys
Status: Accepted        Date: 2026-12-18
## Context
CVA-SPEC.md lists "encryption and keys" among the ADRs for this version (§8.5, ENG-13). docs/architecture/stack-defaults.md has no default for it.

The spec fixes the requirements:
- **SEC-25:**
  - Application-level AES-256-GCM envelope encryption for stored objects (reports, page images, source documents) and designated columns (`mfa_secret`).
  - Done via `KeyProvider`, with environment keys now and KMS/HSM as [P].
  - Database volume encryption is infrastructure, documented only.
- **SEC-26:** TLS at `proxy` (TLS 1.2+, HSTS), with a locally trusted certificate on the demo machine.
- **SEC-28:** secrets only from the environment or a secret store; `.env` git-ignored; secret scanning in CI.
- **SEC-85:** key rotation procedure documented; re-encryption job [P].

Related requirements:
- **Logging:** logs never contain tokens or secrets (SEC-27).
- **Transport:** internal service-to-service TLS is [P] (SEC-39).
- **Supply chain:** dependency patching and the build gate (SEC-60, SEC-62).
- **Ports:** `KeyProvider` and `ObjectStorage` are ports (§8.2).
- **Uploads and performance:** uploads up to 50 MB / 150 pages are streamed, never held whole in memory (FR-1-1, §8.4); processing performance (NFR-1).
- **Repository rule:** stored objects and sensitive columns are encrypted via `KeyProvider` (CLAUDE.md).

Earlier decisions:
- ADR-0005: SeaweedFS stores only ciphertext; objects are encrypted in chunks so streaming is preserved; a changed or reordered chunk must fail to decrypt.
- ADR-0007: nginx terminates TLS 1.2+ with HSTS, using a mkcert certificate; secrets come from the environment; Linux containers.
- ADR-0013: `mfa_secret` (MFA is [P]); no tokens in logs.
- ADR-0014: the anchor file holds no business data.

Project constraint (from the product owner, not CVA-SPEC.md): all components must be free to use. KMS/HSM is [P].
## Options
1. **Google Tink behind the `KeyProvider` and `ObjectStorage` adapters.** Streaming AEAD `AES256_GCM_HKDF_1MB` for objects; AEAD AES-256-GCM with associated data for columns; keysets encrypted with a KEK from `KeyProvider`.
   - Pros:
     - No home-made cryptographic construction: segment counter and last-segment flag protect against reordering, dropping and truncation.
     - Published, widely reviewed design.
     - Key rotation built in (keysets with a primary key).
     - Apache-2.0, free.
   - Cons:
     - C++-backed Python package; crypto tests run in Linux containers or WSL rather than on native Windows.
     - Tink-specific ciphertext format.
     - An extra dependency to patch.
2. **Own envelope format on `cryptography` (pyca) `AESGCM`.** Per-object data key; fixed-size chunks with nonce = random prefix + counter; associated data = object ID + chunk index + final flag; data key wrapped by the KEK.
   - Pros: standard library with wheels for every platform; literally "AES-256-GCM envelope"; fully documented own format; rotation by re-wrapping data keys.
   - Cons: a home-made streaming construction whose nonce, ordering and truncation protections need expert review and extensive tamper tests.
3. **`age` (pyrage) for objects.**
   - Pros: modern, simple, reviewed format with streaming.
   - Cons:
     - ChaCha20-Poly1305, not AES-256-GCM, so it fails SEC-25 as written.
     - No column encryption.
## Decision
Option 1: Google Tink (Apache-2.0) for all application-level encryption, used only inside adapters behind the `KeyProvider` and `ObjectStorage` ports. It meets SEC-25 with AES-256-GCM and gives the chunked, tamper-evident streaming required by ADR-0005 without our own cryptographic construction. Its keysets provide the rotation that SEC-85 documents. It is free.

Recorded rules.

**Objects (SEC-25, ADR-0005):**
- Reports, page images, source documents and any other stored object are encrypted with Tink Streaming AEAD, key template `AES256_GCM_HKDF_1MB`: AES-256-GCM over 1 MB segments, with a per-stream key derived by HKDF.
- Encryption and decryption stream through the `ObjectStorage` adapter, so a file is never held whole in memory (FR-1-1, §8.4).
- The associated data is the object's key in storage, so a ciphertext cannot be swapped between objects.
- Any decryption failure (tampered, reordered or truncated data, or the wrong key) fails the operation visibly and is a `security` audit event (ADR-0014).

**Columns (SEC-25):**
- Designated columns (in this version only `user.mfa_secret`, which stays empty while MFA is [P]) are encrypted with Tink AEAD, `AES256_GCM`.
- The associated data is table name + column name + record ID, so a ciphertext cannot be copied to another row or column.
- The list of designated columns is part of the data model.

**Envelope and keys (SEC-25):**
- Tink keysets (the data-encryption keys) are stored only in encrypted form. They are encrypted with a key-encryption key (KEK) obtained from the `KeyProvider` port.
- **`KeyProvider` adapters:**
  - `env` (implemented): KEKs read from Docker Compose secret files (`*_FILE` paths), or from environment variables as a fallback.
  - `kms` (documented stub, [P]): fails with "not implemented" and points to its design note for the bank's KMS/HSM.
- Each KEK has an ID; one is marked primary in configuration.
- Separate keysets are used for objects and for columns.

**Secrets (SEC-28, SEC-27):**
- KEKs, database and Redis passwords, S3 credentials, the LLM API key and API keys for `sim-external` come only from secret files or the environment. They are never in code, the repository, images or logs.
- `.env` is git-ignored, and secret scanning (gitleaks) runs in pre-commit and CI (ENG-11, SEC-61).
- Each service receives only the secrets it needs (ADR-0007).

**TLS (SEC-26):**
- As ADR-0007: nginx terminates TLS 1.2+ with HSTS using a mkcert certificate on the demo machine.
- Internal service-to-service TLS is [P] (SEC-39).

**Database volume encryption (SEC-25):** an infrastructure item, documented in the runbook, not built.

**Key rotation (SEC-85, documented in the runbook):**
1. Add a new key to the keyset (or a new KEK).
2. Make it primary.
3. New data uses it.
4. Existing data still decrypts with the older keys, which stay in the keyset.
5. Re-encrypting existing objects and re-wrapping keysets under a new KEK is the [P] re-encryption job.
6. Old keys are removed only after that job has run.

**Boundaries:**
- Tink is imported only in adapters (ADR-0001).
- Domain and application code never see keys or ciphertext formats.
- Crypto tests run in the Linux test containers (ADR-0007).
## Consequences
- Easier:
  - The streaming encryption and its tamper protection come from a reviewed library, not our own design. ADR-0005's "chunked AES-256-GCM is our own code" risk is replaced by a library dependency.
  - Rotation is a keyset change.
  - Moving to a bank KMS/HSM is a new `KeyProvider` adapter.
  - Column and object encryption share one library.
- Harder:
  - Tink is a C++-backed package: availability of Python wheels for native Windows must be checked. Crypto code is built and tested in Linux containers or WSL.
  - The ciphertext format is Tink's. Data encrypted now can only be read with Tink, so a future library change needs a migration.
  - Tink must be patched and scanned like any dependency (SEC-60, SEC-62).
  - Losing the KEK makes all stored objects unreadable. Backing up the KEK separately from the data is a runbook item, and scheduled encrypted backups are [P] (§17.14).
  - Tests still needed: round-trip, tamper (changed, reordered and truncated segments; swapped associated data), wrong key, rotation (old data readable after the primary changes), and no secrets in logs.
- Not claimed now: KMS/HSM, the re-encryption job and internal TLS (§17.14).
## Affects
§8.2, §8.4, §9 (`report`, `report_page`, `ingestion_run`, `user.mfa_secret`), §17.6, §17.14; SEC-25, SEC-26, SEC-27, SEC-28, SEC-39, SEC-60, SEC-61, SEC-62, SEC-85; FR-1-1; ENG-11, ENG-13; NFR-1. Related: ADR-0001, ADR-0005, ADR-0007, ADR-0013, ADR-0014. Specs: no module specs exist yet (specs/ is empty); future specs for M1 intake (report and page storage), ingestion (source documents) and the platform/security spec follow these rules. Also docs/standards/stack.md (encryption entry), the runbook (key rotation, KEK backup, volume encryption; OPS-4) and a design note for the `kms` adapter.
