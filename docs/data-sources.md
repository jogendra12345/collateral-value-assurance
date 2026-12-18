# Data sources

What each external source really looks like, what we assume, and how the simulator (`sim-external`) matches it. Required by CVA-SPEC §10.2 (verification task) and enforced by TST-27.

Status labels: **Verified** = seen in a real published document. **Assumption** = not confirmed; lives in configuration and is marked [ASSUMPTION — VERIFY].

---

## MX-1 — MoJ Weekly Real Estate Bulletin

### Verification record

| Item | Value |
|---|---|
| Checked on | 18 Dec 2026 |
| Current format (authoritative) | "Weekly Bulletin For Real Estate and Residential Units", 06/12/2026–10/12/2026, English, file `en06-12-2026_10-12-2026.pdf` (downloaded from moj.gov.qa) |
| Earlier format (for reference) | Same bulletin for 05/01/2025–09/01/2025: https://moj.gov.qa/sites/default/files/MediaCenter/MOJ_RealEstateNewsletterLibrary/Weekly%20Real%20Estate%20Bulletin/2025/en05-01-2025_09-01-2025.pdf |
| Format changed between them | Yes. The 2026 bulletin adds encrypted transaction and parcel numbers and renames several columns. **The simulator follows the 2026 format** |

### Verified facts (2026 format)

