# ADR-0012: Benchmark applicability and area basis
Status: Accepted        Date: 2026-12-18
## Context
CVA-SPEC.md lists "benchmark applicability and area basis" among the ADRs for this version (§8.5, ENG-13). docs/architecture/stack-defaults.md has no default for it: it is a valuation-domain decision, not a technology choice.

The spec already fixes the rule:
- **Applicability:** the benchmark runs only for types in `benchmark_applicable_types`. The defaults are `vacant_land` on plot basis, `residence` on plot basis and `residential_unit` on unit basis. All other types get the info finding BM-NA with its fixed explanation (FR-4-0).
- **Like with like:** compare like with like (asset type, area basis, method), and say "not applicable" rather than produce a misleading indicator (DP12). The benchmark is a district-level reference range on a stated area basis, with a confidence level, only for asset types where a sales rate is meaningful (§10.7).
- **Peer set:** same district, type and area basis (FR-4-1).
- **Subject rate:** market value ÷ subject area on the feed's basis for that type. If that area is missing, the benchmark tab shows "Not comparable on feed basis" (a message, not a finding; FR-4-3, D-5).
- **Other users of the same rule:**
  - VR-01 uses applicable types only (FR-5-1).
  - The scorecard deviation metrics use applicable types and aligned basis (FR-6-2, FR-6-3).
  - The district index is per (district, type, basis) (FR-8-4).
- **Rates and areas:** every rate is stored as QAR/sqm with an explicit area basis (`plot`, `bua`, `unit`) (§3, §9). 1 sq ft = 0.09290304 sqm, with the source value and unit kept (FR-1-8, FR-AD-3).
- **Feed area unit and basis:** per MoJ type, from configuration, marked [ASSUMPTION — VERIFY] (MX-1, §10.2, V-1). Label → internal type and area basis from configuration; unknown labels are rejected (FR-AD-4).
- **Configuration ownership (§12.10):** benchmark applicability is owned by Feature B; property-type mappings are shared.
- **Policy as configuration:** policy is versioned configuration, and each finding stores `ruleset_version` (DP4).
- **Unverified values:** an unverified value is never used; dependent checks show "Not checked — input needs confirmation" (FR-1-7, §12.10).
- **Acceptance and tests:** R4, R6 and R7 get BM-NA only (AC-4-1); R7 has no BM red (AC-4-2); valuation-domain tests cover BM-NA for non-applicable types and basis alignment (TST-28).

Earlier decisions: pure domain (ADR-0001); Decimal statistics in domain (ADR-0010); simulated MX-1 feed with configured unit and basis (ADR-0011).

What the spec leaves open: what happens to a report comparable whose area basis differs from the feed's basis for the subject type. This affects comparable verification (FR-4-6, BM-02), selective comparables (FR-4-7, BM-03) and market drift (FR-4-8, BM-04).
## Options
1. **One versioned comparability policy, read by one pure domain function.**
   - How it works: one configuration entry in `config_version` maps each applicable type to its feed area basis. A single domain function returns "applicable on basis X" or "not applicable" (with the BM-NA text). M4, VR-01, the M6 deviation metrics and the district index all use it. Bases are never converted into each other.
   - Pros:
     - Matches FR-4-0, FR-4-3 and DP12 with no spec change.
     - One source of truth, so modules cannot disagree; one function to test (TST-28).
     - Pure and Decimal-only (DP3).
     - `ruleset_version` on every finding (DP4).
     - When the real MoJ basis is verified (V-1), only configuration changes.
   - Cons: applicability depends on type only, not method; a weaker reading of DP12's "same method", as FR-4-0 states.
2. **As Option 1, but applicability by (type, method):** benchmark only applicable types valued with the `comparison` method.
   - Pros: fully meets DP12 (type, basis and method).
   - Cons: a new rule not in FR-4-0, needing a /change and new BM-NA wording; no effect on R1–R8, where all applicable types use comparison.
3. **Allow converting between bases with configured ratios** (for example, a plot-basis rate estimated from BUA).
   - Pros: fewer "Not comparable on feed basis" results.
   - Cons: violates DP12 and the rule never to invent numbers; produces the misleading indicator §10.7 warns against.
## Decision
Option 1: one versioned comparability policy, read by one pure domain function used by every module that compares a value with market data. It records the spec's existing rule as one configured, tested source of truth, with no spec change, and keeps DP12 strict by never converting between bases.

