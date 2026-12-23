# Spec questions

Questions found in CVA-SPEC.md, and how each was decided. Claude Code adds new questions to **Open** and stops until they are answered (CLAUDE.md). Once answered, a question moves to **Decided** and the spec is updated through `/change`.

## Open

| # | Question | Raised by | Date | Affects |
|---|---|---|---|---|
| Q-13 | Should the database also refuse `Infinity` in `market_transaction.area_source_value`? It has no fixed scale, so it accepts it; the other money, area and rate columns cannot hold it. Suggested: yes, like `NaN` (D-27) | US (tester agent) | 23 Dec 2026 | DB-008, CHG-US-003 |

## Decided

D-1 to D-20 decided on 18 Dec 2026 for CVA-SPEC.md v1.0 (Demo 1), recorded in SPEC §23.1. Later decisions name where they are recorded.

| # | Question | Decision |
|---|---|---|
| D-1 | Can reviewers accept or override findings in this version? | **No.** Findings are view-only; accept/override comes with the review workflow (Later) |
| D-2 | How does a reviewer confirm a value whose citation failed? | **No confirm action in this version.** The value is shown with a warning and page link and excluded from calculations; dependent checks show "Not checked — input needs confirmation" and never count as passed (FR-1-7, §12.10) |
| D-3 | Which date is "today" for CK-08? | **Fixed 1 Dec 2026 in demo and test configuration**; real date in real use. CK-08 counts age from the valuation date (FR-2-6) |
| D-4 | Dual-valuation threshold values | **QAR 20,000,000** and **12 months**, as labelled placeholders in configuration, to be set by bank policy (FR-6-13) |
| D-5 | IDs for "method not recognised" and "not comparable on feed basis" | **CK-34 info finding**; **benchmark-tab message, not a finding** (FR-1-12, FR-4-3) |
| D-6 | Firm on panel at report date | **On panel if report date ≤ panel expiry date**; the current `on_panel` flag is not used for history (CK-10) |
| D-7 | Who sees the valuer scorecard? | **HEAD_VALUATION and AUDITOR (read-only); not CREDIT_RISK** (§4) |
| D-8 | Where does the borrower-group concentration list appear? | **Scorecard only** (FR-6-12) |
| D-9 | Money format | **Exact decimal, 2 places, QAR; never floating point** (§9). Recorded in `stack.md` through the database ADR |
| D-10 | Data-access rule | **Role-based with object-level checks; user from the session** (SEC-17). Recorded in `stack.md` |
| D-11 | Do BM-01 and VR-01 flag values below the market? | **Yes, both directions, same bands; the finding states the direction** (FR-4-5, FR-5-1) |
| D-12 | How is an uploaded report's valuation treated? | **Status `uploaded`: checked and flagged, but never the official `current` value in this version. "Previous" = the `current` valuation; GV-01 counts the uploaded report plus the firm's earlier run; on the scorecard it counts only for the defect rate. Ingestion never changes it** (§9, FR-1-10, FR-5-1, FR-6-11, M6, FR-AD-8) |
| D-13 | How are percentiles (P1–P99, median) calculated? | **Linear interpolation between the two nearest values, as in Excel `PERCENTILE.INC`**; one method for every percentile in the spec (FR-4-4, FR-4-7, FR-8-4, FR-11-3) |
| D-14 | How is a property's position (percentile) among its peers calculated? | **Mid-rank: (peers below + half the peers equal) ÷ n × 100**; rounded only for display (FR-4-4, FR-4-7) |
| D-15 | Bootstrap settings for the scorecard's 90% interval | **10,000 resamples (configurable); interval = 5th to 95th percentile of the resampled means, using the D-13 method; deviations held at 4 decimal places of a percent** (FR-6-2, FR-6-8) |
| D-16 | Bootstrap seed | **Configured base seed (default 7319); each firm's seed is derived from the base seed and the firm ID, so one firm's result changes only when its own data changes** (FR-6-2, FR-6-8, TST-7) |
| D-17 | How is a quote located on the page for highlighting? | **Normalise both (lowercase, no punctuation or extra spaces; Arabic as ADR-0008); exact run of consecutive words first; otherwise the window of the same word count with the best FR-1-7 token-set score, if ≥ 90 (configurable); if several places match equally, the first one on the page; otherwise "Quote not located on page"** (FR-9-1) |
| D-18 | How are report comparables on a different area basis from the feed's basis treated? | **BM-02: verified by `source_reference` only; without one, shown as "Not verifiable — different area basis", no finding. BM-03: left out; if no comparables on the feed's basis remain, "Not checked — no comparables on feed basis". BM-04: included (uses dates only)** (FR-4-6, FR-4-7, FR-4-8, DP12) |
| D-19 | Where does `/audit/verify` get the anchor file? | **The exported anchor file in object storage (outside the database) in this version; an auditor-supplied file from an independent store is [P], with WORM/SIEM anchoring. No new route** (SEC-23, SEC-24, TST-22) |
| D-20 | How does CVA follow the real MoJ bulletin format? | **Verified 18 Dec 2026 (`docs/data-sources.md`): area unit sqm; each sale identified by transaction + parcel number, and a quoted comparable matches on the transaction number (plus parcel if quoted); registration date stored per sale; partial share sales stored but excluded from the benchmark peer set and the district index by default (configurable). The simulator serves the PDF in the real layout plus JSON/CSV with the same columns; CVA ingests the JSON and keeps the PDF as the source document; reading the PDF itself is a production-adapter (pilot) item. Area basis stays an assumption** (§9, §10.2, §10.3, §10.7, §11.2, FR-SX-5, FR-4-1, FR-4-6, FR-8-4, V-1) |
| D-21 | What may each backend layer import? (was Q-3) | **`domain`: nothing from `cva`; standard library only. `ports`: `domain`; standard library only. `application`: `domain`, `ports`; standard library + Pydantic. `adapters`: `ports`, `domain`; libraries in `stack.md`. `interfaces`: `application`, `ports`, `domain`; libraries in `stack.md`. Only one module, `cva.interfaces.platform.wiring`, may import `cva.adapters`: it builds the simulated or production adapters from configuration at startup and passes them to the use cases (DP6). FastAPI and SQLAlchemy appear only in `adapters` and `interfaces` (`stack.md`, which is narrower than ADR-0002). Rules between feature modules are added when the modules exist (ADR-0001, §12.10). CVA-SPEC.md unchanged; recorded in `specs/platform/spec.md` PLT-004** (§8.2, ENG-7, PLT-003) |
| D-22 | Do unfixed critical/high image findings block (SEC-62)? | **Product owner, 22 Dec 2026 (CHG-JG-022): fixable critical/high findings block; critical/high findings with no published fix are printed with their count on every run and block automatically once a fix is published ("block what can be acted on"). SEC-62 amended in CVA-SPEC.md by CHG-JG-022; recorded in `specs/platform/spec.md` PLT-020** (SEC-62, PLT-020) |
| D-23 | How does the running API learn which secrets it needs? (was Q-4) | **Product owner, 22 Dec 2026 (CHG-JG-022): Compose passes the names (never values) from `config/defaults/secrets.yaml` as `CVA_REQUIRED_SECRETS`, which joins PLT-016's environment allow-list; a test checks it equals the list. The API refuses to start (exit 1) when `CVA_SECRETS_DIR` or `CVA_REQUIRED_SECRETS` is unset or empty. Recorded in `specs/platform/spec.md` PLT-016 to PLT-018** (PLT-016, PLT-017, PLT-018) |
| D-24 | Can `proxy` (on the `edge` network with a published port) be kept from connecting out on every runtime? | **Product owner, 22 Dec 2026 (CHG-JG-023): not on Docker Desktop. On Docker Desktop (engine 29.6.2) `enable_ip_masquerade: "false"` leaves the published port working but does not stop `proxy` connecting out, and `internal: true` with `gateway_mode_ipv4: isolated` stops connections out but also the published port. Decision: masquerade off on `edge`; nginx's configuration (Debian's `nginx` package in our own image, CHG-JG-023) is tested everywhere (no `resolver`, `proxy_pass` only to `web:3000` and `api:8000`, no volumes, no secrets); the network-level proof (`proxy` cannot reach `example.com:443` or `generativelanguage.googleapis.com:443`) runs as a CI step on Linux Docker Engine. On laptops the gap stays open. On Linux the proof shows only that the surrounding network does not route Docker's subnets back (true on CI's runners); an installation inside the bank checks this there or adds a host firewall rule ([P]). ADR-0018 still says only `egress-proxy` has outbound access; see CHG-JG-023. Recorded in `specs/platform/spec.md` PLT-009 and PLT-021** (PLT-009, PLT-021, PLT-023) |
| D-25 | How are the comparables' citations stored? (was Q-5) | **US, 23 Dec 2026 (CHG-US-003): `comparable` gets `position`, `page_no`, `quote` and `citation_verified`** (§9, FR-1-6, FR-1-7) |
| D-26 | Where are the scorecard's stored results kept? (was Q-6) | **US, 23 Dec 2026 (CHG-US-003): a new table `valuer_scorecard`, one row per firm, written by the background refresh job (ADR-0010). Red findings per uploaded report and the panel status are read from their own tables, because uploads change them between refreshes** (§9, FR-6-1 to FR-6-8, FR-6-11) |
| D-27 | Should the database refuse the value `NaN` ("not a number")? (was Q-7) | **US, 23 Dec 2026 (CHG-US-003): yes, in every money, area and rate column, besides the ingestion checks** (specs/database/spec.md DB-004) |
| D-28 | Should `market_transaction` refuse incomplete or impossible share data? (was Q-10) | **US, 23 Dec 2026 (CHG-US-003): yes. The four share values are all present or all empty; shares sold > 0 and at most the total; share area and share value > 0** (specs/database/spec.md DB-008, FR-4-1, FR-8-4) |
| D-29 | Must the area as the feed gave it (`area_source_value`) also be above 0? (was Q-8) | **US, 23 Dec 2026 (CHG-US-003): yes** (specs/database/spec.md DB-008) |
| D-30 | Must a rate or an area always have its area basis? (was Q-9) | **US, 23 Dec 2026 (CHG-US-003): a rate on a collateral system `valuation` must. An uploaded report or a `comparable` may leave the basis out, because the report may not state it; such a figure is stored but never compared (BM-NA)** (specs/database/spec.md DB-007, DB-009, ADR-0003) |
| D-31 | Should `valuation` refuse zero or negative values? (was Q-11) | **US, 23 Dec 2026 (CHG-US-003): on collateral system rows, market value and adopted rate are > 0, and the other values, days and defect count ≥ 0. Uploaded reports keep what the report says, so a wrong figure can be flagged** (specs/database/spec.md DB-007) |
| D-32 | Must a valuation with status `second` also have `is_second_valuation` true? (was Q-12) | **US, 23 Dec 2026 (CHG-US-003): yes** (specs/database/spec.md DB-007) |

