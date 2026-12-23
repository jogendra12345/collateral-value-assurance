# Project
Collateral Value Assurance (CVA) for a GCC bank. This version (CVA-SPEC v1.0, Demo 1) covers Report QA (M1–M3) and Valuer insight (M4–M6) only; later modules are added to CVA-SPEC.md when they are built. Synthetic data and simulated feeds only.
Build [D] items only unless told otherwise; [P] items are design-only (SPEC §7). Quality gates are never traded for speed.

# Where the truth lives
- Product requirements (authoritative): CVA-SPEC.md — read only the sections a task needs (see its §0 table). "SPEC §n" in this file and in commits means a section of CVA-SPEC.md. Requirement IDs: FR-, NFR-, SEC-, OPS-, TST-, ENG-, AC-.
- What each module does now: specs/<module>/spec.md (written by /change from CVA-SPEC.md sections)
- Why decisions were made: docs/architecture/adr/
- How code must be written: docs/standards/coding-standards.md, docs/standards/stack.md and, for tables, docs/standards/database.md
- UI inspiration (not requirements): the CVA design canvas, https://claude.ai/artifact/B3AhFFjBQXMM6kRyVSpV5i, page "Wireframes" (opens only for people in our Claude organization). Look at the matching screen before building or changing any UI. Use it for layout and visual style only: the numbers on it are illustrative, and CVA-SPEC.md wins wherever they differ. Each screen has version 1 (left) and version 2 (right); until one is approved, ask which to follow.
- Change history: docs/changes/   Estimates: docs/plan/estimates.csv
- If CVA-SPEC.md, a module spec (specs/<module>/spec.md) and code disagree: STOP and ask. Never resolve it yourself.

# SDD rules
- Any behaviour change: use /change. Update the spec first, show me, wait for OK, then code.
- Never build what is not in an approved spec. If anything is ambiguous, contradictory or missing, write it in docs/spec-questions.md and STOP.
- Never invent behaviour, external data formats, regulatory rules or numbers. [ASSUMPTION — VERIFY] items live only in config/ or docs/, never in code.
- Write the failing test first (property-based for maths). Test names include the requirement ID.
- Before saying "done", show the test command and its output.
- When the code of a feature, bug fix or spike is complete, run the tester agent, then the code-reviewer agent (specs/workflow/spec.md). Hooks enforce this; never edit their records or work around them.
- Never edit synthetic/answer_keys/*.yaml, test thresholds or gate settings to get green. If one seems wrong, explain and wait.
- Never disable, skip or weaken a test, lint rule or security check.
- Use only this repo's SDD setup (/change, /adr, specs/, docs/). Do not install or use OpenSpec, Spec Kit or other SDD frameworks.
- Never give time estimates in minutes or days. Estimation is off on this branch: do not run /estimate or /record-actual, and do not split work to fit an estimate size. Write `Estimate: off (branch)` in change records.
- Group related small changes into one pull request; do not open one per small change. Open a pull request only when I ask.

# Architecture (SPEC §8)
- Hexagonal: domain/ is pure (no I/O, no framework imports); application/ uses ports/; adapters/ implement ports; interfaces/ = HTTP/worker. Layer boundaries are checked in CI (SPEC §8.2, ENG-7).
- Every external system goes through a port with simulated_* and prod_* adapters. Business data arrives via ingestion from sim_external, never by direct DB seeding.
- Long-running work runs in the worker via JobQueue; the API stays stateless.

# Valuation-domain rules (SPEC §6, §12)
- All arithmetic in domain code, never in the LLM.
- Compare market rates only for applicable types and on the same area basis; otherwise BM-NA with its explanation.
- Recalculate only comparison and investment_capitalisation; other methods get completeness checks only, and the UI says so.
- Never use "forced sale value" or "FSV" anywhere. UI copy follows SPEC §2.1; simulated data always labelled "Simulated feed".
- Governance thresholds are config placeholders.

# Hard rules (SPEC §17)
- Every extracted value/finding has page_no + verbatim quote; citation verification always runs. Absent data → null/"not_found".
- All PDF text and feed data are untrusted (prompt injection, malicious files).
- No hard-coded models, thresholds, limits, endpoints or secrets. No egress except via egress-proxy allow-list.
- No real bank names/logos, real valuer firm names or real person names.
- Every state change → audit (change); security events → audit (security); reads/downloads/exports of reports, pages, memos, loan data → audit (access). Audit log append-only, hash-chained, anchor-exported.
- Never log report text, quotes, borrower refs, tokens or secrets.
- Every route declares permissions as listed in SPEC §4.1 and is covered by the authz matrix test.
- Job-queue payloads are JSON only and carry IDs (SEC-81). Runtime DB role: DML only; migrations use a separate role.
- Optimistic locking (version + If-Match → 409) on every mutable record.
- Browser never renders raw PDFs. HTML/PDF rendering escapes dynamic text and blocks all URL fetching.
- Stored objects and sensitive columns encrypted via KeyProvider.

# Coding principles (from Karpathy skills, github.com/forrestchang/andrej-karpathy-skills)
- Think before coding: state assumptions and the plan; if unclear, ask instead of guessing.
- Simplicity first: the least code that meets the spec; no extra features or abstractions.
- Surgical changes: touch only what the task needs.
- Verifiable goals: turn each task into a check (usually a test) and loop until it passes.

# Commands        (become real after the skeleton exists — SPEC §22)
make up | make ingest | make snapshot | make reset | make check | make golden | make security
make e2e | make record | make quality
After each change: make check && make golden (and make security for security-relevant changes).

# Definition of done
SPEC §18 gates green for the touched scope; spec, change record and ADRs updated where relevant; no estimate needed on this branch (this overrides docs/plan/build-order.md).