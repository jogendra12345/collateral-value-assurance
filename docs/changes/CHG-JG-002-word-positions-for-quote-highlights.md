# CHG-JG-002: Word positions per page for quote highlights          Status: Approved
## Request        what was asked
Store word positions per page so the viewer can highlight quotes. This is a follow-up from ADR-0008, which noted that §9 had `page_no` and `quote` but nowhere to store text coordinates. Product owner asked for exactly three edits to CVA-SPEC.md: the §9 `report_page` row, FR-1-3 and FR-9-1. Approved 18 Dec 2026.
## Spec changes   IDs added / changed / removed
- Changed: §9 `report_page`. Adds `words` (structured: each word's text and its box on the page image, used to highlight quotes, FR-9-1).
- Changed: FR-1-3. Each page's text is stored with each word's position on the page image, from the text layer or from OCR for OCR'd pages.
- Changed: FR-9-1. Highlights use the stored word positions (FR-1-3). If the quote cannot be located on the page, the page is shown with the message "Quote not located on page" and the quote text.
- Files: CVA-SPEC.md (§9, §12 M1 FR-1-3, §12.9 FR-9-1).
- No module spec exists yet (specs/ is empty), so no spec Change log line was added.
- Open point (not decided here): how a quote is located among the stored words. A quote can pass citation verification (token-set ≥ 90, FR-1-7) without matching the page word for word, so the locating rule decides when "Quote not located on page" appears. It must be decided before M1 or the viewer is built.
## Tasks          checklist, each ends with a passing test
No code exists yet (the skeleton is not built), so no tests or code are part of this change. When M1 and the viewer are built, each of these needs a failing test first:
- [ ] FR-1-3: for a text-layer page, `report_page.words` holds each word's text and its box on the rendered page image (pypdfium2, ADR-0008).
- [ ] FR-1-3: for an OCR'd page (R6), `report_page.words` comes from Tesseract word boxes and `is_ocr = true`.
- [ ] FR-1-3: word boxes line up with the stored page image at its rendered resolution.
- [ ] FR-9-1: clicking a finding opens its page with the quote highlighted from the stored word positions.
- [ ] FR-9-1: when the quote cannot be located, the page is shown with "Quote not located on page" and the quote text.
- [ ] FR-9-1: word text is never written to logs (SEC-27) and is rendered escaped (SEC-52).
## Proof          tests run, pull request link
No tests yet (no code). Spec diff in pull request https://github.com/jogendra12345/collateral-value-assurance/pull/1. No estimate ID recorded (not estimated with /estimate).
## Review         (added by /explain-diff when a human review is done)
