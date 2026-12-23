# Synthetic data generator
Source: CVA-SPEC.md §10.2, §10.3, §10.6, §11.1 to §11.5, FR-SX-1, FR-SX-5, FR-SX-6, AC-6-1 to AC-6-4; SYN-001 to SYN-012 (tasks G3-1 to G3-12)
Related ADRs: ADR-0010 (WeasyPrint, URL fetching blocked), ADR-0011 (simulated systems; the generator's place), ADR-0018 (layout)
Real bulletin format: docs/data-sources.md. Decisions: D-33 to D-35 (docs/spec-questions.md).
Not here: serving the data (G4), the R1–R8 PDFs and answer keys (G1), ingestion (G5).

**Words used**
- *Benchmark cell*: one demo district with one of `vacant_land` (plot), `residence` (plot), `residential_unit` (unit). There are 30.
- *Full quarter*: a calendar quarter wholly inside the 60 months: Q1 2022 to Q3 2026, 19 quarters. Q4 2021 and Q4 2026 are incomplete (D-33).
- *Clean row*: a bulletin row with no planted error that is not a partial share sale.
- *Demo today*: 1 Dec 2026 (D-3).

## SYN-001 Project and repeatable output
`synthetic/` SHALL be its own Python 3.12 project that produces the same data on every run with the same seed and configuration (FR-SX-1; G3-1).
- The seed is `CVA_SEED`; its default, 7319, is in configuration. Each part of the data has its own random stream derived from the seed and the part's name, so changing one part does not change the others.
- JSON and CSV files are byte-identical on every platform. PDFs are byte-identical when built in the same container image.
- No clock, network, database or environment value other than the seed affects the output.
- It imports nothing from `cva` or `sim_external`, and neither imports it.
- Money, areas and rates are `Decimal`. Random draws are rounded to a fixed precision before they are used in a price.
- The repository's lint, format, type, test, coverage, dependency and secret checks also cover `synthetic/`.
### Scenario: same seed
- WHEN the generator runs twice with seed 7319
- THEN every file has the same SHA-256 both times
### Scenario: different seed
- WHEN it runs with another seed
- THEN the sales differ and every SYN-012 check still passes

## SYN-002 Settings
Every quantity, rate, list and name the generator uses SHALL come from `config/defaults/synthetic/`, validated strictly at start (§11.1, ENG-6; G3-2).
- It holds the 8 municipalities of §10.2, the 10 demo districts of §11.1, the district → municipality mapping, property types, bulletin labels, area ranges, median rates, trends, error rates, firm profiles and portfolio shares.
- Every value that neither CVA-SPEC.md nor docs/data-sources.md fixes is marked `[ASSUMPTION — VERIFY]` beside it. This includes all price levels.
- Municipalities without a demo district are in the settings but have no sales.
### Scenario: bad setting
- WHEN a setting is missing, unknown or out of range
- THEN the generator stops, names the setting and writes nothing

## SYN-003 Property sales
The generator SHALL create 25,000 bulletin rows, within the configured tolerance, over the 60 months to 30 Nov 2026 (§11.2, FR-SX-6; G3-3).
- Every benchmark cell has at least 30 clean rows in every full quarter, whether a row is dated by its registration date or by the end of its bulletin week (D-33).
- Rates are log-normal around the cell's median rate for that quarter, with σ from configuration (0.15). Draws are spread evenly over the distribution, because with about 30 independent draws chance alone moves a cell's median by more than 3% in about half of the cells.
- Sales use only property types that have a label seen in the real bulletin. `commercial_shop` and `service_building` have none, so they have no sales; they are not benchmarked (FR-4-0).
### Scenario: thin cell
- WHEN a benchmark cell has 29 clean rows in a full quarter
- THEN generation fails and names the cell and quarter
### Scenario: incomplete quarter
- WHEN a cell has fewer than 30 clean rows in Q4 2021 or Q4 2026
- THEN generation does not fail for it

## SYN-004 Price trends
Prices SHALL follow a configured trend per district and type (§11.2; G3-4).
- The last 4 quarters are the change from Q3 2025 to Q3 2026, the last full quarter. Q4 2026 stays at the Q3 2026 level.
- `residential_unit` in The Pearl and in Lusail falls by 10% to 15% in total over them.
- Every other benchmark cell changes by at most 3% up or down in total over them, not per quarter (D-34).
- Over any earlier 4 quarters, every benchmark cell also stays within 3% up or down. For The Pearl and Lusail units this covers the 4-quarter periods that end by Q3 2025, before their fall starts.
- These limits hold for the medians measured from the clean rows, not only for the configured trend.
### Scenario: trend outside its limit
- WHEN Al Waab `residence` measures +3.4% from Q3 2025 to Q3 2026
- THEN generation fails and names the cell

## SYN-005 Weekly bulletins
Sales SHALL be grouped into one bulletin per whole Sunday–Thursday week inside the 60 months: 260 bulletins, from 5–9 Dec 2021 to 22–26 Nov 2026 (§10.3, §11.2, FR-SX-6; G3-5).
- Each has the two tables, column names, date format and value formats in docs/data-sources.md. Residential units are in table 2, everything else in table 1.
- About 3% of transactions cover several parcels: one transaction number, one row per parcel.
- About 5% of table 1 sales are partial: fewer than 2,400 shares sold. Share area and share value follow the share sold; area, price per sqm and property value stay those of the whole property.
- The published area is a whole number; the published price per sqm uses the unrounded area.
- Each table ends with one unlabelled total line: area, share area, share value and property value for table 1, property value for table 2. A missing value adds nothing.
### Scenario: partial sale
- WHEN 1,927 of 2,400 shares of a QAR 7,000,000 property are sold
- THEN the share value is 1,927 ÷ 2,400 of QAR 7,000,000 and the property value stays QAR 7,000,000

## SYN-006 Planted data errors
The generator SHALL plant these errors, at most one per row (§11.2, FR-SX-5; G3-6).

| Error | Share of rows | What the row looks like |
|---|---|---|
| Duplicate | 1% | The same transaction and parcel number again, in the same or the next bulletin |
| Missing area | 0.5% | Area empty |
| Zero value | 0.3% | Property value 0 |
| Misspelled district | 0.5% (D-35) | A variant from the configured list, e.g. "Al Gharafa" |
| Area outlier | 0.2% | Area multiplied or divided by the configured factor, value unchanged |
| Unknown label | 0.1% (D-35) | A property type label that is not in the label list |

- The number of each is its share of the rows, rounded to a whole number, so the rates are exact and not left to chance.
- Every planted error is listed in the manifest (SYN-012) with its bulletin, transaction, parcel and kind.
### Scenario: error rate
- WHEN the output has 25,000 rows
- THEN it has 125 misspelled districts and 25 unknown labels, all listed in the manifest

## SYN-007 Bulletin files
Each bulletin SHALL be written as JSON, CSV and PDF with the same rows in the same order (§10.3; G3-7).
- The CSV holds both tables, one after the other, each with its own header row and total line.
- The PDF follows the real layout and says that it is synthetic data. It carries no ministry logo or emblem.
- PDF rendering refuses every URL (SEC-84), and all text is escaped.
### Scenario: same rows
- WHEN the rows are read back from a bulletin's JSON, CSV and PDF
- THEN all three hold the same values, including the planted errors
### Scenario: external URL
- WHEN a template refers to an external URL
- THEN rendering fails

## SYN-008 Valuer firms and valuers
The generator SHALL create the 12 firms of §11.3 and their valuers, with the MX-5 fields of §10.6 (G3-8).
- V03 has a mean deviation of +12%; V07 a turnaround of 14 to 25 days and high defects; V11 a panel expiry in the past; the others are normal.
- Past defects per valuation: 0 or 1 for a low profile, 3 to 6 for a high profile (D-35).
- V11 has no valuation in MX-4 with a report date after its panel expiry. Every valuer's registration is valid on demo today.
- Firm and valuer names are fictional. Each firm name is checked by web search before it is accepted; the date and result are recorded beside the name in configuration. The generator itself never searches.
### Scenario: unchecked name
- WHEN a firm name has no recorded search result
- THEN the generator stops and writes nothing

## SYN-009 Properties, loans and borrower groups
The generator SHALL create 2,000 properties, one loan for each, and 1,400 borrower groups within the configured tolerance, with the MX-4 fields of §10.6 (§11.4; G3-9).
- Most groups have one loan; the others have 2 to 15 properties.
- Every property is in a demo district, and most are residential.
- Every property has the area that its type's rate basis needs.
### Scenario: one loan per property
- WHEN loans are matched to properties
- THEN every property has exactly one loan and every loan has a property and a group

## SYN-010 Valuations
The generator SHALL create the current, previous and second valuations of §11.4, with the MX-4 fields of §10.6 (G3-10).
- **Current:** exactly one per property, dated 0 to 30 months before demo today; about 8% are older than 12 months.
- **Previous (`superseded`):** about 30% of properties, each 12 to 18 months before the next one. Some properties have the same firm at least 3 times in a row.
- **Second:** about 15% of properties, by a different firm.
- **History:** every valuation has at least 12 months of bulletins before it, so none is dated before 5 Dec 2022.
- **Value:** for a benchmark cell, the median rate of its peer set (FR-4-1) × (1 + a deviation from the firm's profile) × area. For other types, a configured rate takes the place of the median.
- **Dates:** instruction ≤ inspection ≤ valuation ≤ report ≤ demo today; instruction to report follows the firm's turnaround.
- **V03** has about 10% of the portfolio, mostly The Pearl and Lusail residential units.
- **GV-02:** at least 2 borrower groups with several properties have one firm above 80% of their collateral value. No other group with several properties does.
- **GV-03:** some loans above QAR 20,000,000 have no second valuation in the last 12 months.
### Scenario: firm profile can be measured
- WHEN each firm's mean deviation and median turnaround are measured from the generated files
- THEN the deviation is within 2 percentage points of its profile and the turnaround is within its range (AC-6-4)
### Scenario: too little history
- WHEN a valuation is dated before 5 Dec 2022
- THEN generation fails and names it

## SYN-011 Properties behind R1–R8
The generator SHALL create one property for each demo report, with its loan, group and valuations, included in the 2,000 (§11.5; G3-11).

| Report | Type, district | Firm of the report | What its history needs |
|---|---|---|---|
| R1 | `residence`, Al Waab | V05 | Exactly the last two valuations by V05, so the report is the third (GV-01) |
| R2 | `residential_unit`, Lusail | V02 | The Lusail fall (BM-04) |
| R3 | `residential_unit`, The Pearl | V03 | The Pearl fall (BM-04). Current value high enough that a report at +24% is within 10 points of the market change (no VR-01) |
| R4 | `commercial_shop`, Al Sadd | V07 | Nothing planted |
| R5 | `vacant_land`, Al Wakra | V11 | Loan above QAR 20,000,000 and no second valuation (GV-03). V11's panel expiry is before the report date |
| R6 | `commercial_admin_building`, West Bay | V08 | A second valuation that the report's value exceeds by 22% (VR-02) |
| R7 | `residential_building`, Al Rayyan | V01 | Nothing planted |
| R8 | `residential_unit`, Al Gharrafa | V09 | Nothing planted |

- Each report's planned firm, valuation and report dates (from 4 Jun 2026, within 180 days of demo today) and value are in configuration and copied to the manifest, for G1 to use.
- Only the planted portfolio findings (GV-01, GV-03, VR-02) can fire. Every other property in the table has fewer than 3 valuations in a row by the report's firm, a loan of at most QAR 20,000,000 or a recent second valuation, and no VR-01 or VR-02 difference above 10%.
### Scenario: unplanned finding
- WHEN R7's loan is above QAR 20,000,000 with no second valuation
- THEN generation fails and names R7 and GV-03

## SYN-012 Final checks and saving
The generator SHALL check every rule in SYN-003 to SYN-011 on the finished data and save only if all pass (ADR-0011; G3-12).
- Files are written to a temporary folder and moved into place only after the checks pass. A failed run leaves the earlier output as it was, exits with an error and lists every broken rule.
- The output folder has the MX-1 bulletins, the MX-4 and MX-5 records, and `manifest.json`: seed, configuration checksum, row counts, each file's SHA-256, planted errors and the SYN-011 facts. The output is not committed to git.
- The manifest is for tests and G1. It must never be served by `sim-external` or read by CVA.
- Generation time is measured and recorded (NFR-7).
### Scenario: broken rule
- GIVEN a good earlier output
- WHEN a run breaks a rule
- THEN the exit code is not 0, the rule is named and the earlier output is unchanged

## Change log
- CHG-US-004 2026-12-23: created; SYN-001 to SYN-012