## Items to verify (tracked in SPEC §23.2)

| # | Item | Owner | Default until answered |
|---|---|---|---|
| V-1 | Real MoJ weekly bulletin format: file type, columns, area unit, **area basis**, per-row date | Tech lead | **Verified 18 Dec 2026 (D-20, `docs/data-sources.md`) except area basis**, which stays a configuration assumption |
| V-2 | District → municipality mapping; MoJ category labels | Tech lead | Mapping files marked [ASSUMPTION — VERIFY] |
| V-3 | The bank's own review checklist; whether it requires restricted-marketing and reinstatement values | Parth (client) | Starter checklist; CK-32/33 disabled |
| V-4 | The LLM the bank runs internally and its hosting | Parth (client) | Cloud API on synthetic data + bank-hosted model adapter |
| V-5 | Report language mix | Parth (client) | English + Arabic OCR (SHOULD) |
| V-6 | Acceptable variance tolerance bands | Parth (client) | 10% / 20% |
| V-7 | Panel governance policy: rotation limit, group concentration limit, dual-valuation threshold | Parth (client) | Placeholders 3 / 80% / QAR 20,000,000 |
| V-8 | Bank vendor-security requirements (SSO, SIEM, pen-test provider, hosting) | Parth (client) | §7 and §17.14 |