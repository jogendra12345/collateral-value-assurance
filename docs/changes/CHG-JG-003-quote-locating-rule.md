# CHG-JG-003: Rule for locating a quote on the page (D-17)          Status: Approved
## Request        what was asked
Record decision D-17: how a quote is located on the page for highlighting. This closes the gap found in CHG-JG-002: a quote can pass citation verification (FR-1-7) without matching the page word for word. Product owner asked for exactly these edits: the D-17 row in docs/spec-questions.md (Decided) and CVA-SPEC.md §23.1, a reference to D-17 in FR-9-1, and then a tie rule added to D-17. Approved 18 Dec 2026.
## Spec changes   IDs added / changed / removed
- Added: D-17. Normalise the quote and the page words: lowercase, no punctuation or extra spaces, Arabic as ADR-0008.
  - Look for an exact run of consecutive words first.
  - Otherwise take the window of the same word count with the best FR-1-7 token-set score, if ≥ 90 (configurable).
  - If several places match equally, take the first one on the page.
  - Otherwise show "Quote not located on page".
- Changed: FR-9-1. Highlights use the stored word positions (FR-1-3) and the locating rule in D-17.
- Files: CVA-SPEC.md (§12.9 FR-9-1, §23.1), docs/spec-questions.md.
- No module spec exists yet (specs/ is empty), so no spec Change log line was added.
## Tasks          checklist, each ends with a passing test
No code exists yet (the skeleton is not built), so no tests or code are part of this change. When the viewer is built, each of these needs a failing test first:
- [ ] FR-9-1: normalisation ignores case, punctuation and extra spaces on both the quote and the page words; Arabic follows the ADR-0008 normalisation.
- [ ] FR-9-1: an exact run of consecutive words is chosen before any fuzzy window.
- [ ] FR-9-1: without an exact run, the window of the same word count with the best token-set score is chosen if the score is ≥ the configured threshold (default 90).
- [ ] FR-9-1: when several places match equally, the first one on the page is chosen.
- [ ] FR-9-1: below the threshold, the page shows "Quote not located on page" and the quote text.
- [ ] FR-9-1: property-based test. A quote taken verbatim from any page is always located at its first occurrence.
## Proof          tests run, pull request link
No tests yet (no code). Spec diff in pull request https://github.com/jogendra12345/collateral-value-assurance/pull/1. No estimate ID recorded (not estimated with /estimate).
## Review         (added by /explain-diff when a human review is done)
