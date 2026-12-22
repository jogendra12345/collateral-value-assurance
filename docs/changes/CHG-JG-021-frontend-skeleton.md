# CHG-JG-021: Frontend skeleton with strict typing and lint (F1d)          Status: Done
## Request        what was asked
PR 3 of the rest of F1 (product owner, 22 Dec 2026): /change F1d Frontend skeleton with strict typing and lint, with a test (ENG-2, ADR-0006, stack.md; Estimate: paused (F1)), one change record, a new module spec for the frontend. Fast mode: design and spec diff in one stop. The request's seven points:
1. Stack per stack.md and ADR-0006: Next.js (App Router), TypeScript strict, ESLint + Prettier, Vitest + Testing Library; an empty start page; no Tailwind or shadcn yet unless there is a reason now.
2. Node pinned exactly (how it is installed on Windows and in CI); every package pinned exactly, each release at least 7 days old; npm with `package-lock.json` (integrity hashes) and `npm ci` only; `ignore-scripts=true` unless a package truly needs an install script; how Next.js security releases get in fast despite the cooldown.
3. No escape hatches: no `eslint-disable` (inline config off), no `@ts-ignore`, `@ts-expect-error` or `@ts-nocheck`, no explicit `any`, no `prettier-ignore`, no `dangerouslySetInnerHTML`, each with a test.
4. ADR-0006 rules that apply now: telemetry off, no external CDNs or Google Fonts downloads, nothing secret in the frontend.
5. CI job `frontend`: required check, `timeout-minutes: 30`, actions pinned by SHA including `setup-node`; locked install, lint, format check, typecheck, tests, build.
6. Security joins: Semgrep over `frontend/` with the pinned rules' JavaScript and TypeScript folders; OSV-Scanner on `frontend/package-lock.json`; a Dependabot `npm` entry with the 7-day cooldown; gitleaks already covers it; spec-check's `CODE_PATHS` already has `frontend/`.
7. Exceptions: none expected; fix code first; stop and show any finding that cannot be fixed.
Facts checked for the design (22 Dec 2026): Node 26.15.0 is the newest Node 26 LTS release at least 7 days old (26.15.1 is 5 days old); every package version is the newest at least 7 days old that the others accept (TypeScript 6.0.3, not 7, and ESLint 9.39.5, not 10, because of peer ranges); with `npm install --before` the whole tree (506 packages) resolves at least 7 days old, every package has a `sha512` integrity hash, and only `fsevents` (optional, macOS only) has an install script; OSV-Scanner finds nothing in that lock; the pinned Semgrep JavaScript and TypeScript rules give one `INFO` result on a minimal page; their path patterns have at most one `*`; GitHub's documentation says Dependabot's cooldown applies to version updates only, not security updates.
Design and spec approved (product owner, 22 Dec 2026) with these changes:
1. Node 26.15.0 on the developer laptop: replace 24.18.0 with the official Windows installer, checksum-checked; Claude gives the exact steps when they are needed.
2. Frontend pre-commit hooks in this PR (ENG-11): local hooks for ESLint, the Prettier check and the typecheck, run on `frontend/` changes, in the PLT-007 style; PLT-007 and its tests updated.
3. Frontend coverage gate (TST-2, at least 70% on logic components): deferred; a line under F2 in docs/plan/build-order.md so it is not lost.
4. The pull-request template says "all required checks pass" (no count, no list); the README's CI line lists all six required checks.
5. A test that `frontend/telemetry.env` holds exactly `NEXT_TELEMETRY_DISABLED=1` and nothing else.
Housekeeping: F1f-1, F1f-1c, F1f-1d and F1f-1e ticked; CHG-JG-020 #21 (merged).
## Spec changes   IDs added / changed / removed
- New spec `specs/frontend/spec.md`: FE-001 project and start page, FE-002 Node.js and npm pinned, FE-003 dependencies pinned and locked, FE-004 strict TypeScript, FE-005 lint and format, FE-006 no escape hatches, FE-007 ADR-0006 rules (telemetry, other hosts, secrets), FE-008 frontend checks in CI.
- Changed: PLT-009 jobs add `frontend`; six required checks; `actions/setup-node` v7.2.0 in the pinned actions.
- Changed: PLT-012 adds the `npm` entry for `/frontend`; the Node.js version is updated by hand.
- Changed: PLT-014 Semgrep also runs the `javascript/` and `typescript/` rules over `frontend/`; the rule path-pattern guard covers all three folders.
- Changed: PLT-015 OSV-Scanner adds `frontend/package-lock.json`.
- Changed (approval): PLT-007 adds three frontend hooks; FE-007 checks `telemetry.env` holds exactly one line.
- Changed (implementation): PLT-009's `backend` job gets step 3, install Node.js as in `frontend`, because the PLT-007 hook tests install the frontend in their temporary repository; later steps renumbered (PLT-011 references and test names follow).
- Changed (review): FE-001 lists the exact scripts (with `start`) and `package.json` keys; FE-004 adds the exact `include`/`exclude`; FE-005 checks the ignore lists and scripts; FE-006 says an inline disable comment fails through `--max-warnings 0` (`reportUnusedDisableDirectives` removed: it never fires with inline config off); FE-007 also bans `globalThis.process.env`, `process`/`node:process` imports and `@next/font/google` and subpaths; PLT-007, PLT-012 and PLT-014 text corrected; PLT-012 says a Dependabot npm bump needs FE-003 and its test updated, like an action pin.
- Changed (product owner decision after review, 22 Dec 2026): FE-003's test checks that every dependency version is exact (`x.y.z`) and that the lock file has an integrity hash for every package; it does not list each version, so Dependabot npm bumps need no spec change (FE-003 and PLT-012 wording to match). The `backend` job's Node.js step 3 approved.
- CVA-SPEC.md: no change. No new ADR: the stack is ADR-0006 and ADR-0017; this change picks versions and settings.
## Tasks          checklist, each ends with a passing test
- [x] `frontend/` project, start page and Vitest + Testing Library test (FE-001)
- [x] Node.js and npm pins, `.npmrc`, exact versions, lock file with integrity hashes (FE-002, FE-003)
- [x] Strict `tsconfig.json` and typecheck (FE-004)
- [x] ESLint and Prettier configuration (FE-005)
- [x] Escape-hatch rules and their tests (FE-006)
- [x] Telemetry, other-host and secret rules and their tests (FE-007)
- [x] `frontend` CI job and its test (FE-008, PLT-009)
- [x] Dependabot `npm` entry (PLT-012), Semgrep over `frontend/` (PLT-014), OSV-Scanner on the npm lock (PLT-015), with tests
- [x] Frontend pre-commit hooks (PLT-007), with tests
- [x] README setup steps for Node.js and the frontend; README CI line lists the six required checks; template says "all required checks pass"
- [x] TST-2 frontend coverage gate line under F2 in the build order
- [ ] Owner: add `frontend` to the required checks of ruleset "main" (after merge)
## Proof          tests run, pull request link
- Reviewer agent (spec vs code and tests): 4 medium, 8 low findings. All fixed except item 12 (Dependabot's npm updater may stop on `engine-strict`; to watch in the PLT-012 first run, written into PLT-012).
- Run locally on 22 Dec 2026, Windows 10, Node.js 26.15.0 (official zip, SHA-256 checked against SHASUMS256.txt), uv 0.13.15:
  - backend: `uv sync --locked`, `uv lock --check`, ruff check, ruff format --check, mypy, lint-imports: all exit 0; `uv run pytest`: 482 passed, coverage 97.44%; domain + application gate 100%; security tools gate 97.31%.
  - gates: bandit 0 blocking; semgrep (python, javascript, typescript rules) 0 blocking, 1 excepted (verified_binary), 1 not blocking (`jsx-not-internationalized` INFO, `frontend/app/page.tsx:2`); pip-audit 0 blocking, 6 excepted; osv-scanner (three locks) 0 blocking, 6 excepted.
  - frontend: `npm ci` (416 packages), `npm run lint`, `npm run format:check`, `npm run typecheck`, `npm test` (39 passed), `npm run build`: all exit 0.
  - `pre-commit run --all-files`: all nine hooks passed (four backend, three frontend, gitleaks, actionlint).
  - Telemetry: `next telemetry status` through `telemetry.env` says opted out; without it, enabled.
- Estimate: paused (F1)
- Pull request: not opened yet
## Review         (added by /explain-diff when a human review is done)