| Item | What the real bulletin shows |
|---|---|
| Publisher and frequency | Ministry of Justice, Real Estate Registration Department (Real Estate Information Systems Section); weekly, Sunday–Thursday |
| Where | moj.gov.qa, "Weekly Real Estate Bulletin" library, one PDF per week; English file names start with `en` + the period, e.g. `en06-12-2026_10-12-2026.pdf` |
| File format | **PDF only** (no CSV or API found). Cover pages, then two tables |
| Table 1 | "Weekly Real Estates Sales Bulletin" (116 rows in the checked week) |
| Table 1 columns | `No`, `Encrypted Transaction Number`, `Encrypted Parcel Number`, `Registration Date`, `Municipality Name`, `District Name`, `Property Type`, `Property Type Municipality`, `Area Square Meters`, `Share Area`, `Price Per Square Foot`, `Price Per Square Meter`, `Number Of Shares (2400)`, `Share Value`, `Property Value` |
| Table 2 | "Weekly Residential Units Sales Bulletin" (26 rows in the checked week) |
| Table 2 columns | `No`, `Reference Transaction Number`, `Reference Parcel Number`, `Registration Date`, `Municipality Name`, `District Name`, `Property Type`, `Area Square Meters`, `Price Per Square Meter`, `Property Value` |
| **Area unit** | **Square metres.** Table 1 also gives price per square foot and per square metre |
| Area rounding | The published area is rounded to whole square metres, while the published price per sqm uses the unrounded area. Example (table 2): 8,650,000 ÷ 342 = 25,292, but the published price is 25,272 |
| **Per-row date** | **Yes:** `Registration Date`, dd/mm/yyyy |
| **Reference numbers** | **Yes.** Transaction number (`TN…`) and parcel number (`PN…` in table 1, `FN…` in table 2). **One transaction can cover several parcels**, so the transaction number repeats across rows (e.g. three Al Wakra land parcels in one transaction). A row is unique only by **transaction + parcel** |
| Partial (share) sales | Each property has **2,400 shares**. `Number Of Shares`, `Share Area` and `Share Value` are the part sold; `Area Square Meters` and `Property Value` are the whole property. Price per sqm follows the whole-property figures (7,000,000 ÷ 708 = 9,887). Example: 1,927 of 2,400 shares, 568 of 708 sqm, QAR 5,619,454 of QAR 7,000,000 |
| Totals | One unlabelled "Total" line at the end of each table (table 1: area, share area, share value, property value; table 2: property value). No header totals |
| `Property Type` values seen | `House`, `Empty Land`, `Residential Buildings`, `Commercial Building`, `Commercial and Residential Building`, `Residential Complex`, `Dual Villa`, `Ground floor villa with annex`, `Ground-floor villa`, `Palace, Majlis and Annexes`, `Hote Apartments` (spelt this way); `Residential Unit` (table 2) |
| `Property Type Municipality` values seen | `Private Residential - Buildings`, `Investment Residential - Buildings`, `Commercial`, `Mix-Use Commercial Lands` (the municipality's planning classification) |
| Municipality names | With a suffix: `Doha Municipality`, `Al Rayyan Municipality`, `Al Daayen Municipality`, `Al Wakra Municipality`, `Umm Slal Municipality`, `Al Khor and Al Thakhira Municipality`, `Al Shamal Municipality` |
| District names (examples) | `Al Waab`, `Al Gharrafa`, `The Pearl Island`, `Lusail 69`, `Legtaifiya`, `Al Kharayej`, `Ghar Thuaileb`, `Al Wukair`, `Al Wakra`, `Fereej Bin Mahmoud 23`, `Al Thumama 46` |

Example rows (as published):

```text
Table 1:  5 | TN29E130DFC7AB7100 | PNA71B14D24D25 | 09/12/2026 | Al Khor and Al Thakhira Municipality | Al Khor | Commercial and Residential Building | Commercial | 708 | 568 | 919 | 9887 | 1,927 | 5,619,454 | 7,000,000
Table 1: 18 | TN29DE407C79623F20 | PN1113510428942 | 07/12/2026 | Doha Municipality | Al Thumama 46 | Empty Land | Private Residential - Buildings | 500 | 500 | 372 | 4000 | 2,400 | 2,000,000 | 2,000,000
Table 2:  2 | TNAB0D53129EE80 | FN69FFF9DF6 | 10/12/2026 | Doha Municipality | The Pearl Island | Residential Unit | 342 | 25,272 | 8,650,000
Table 2: 18 | TNAB792F77A4440 | FN618D404B9 | 07/12/2026 | Al Daayen Municipality | Lusail 69 | Residential Unit | 76 | 8,591 | 650,000
```

### Still assumptions (configuration, [ASSUMPTION — VERIFY])

| Item | Assumption | Why not verified |
|---|---|---|
| Area basis | `plot` for land, houses and buildings; `unit` for residential units | The bulletin says only "Area Square Meters". Table 2 areas (76–411 sqm) match unit areas; table 1 areas look like plot areas |
| Label mapping | `Property Type` (+ `Property Type Municipality`) → internal property type, in the property-type mapping file | Labels vary week to week; unknown labels are rejected (FR-AD-4) |
| District mapping | e.g. `The Pearl Island` → The Pearl, `Lusail 69` → Lusail; municipality suffix "Municipality" removed; `Al Wakra` ↔ `Al Wakrah` | Mapping not published; kept in the district mapping file (FR-AD-5) |
| Arabic version | Same tables, file name starting `ar` | Not checked |

### How CVA follows this format (decided: D-20)

| # | Earlier spec assumption | Real bulletin (2026) | Now in CVA-SPEC |
|---|---|---|---|
| 1 | Area unit `sqft` | Square metres | Default unit `sqm` (configuration). The FR-AD-3 conversion stays for any sq ft source |
| 2 | One `encrypted_ref` per row | Transaction number **and** parcel number; a transaction can repeat across parcels | `source_reference` = transaction + parcel; `transaction_ref` and `parcel_ref` stored separately. A quoted comparable matches on the transaction number, plus the parcel if quoted (FR-4-6) |
| 3 | No share concept | Partial share sales (shares sold out of 2,400) | Shares, share area and share value stored with the whole-property area and value; `rate_sqm` = MoJ's published price per sqm (whole property). Partial share sales are excluded from the peer set and the district index by default (FR-4-1, FR-8-4; configurable) |
| 4 | Simple row fields | Columns listed above | The simulator reproduces the real columns and names |
| 5 | JSON, CSV and PDF | PDF only | The simulator serves the PDF in the real layout plus JSON/CSV with the same columns; CVA ingests the JSON and stores the PDF as the source document. Reading the PDF tables is a production-adapter (pilot) item (§10.7) |
| 6 | Header totals | Unlabelled "Total" line at the end of each table | The simulator follows the real layout |
| 7 | Per-row date unknown | `Registration Date` on every row | Stored as `transaction_date`. The peer set still uses the bulletin week (FR-4-1) |

### Open points

1. Download the matching **Arabic** file and confirm it has the same tables.
2. Recheck one bulletin a few weeks before any production use, since the format changed between 2025 and 2026.

---

## MX-4 — Bank collateral system, MX-5 — Valuer panel register

These are internal bank systems with no public format. Their interfaces are designed by us: the contracts in CVA-SPEC §10.6 are the source of truth and are enforced by TST-27.