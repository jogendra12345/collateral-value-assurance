# ADR-0010: Analytics and report generation
Status: Accepted        Date: 2026-12-18
## Context
CVA-SPEC.md §8.5 requires two technology decisions, made together here:
- **Statistics:** percentiles, bootstrap confidence intervals, deterministic with a seed.
- **Synthetic report generation:** fixed templates; can produce image-only (scanned) pages, hidden white text and Arabic text; refuses all URL fetching (SEC-84).

Statistics drive findings and bands in:
- **M4 benchmark:**
  - P10, P25, median, P75, P90, n, the subject's percentile and its deviation (FR-4-4)
  - BM-01 bands at 10% / 20% in either direction (FR-4-5)
  - BM-03 when all comparables ≥ P75 or the mean comparable percentile ≥ 80 (FR-4-7)
  - BM-04 when the |index change| > 8% (FR-4-8)
  - benchmark < 1 s per report (AC-4-3)
- **District index:** quarterly medians chained to base 100 and index changes (FR-8-4, FR-8-5).
- **M5 variance:** VR-01 > 10 pp; VR-02 10% / 20% (FR-5-1, FR-5-2).
- **M6 scorecard:**
  - mean signed deviation with a 90% bootstrap confidence interval (FR-6-2)
  - % above +10% (FR-6-3)
  - flag when n ≥ 20 and the CI lower bound > +5% (FR-6-8)
  - measured deviation within ±2 pp of the generator profile (AC-6-4)
- **Ingestion data quality:** outliers outside P1–P99 (FR-11-3).
- **Refresh:** scorecard aggregates and the district index are refreshed after each successful ingestion (FR-11-5, §8.4).

Principles that apply:
- maths is deterministic, in domain code (DP3)
- domain is pure, with no I/O or framework imports (§8.2, ENG-7)
- money is an exact decimal, never floating point (D-9)
- maths is tested with property-based tests (CLAUDE.md)
- golden findings must match the answer keys exactly (TST-7)

Synthetic reports R1–R8 (§11.5) are 15–30 pages. They include:
- a scanned page (R6 BUA, read through OCR: AC-1-3)
- an Arabic title-deed page (R6, FR-1-11)
- hidden white injection text (R8, TST-8)

The generator is deterministic (`CVA_SEED`, FR-SX-1).

Earlier decisions:
- ADR-0002: Python 3.12.
- ADR-0003: PostgreSQL `numeric`, mapped to `Decimal`.
- ADR-0006: Next.js with Recharts; charts drawn in the browser.
- ADR-0008: pypdfium2 and pikepdf, adopted instead of PyMuPDF. That ADR left open how the generator makes R6's scanned page.

Project constraint (from the product owner, not CVA-SPEC.md): all demo technology must be free to use (open source or free tier).

The stack default is pandas, numpy and scipy, with matplotlib for server-side SVG charts, plus WeasyPrint. numpy and scipy compute in float64. That conflicts with D-9, and it risks non-deterministic findings at band edges (for example, 9.9999999% compared with 10%).

The spec does not fix:
- the percentile interpolation method
- the definition of the subject's percentile rank
- the bootstrap resample count
- the bootstrap seed

These are numbers and rules that must not be invented in code.
## Options
Statistics:
1. **pandas, numpy, scipy, with matplotlib for server charts** (stack default).
   - Pros: fast; ready-made percentile and bootstrap functions; BSD, free.
   - Cons:
     - float64 conflicts with D-9, and floating-point results at band edges risk flipping findings (DP3, TST-7).
     - Large dependencies in a pure domain.
     - pandas is not needed at about 25k rows.
     - matplotlib duplicates the frontend charts (ADR-0006).
2. **Our own small statistics module in `domain/` using `decimal` and a seeded `random.Random`.**
   - Pros:
     - Exact `Decimal` end to end from `numeric` columns (D-9); exact band comparisons (DP3).
     - Pure standard library (§8.2, ENG-7).
     - Deterministic on every platform for a given seed.
     - Easy property tests.
     - No dependency to licence, patch or scan.
   - Cons:
     - We write percentile, percentile rank, median and bootstrap ourselves.
     - A Decimal bootstrap is slower than numpy.
3. **numpy/scipy computation, converted to Decimal at the domain boundary.**
   - Pros: fast; ready-made functions.
   - Cons: still floating point, so band-edge risk remains, hidden by rounding; two numeric worlds to keep consistent.

Synthetic report generation:
- **A. WeasyPrint with a `url_fetcher` that refuses every URL** (stack default).
  - Pros:
    - Fixed HTML/CSS templates with Jinja2 autoescaping.
    - White text by CSS.
    - Arabic shaping and right-to-left layout through Pango with an embedded font.
    - BSD-3, free.
  - Cons: system libraries (Pango); URL blocking is our own code and needs a test.
- **B. ReportLab (open-source edition).**
  - Pros: builds the PDF in code with no HTML, so no URL fetching.
  - Cons: Arabic needs extra libraries and is weaker; realistic 15–30-page reports in code are much more work.
## Decision
Statistics: Option 2, our own statistics module in `domain/` using Python's `decimal` and a seeded `random.Random`. pandas, numpy, scipy and matplotlib are not used.

Synthetic report generation: Option A, WeasyPrint with URL fetching blocked.

The statistics default was not chosen because there is a strong reason to depart from it: float64 arithmetic conflicts with D-9 and with DP3's deterministic findings at band edges. The report-generation default meets every §8.5 constraint and is kept.

