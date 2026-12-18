# CHG-JG-005: Follow the real MoJ bulletin format (D-20)          Status: Approved
## Request        what was asked
Record decision D-20: CVA follows the real MoJ weekly bulletin format, verified on 18 Dec 2026 from the 06–10 Dec 2026 bulletin. This closes the §10.2 verification task and most of V-1.

The product owner applied D-20 to CVA-SPEC.md, docs/spec-questions.md and a new docs/data-sources.md, and asked for a review against the spec. The review found five problems, which were fixed at the product owner's instruction:
1. §9 said `rate_sqm` was share value ÷ share area "as MoJ publishes", but the evidence shows MoJ's published price uses whole-property figures (7,000,000 ÷ 708 = 9,887, not 5,619,454 ÷ 568 = 9,893).
2. Published areas are rounded to whole sqm while MoJ's price uses the unrounded area (8,650,000 ÷ 342 = 25,292 vs published 25,272). `rate_sqm` is now the published price, with value ÷ area only as a fallback.
3. Share fields for residential units (table 2) were undefined; they are now null, with `is_partial_share` false.
4. docs/standards/stack.md still listed the area unit as an assumption.
5. CVA-SPEC.md had lost its final newline.

Approved 18 Dec 2026.
## Spec changes   IDs added / changed / removed
- Added: D-20 (§23.1 and docs/spec-questions.md Decided). Area unit sqm; sale identified by transaction + parcel number; quoted comparable matched on transaction number, plus parcel if quoted; registration date per sale; partial share sales stored but excluded from the peer set and district index by default (configurable); simulator serves PDF in the real layout plus JSON/CSV with the same columns; CVA ingests JSON and keeps the PDF as source document; reading the PDF is a production-adapter (pilot) item; area basis stays an assumption.
- Changed: §9 `market_transaction` (adds `transaction_ref`, `parcel_ref`, `source_planning_label`, share fields, `is_partial_share`; null share fields for table 2; `rate_sqm` = MoJ's published price per sqm, whole property, or `value_qar ÷ area_sqm` only if not published; `transaction_date` = MoJ registration date).
- Changed: §10.2 (MoJ facts verified; unknowns reduced to area basis, API/machine-readable file, Arabic layout; verification task done).
- Changed: §10.3 MX-1 (real PDF layout and columns; JSON/CSV as simulator convenience; default unit `sqm` verified; basis still [ASSUMPTION — VERIFY]).
- Changed: §10.7 (registration date known; area basis not stated; PDF only, so the production adapter must read PDF tables).
- Changed: §11.2 (new "Bulletin shape" row: multi-parcel transactions and partial share sales in synthetic data).
- Changed: FR-SX-5 (duplicates are duplicate transaction + parcel numbers).
- Changed: FR-4-1 and FR-8-4 (partial share sales excluded, configurable; D-20).
- Changed: FR-4-6 (`source_reference` matched on transaction number, plus parcel if quoted; D-20).
- Changed: V-1 in §23.2 and docs/spec-questions.md (verified except area basis).
- Added: docs/data-sources.md (MX-1 verification record, verified facts including area rounding, remaining assumptions, D-20 mapping table, open points; MX-4/MX-5 pointer to §10.6).
- Changed: docs/standards/stack.md open items (area basis only; unit verified as sqm).
- No module spec exists yet (specs/ is empty), so no spec Change log line was added.
## Tasks          checklist, each ends with a passing test
No code exists yet (the skeleton is not built), so no tests or code are part of this change. When the simulator, ingestion and M4 are built, each of these needs a failing test first:
- [ ] TST-27: MX-1 JSON/CSV columns and the PDF table layout match docs/data-sources.md (both tables, column names, "Total" line).
- [ ] FR-SX-5: generated bulletins include duplicate transaction + parcel numbers, and the DQ check (FR-11-3) flags them while not flagging multi-parcel transactions that share a transaction number.
- [ ] §11.2: about 3% of transactions cover several parcels and about 5% of table-1 sales are partial share sales; the generator asserts it.
- [ ] §9: `rate_sqm` is ingested from the published price per sqm; `value_qar ÷ area_sqm` is used only when the price is missing.
- [ ] §9: table 2 rows have null share fields and `is_partial_share = false`.
- [ ] FR-4-1 and FR-8-4: partial share sales are excluded from the peer set and the district index by default, and included when the setting is turned off.
- [ ] FR-4-6: a quoted comparable matches on transaction number alone, and on transaction + parcel when the parcel is quoted.
- [ ] FR-AD-6: each ingestion run stores the bulletin PDF as its source document with sha256.
## Proof          tests run, pull request link
No tests yet (no code). Branch `docs/moj-format-d20`; pull request not opened yet. No estimate ID recorded (not estimated with /estimate).
## Review         (added by /explain-diff when a human review is done)