Recorded rules:
- **Policy:**
  - The comparability policy is one configuration entry (`benchmark_applicable_types`), versioned in `config_version` (DP4) and owned by Feature B (§12.10).
  - It maps each applicable internal property type to its feed area basis. Install defaults: `vacant_land` → `plot`, `residence` → `plot`, `residential_unit` → `unit` (FR-4-0).
  - The feed's area unit and basis per MoJ label stay in the shared mapping files, marked [ASSUMPTION — VERIFY] until V-1 is verified (FR-AD-4).
- **One function:**
  - A single pure domain function takes an internal property type and the active policy. It returns either "applicable on basis X" or "not applicable" with the BM-NA explanation from FR-4-0.
  - It has no I/O and is used by M4 (FR-4-0 to FR-4-8), M5 VR-01 (FR-5-1), the M6 deviation metrics (FR-6-2, FR-6-3, FR-6-8) and the district index (FR-8-4).
  - No module keeps its own list of applicable types.
- **Property type:** the subject's property type is the extracted `property_type` (FR-1-5), as §12.10 states.
  - An unverified type means the check shows "Not checked — input needs confirmation", never BM-NA (FR-1-7).
- **Subject area:** the subject's area is the extracted field that matches the policy's basis: `plot` → `plot_area`, `unit` → `unit_area`, `bua` → `bua`.
  - If that field is `not_found`, the benchmark tab shows "Not comparable on feed basis" and no BM-01 is raised (FR-4-3, D-5).
  - If it is unverified, the check shows "Not checked — input needs confirmation" (FR-1-7).
  - Another basis's area is never used instead.
- **No conversion between bases:** bases are never converted into each other, and no coverage or efficiency ratios are used. Unit conversion within a basis (sq ft → sqm, 1 sq ft = 0.09290304 sqm) is allowed, with the source value and unit kept (FR-1-8, FR-AD-3).
- **Peers and index:** peer sets, district index cells and scorecard deviations always match on type and basis (FR-4-1, FR-8-4, FR-6-2). The basis is shown wherever a rate is shown (FR-4-10).
- **Exact arithmetic:** all rates and comparisons are in `Decimal` (ADR-0010, D-9). Each finding stores the `ruleset_version` of the policy it used (DP4).
- **Not decided here:** how to treat a report comparable whose basis differs from the feed's basis for the subject type. This is raised in docs/spec-questions.md, and must be decided before BM-02, BM-03 and BM-04 are built. Until then no behaviour is assumed in code.
## Consequences
- Easier:
  - One place to change applicability or basis; the modules cannot drift apart.
  - TST-28 tests one function, plus each caller's handling of its three outcomes (applicable, not applicable, not comparable / not checked).
  - Verifying the real MoJ basis (V-1) is a configuration change, recorded with a new `ruleset_version`.
  - Indicators are never built from converted or estimated areas.
- Harder:
  - Applicability by type only means a `residence` valued by an income method is still benchmarked. Making method part of applicability (Option 2) needs a /change first.
  - Properties whose report lacks the feed-basis area get no benchmark ("Not comparable on feed basis") rather than an approximate one. This is intended, but reduces coverage.
  - Changing `benchmark_applicable_types` changes BM-NA results and scorecard populations. Because it is shared with M5, M6 and the district index, changes need agreement between both features (§12.10), and the golden tests re-run.
- The comparable-basis question blocks BM-02, BM-03 and BM-04 implementation until answered.
## Affects
§3, §9, §10.2, §10.7, §12 (M4, M5, M6, 12.7, 12.10); FR-1-5, FR-1-7, FR-1-8, FR-4-0, FR-4-1, FR-4-3, FR-4-6, FR-4-7, FR-4-8, FR-4-10, FR-5-1, FR-6-2, FR-6-3, FR-6-8, FR-8-4, FR-AD-3, FR-AD-4; AC-4-1, AC-4-2; D-5, D-9; DP3, DP4, DP12; ENG-13; TST-28; V-1. Related: ADR-0001, ADR-0010, ADR-0011. Specs: no module specs exist yet (specs/ is empty); future specs for M4 market benchmark, M5 variance, M6 valuer scorecard and the district index (§12.7) use this policy. Also docs/spec-questions.md (comparable-basis question) and config/defaults/ (the `benchmark_applicable_types` default and the MoJ mapping files).
