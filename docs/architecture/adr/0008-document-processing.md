# ADR-0008: Document processing
Status: Accepted        Date: 2026-12-18
## Context
CVA-SPEC.md §8.5 requires three related technology decisions, made together here because they form one pipeline in M1:
- **PDF text extraction and page rendering:** per-page text with page mapping; page images for the viewer.
- **OCR engine:** English and Arabic; runs offline.
- **Fuzzy text matching:** token-set similarity on a 0–100 scale (FR-1-7).

Other requirements that shape the choice:
- **Pipeline:** split pages, store per-page text and render page images (FR-1-3); pages with fewer than 50 characters of text are OCR'd for English and Arabic with `is_ocr = true` (FR-1-4); extract Arabic passages from the R6 title-deed page (FR-1-11, SHOULD).
- **Citation verification:** quote vs page text, token-set similarity ≥ 90 (FR-1-7).
- **Acceptance:** AC-1-2 (≥ 95% citation-verified) and AC-1-3 (R6 BUA read from the OCR'd page).
- **Upload safety before any parsing (FR-1-2):** magic-byte check, size and page limits, and rejection of encrypted PDFs and PDFs with JavaScript, launch actions or embedded files (SEC-30); malicious-file corpus (SEC-35, TST-10).
- **Worker isolation:** parsing and OCR only in `worker`, with a timeout and memory limit per job (SEC-33).
- **Viewer:** server-rendered page images with highlighted quotes (FR-9-1, SEC-83). ADR-0006 depends on this decision for text coordinates.
- **Untrusted text:** document text is untrusted and goes to the LLM only in delimited data blocks (SEC-40). R8's hidden white text must be extracted, so the injection test is real (TST-8, SEC-43).
- **Performance:** a 30-page report end to end ≤ 90 s live and ≤ 10 s on replay (NFR-1).
- **Offline:** no egress (NFR-8).

Earlier decisions: Python 3.12 (ADR-0002); Celery workers (ADR-0004); page images stored in SeaweedFS (ADR-0005); Next.js viewer with highlight overlays (ADR-0006).

Project constraint (from the product owner, not CVA-SPEC.md): all demo technology must be free to use (open source or free tier).

The stack default in docs/architecture/stack-defaults.md is PyMuPDF. PyMuPDF is AGPL-3.0 or commercially licensed (Artifex). It is a library loaded inside the backend process, so offering CVA to bank users over a network would require releasing the CVA backend source under AGPL, or buying a commercial licence.
## Options
1. **PyMuPDF; Tesseract (`eng`, `ara`) via pytesseract; rapidfuzz** (stack default).
   - Pros:
     - Fast, with per-page text and character/word coordinates, rendering, and detection of encryption, JavaScript and embedded files.
     - Good Arabic handling.
     - Tesseract is offline, supports English and Arabic, and gives word boxes on OCR'd pages.
     - rapidfuzz `token_set_ratio` is exactly the FR-1-7 measure.
   - Cons:
     - AGPL-3.0 inside our process: source disclosure or a paid licence at the bank pilot.
     - C parser of untrusted input (applies to all options).
2. **pypdfium2 (PDFium) for text and rendering; pikepdf (qpdf) for structural safety checks; Tesseract via pytesseract; rapidfuzz.**
   - Pros:
     - All permissively licensed: pypdfium2 Apache-2.0/BSD-3, PDFium BSD-3, pikepdf MPL-2.0 used unmodified, Tesseract and pytesseract Apache-2.0, rapidfuzz MIT. Free for the demo and the pilot.
     - PDFium is heavily fuzzed (used by Chrome); fast rendering; per-page text with character boxes.
     - pikepdf gives a clean, separate structural check for SEC-30.
     - Tesseract and rapidfuzz as in Option 1.
   - Cons:
     - Two PDF libraries.
     - PDFium may return Arabic in visual order, so normalisation is needed.
     - Lower-level text API means more adapter code.
3. **pdfplumber/pdfminer.six for text; pypdfium2 for rendering; pikepdf; Tesseract; rapidfuzz.**
   - Pros: MIT licences; rich layout detail, which could detect white-on-white hidden text.
   - Cons:
     - Pure Python and much slower (risk to NFR-1 replay ≤ 10 s).
     - Weaker on unusual fonts and Arabic.
     - Three PDF libraries.
## Decision
Option 2: pypdfium2 (PDFium) for per-page text with character boxes and for page rendering; pikepdf (qpdf) for structural safety checks; Tesseract with the `eng` and `ara` language packs, called through pytesseract, for OCR; rapidfuzz `token_set_ratio` for citation verification.

The stack default (PyMuPDF) was not chosen because there is a strong reason to depart from it. Its AGPL-3.0 licence, inside our own process, would oblige source disclosure or a paid licence once CVA is offered to a bank. Option 2 meets every CVA-SPEC.md §8.5 constraint for the three rows, is free for the demo and the pilot, and provides the text coordinates ADR-0006 needs.

Recorded rules:
- **Order of steps:** the upload security pipeline completes before any parsing (FR-1-2):
  - magic bytes and size limit (SEC-30)
  - antivirus scan (SEC-31)
  - pikepdf structural check: reject encryption (`/Encrypt`), JavaScript, `/OpenAction` or `/Launch` actions, `/EmbeddedFiles`, page count above the limit, and malformed files that qpdf cannot open
  - only then PDFium text extraction and rendering
- **Isolation:** pikepdf, PDFium and Tesseract run only in `worker`, in a child process with CPU-time and memory limits and a timeout per job, all from configuration (SEC-33). A crash or limit breach fails the job visibly; it never takes down the worker.
- **Text and coordinates:** for each page, store the extracted text and the character/word boxes needed to locate a quote on the page image (FR-1-3, FR-9-1). Hidden or white text is extracted like any other text, never dropped silently, and is treated as untrusted (SEC-40, TST-8).
- **OCR:** a page with fewer than 50 characters of extracted text is rendered and OCR'd with Tesseract `eng+ara`; `is_ocr = true`; Tesseract word boxes give coordinates for highlights (FR-1-4). The 50-character threshold and OCR settings come from configuration (ENG-6). Tesseract runs offline with bundled language data (NFR-8).
- **Arabic:** Arabic text from PDFium and from Tesseract is normalised to logical order in an adapter step before storage, and tested on R6 (FR-1-11).
- **Citation verification:** rapidfuzz `token_set_ratio` (0–100) between the quote and the stored page text; the threshold (90) comes from configuration (FR-1-7). The comparison runs in domain-facing code with no I/O, behind a small interface, so it can be property-tested.
- **Rendering:** page images are rendered at a configured resolution, encrypted and stored in object storage (ADR-0005, SEC-25), and served only through the API (SEC-83).
- **Boundaries:** all libraries are used only in adapters (ADR-0001). Domain and application code see only page text, OCR flags and boxes.
## Consequences
- Easier:
  - No licence cost or source-disclosure obligation for the demo or the pilot.
  - A hardened, widely fuzzed PDF engine.
  - Fast rendering and text extraction, within NFR-1.
  - A separate, testable structural safety check (SEC-30, TST-10).
  - Highlight coordinates for both text and OCR'd pages.
  - An exact library match for the FR-1-7 measure.
- Harder:
  - Two PDF libraries to keep patched and scanned.
  - More adapter code to build per-page text and word boxes from PDFium's lower-level API.
  - Arabic logical-order normalisation is our own code and needs tests on R6. If it proves unreliable, FR-1-11 (SHOULD) is first on the §21 cut list.
  - Tesseract binaries and the `eng`/`ara` language data must be in the worker image (ADR-0007), which increases its size.
  - Arabic OCR accuracy must be measured on R6 (AC-1-3), not assumed.
- The §9 data model has `page_no` and `quote` but no field for text coordinates. Storing the boxes needs a spec change for M1 (see Affects).
- docs/architecture/stack-defaults.md still lists PyMuPDF; it is a proposals file, and this ADR overrides it.
## Affects
§8.5, §9 (`report_page`, `extracted_field`), §12.9; FR-1-2, FR-1-3, FR-1-4, FR-1-7, FR-1-11, FR-9-1; AC-1-2, AC-1-3; SEC-25, SEC-30, SEC-31, SEC-33, SEC-35, SEC-40, SEC-43, SEC-83; ENG-6; TST-8, TST-10; NFR-1, NFR-8. Related: ADR-0001, ADR-0002, ADR-0004, ADR-0005, ADR-0006, ADR-0007. Specs: no module specs exist yet (specs/ is empty); the future specs/m1-intake-extraction/spec.md (M1) and the review workspace viewer spec (§12.9) depend on this decision. Also docs/standards/stack.md (PDF, OCR and fuzzy matching entries).
