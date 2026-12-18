# CHG-JG-001: Percentile and bootstrap decisions (D-13 to D-16)          Status: Approved
## Request        what was asked
Record decisions D-13 to D-16, which settle how percentiles, a property's percentile among its peers, and the scorecard bootstrap confidence interval are calculated. These were left open by ADR-0010 as configuration values marked [ASSUMPTION — VERIFY]. Product owner asked for exactly four edits: the D-13 to D-16 rows in docs/spec-questions.md (Decided) and CVA-SPEC.md §23.1, and new wording for FR-4-4 and FR-6-2. Approved 18 Dec 2026.
## Spec changes   IDs added / changed / removed
- Added: D-13 (percentile method: linear interpolation, as Excel `PERCENTILE.INC`, for every percentile in the spec).
- Added: D-14 (a property's percentile among its peers: mid-rank, (peers below + ½ × peers equal) ÷ n × 100; rounded only for display).
- Added: D-15 (bootstrap: 10,000 resamples, configurable; 90% interval = 5th to 95th percentile of the resampled means using the D-13 method; deviations held at 4 decimal places of a percent).
- Added: D-16 (bootstrap seed: configured base seed, default 7319; each firm's seed derived from the base seed and the firm ID).
- Changed: FR-4-4 (states the percentile method and mid-rank; refers to D-13 and D-14).
- Changed: FR-6-2 (states the bootstrap settings and seed; refers to D-15 and D-16).
- Files: CVA-SPEC.md (§12 M4 FR-4-4, §12 M6 FR-6-2, §23.1), docs/spec-questions.md.
- No module spec exists yet (specs/ is empty), so no spec Change log line was added.
## Tasks          checklist, each ends with a passing test
No code exists yet (the skeleton is not built), so no tests or code are part of this change. When M4 and M6 are built, each of these needs a failing test first:
- [ ] FR-4-4: percentiles (P10, P25, median, P75, P90) use linear interpolation matching `PERCENTILE.INC` on fixed examples, as a property-based test in Decimal.
- [ ] FR-4-4: a property's percentile among its peers is the mid-rank, including ties, as a property-based test.
- [ ] FR-4-7 and FR-8-4: use the same percentile function (no second implementation).
- [ ] FR-11-3: the P1–P99 outlier check uses the same percentile function.
- [ ] FR-6-2: the bootstrap uses the configured resample count (default 10,000), and the interval is the 5th to 95th percentile of the resampled means.
- [ ] FR-6-2: the same inputs and base seed give the same interval. Changing one firm's data does not change another firm's interval (D-16).
- [ ] FR-6-8: the flag comparison uses the Decimal CI lower bound, with deviations at 4 decimal places of a percent.
## Proof          tests run, pull request link
No tests yet (no code). Spec diff in pull request https://github.com/jogendra12345/collateral-value-assurance/pull/1. No estimate ID recorded (not estimated with /estimate).
## Review         (added by /explain-diff when a human review is done)