Recorded rules:
- **Decimal for everything that drives a finding or a band.** Every value that drives a finding or a band is computed and compared as `Decimal`, from `numeric` columns through to the comparison, with no float anywhere in that path. This covers:
  - rates per sqm
  - percentiles and percentile ranks
  - medians and deviations
  - district index values and index changes
  - variances
  - bootstrap means and CI bounds

  Rounding (quantisation) is applied only where the spec defines a stored or displayed precision, never before a band comparison. A float type in the domain statistics module fails review and is blocked by a lint or type check.
- **Percentile method:** one method, implemented once in the domain and used by M4, the district index, M6 and ingestion data quality. The interpolation method and the percentile-rank definition are not fixed by the spec. They are raised in docs/spec-questions.md, and until answered they are configuration values marked [ASSUMPTION — VERIFY], never code constants.
- **Bootstrap CI (FR-6-2):**
  - **Fixed seed and resample count:** both come from configuration. The values are raised in docs/spec-questions.md and marked [ASSUMPTION — VERIFY] until answered. The same inputs, seed and count always give the same CI.
  - **Exact and fast:** deviations are `Decimal` values at a fixed precision. Inside the bootstrap they are scaled to integers (an exact, lossless conversion), resampled and summed as integers, then converted back to `Decimal`. So the result is exact, faster than Decimal arithmetic, and no float is used. The FR-6-8 comparison (CI lower bound > +5%) is made in `Decimal`.
  - **Background refresh keeps run time acceptable:** the bootstrap never runs in a request. It runs only in the scorecard refresh job in `worker` after a successful ingestion (FR-11-5, §8.4, ADR-0004), and the API reads the stored results. Its run time is measured and recorded in the performance report. It must not push first ingestion beyond NFR-7 (≤ 10 min install + first ingestion).
- **Benchmark requests:** the benchmark computes only percentiles and deviations for one peer set (no bootstrap), so it stays within AC-4-3 (< 1 s per report). Peer statistics are cached per (district, type, basis, window, data_version) (§8.4).
- **Charts:** all charts are drawn in the frontend (Recharts, ADR-0006): the S5 distribution, the S6 scatter and the scorecard visuals. The API returns the numbers, not images. Server-side charts are left for the later Credit Committee memo module (§5.2), which will need its own ADR.
- **Report generation:** WeasyPrint renders R1–R8 from fixed HTML/CSS templates in `synthetic/`, with Jinja2 autoescaping for all dynamic text.
  - **URL fetching blocked (SEC-84):** a custom `url_fetcher` refuses every URL (http, https, file and data URLs other than the embedded assets the generator passes in explicitly). Fonts and placeholder images are bundled locally. A test asserts that any template referencing an external URL fails to render.
  - **Hidden text:** R8's hidden text is white text set by CSS.
  - **Arabic:** R6's Arabic page uses an embedded Arabic-capable font with correct shaping and right-to-left direction.
- **R6 scanned page (without PyMuPDF):** the generator makes it in three steps, reusing the ADR-0008 libraries.
  1. WeasyPrint renders the full report to PDF.
  2. pypdfium2 renders the page that will be "scanned" to a raster image at a configured resolution.
  3. pikepdf replaces that page with a new page of the same size that contains only the image (no text layer).

  The generator then asserts, using the same pypdfium2 text extraction as M1, that the page yields fewer than 50 characters of text, so it will be OCR'd (FR-1-4), and that the BUA appears on no other page (AC-1-3). It fails otherwise (the §11.5 generator rule).
- **Boundaries:** the statistics module is pure domain code. WeasyPrint, pypdfium2 and pikepdf are used by the generator only in `synthetic/`, and are not installed in the production images.
## Consequences
- Easier:
  - Exact, reproducible findings at band edges.
  - No float/Decimal conversion bugs.
  - A pure, dependency-free domain statistics module that is easy to property-test (for example, P10 ≤ P25 ≤ median ≤ P75 ≤ P90; the CI contains the sample mean for symmetric data; results are identical for the same seed).
  - Fewer dependencies to scan.
  - Charts in one place (frontend).
  - The R6 scanned page uses the libraries we already have.
- Harder:
  - Percentile, percentile rank, median and bootstrap are our own code and must be specified and tested carefully.
  - The percentile method and the bootstrap seed and count depend on answers to spec questions. Until then, configuration values marked [ASSUMPTION — VERIFY] are used, and golden results may change when they are answered (a /change).
  - The bootstrap's integer scaling depends on a fixed deviation precision, which must be defined with it.
  - WeasyPrint needs Pango system libraries in the generator environment.
  - The custom URL blocker is security-relevant and must stay tested.
- docs/architecture/stack-defaults.md still lists pandas, numpy, scipy and matplotlib; it is a proposals file, and this ADR overrides it.
## Affects
§2.1, §5.2, §8.4, §8.5, §11.5, §12 (M4, M5, M6, 12.7, 12.8); FR-1-4, FR-4-4, FR-4-5, FR-4-7, FR-4-8, FR-5-1, FR-5-2, FR-6-2, FR-6-3, FR-6-8, FR-6-9, FR-8-4, FR-8-5, FR-11-3, FR-11-5, FR-SX-1; AC-1-3, AC-4-3, AC-6-4; SEC-84; D-9; DP3; ENG-6, ENG-7; TST-7, TST-8; NFR-7. Related: ADR-0001, ADR-0002, ADR-0003, ADR-0004, ADR-0006, ADR-0008. Specs: no module specs exist yet (specs/ is empty); future specs for M4 market benchmark, M5 variance, M6 valuer scorecard, the district index (§12.7), ingestion data quality (§12.8) and the synthetic generator (§11) follow these rules. Also docs/spec-questions.md (percentile method, percentile rank, bootstrap seed and resample count), docs/standards/stack.md (statistics and report generation entries) and docs/standards/coding-standards.md (no float in domain statistics).
