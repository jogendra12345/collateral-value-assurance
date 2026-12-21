# CHG-JG-016: secrets job in CI (F1f-1b-2)          Status: Done
## Request        what was asked
F1f-1b-2 secrets job in CI (F-JG-011, SEC-28, SEC-61, PLT-010): add job `secrets` to ci.yml on every pull request and push to main, under the workflow's `permissions: contents: read`, checkout pinned to the same SHA with fetch-depth: 0. Steps, all in one bash `run` with `set -euo pipefail`: download gitleaks_8.30.1_linux_x64.tar.gz from the official release URL with `curl --fail --location --proto '=https'`; verify it with `grep ' gitleaks_8.30.1_linux_x64.tar.gz$' .github/gitleaks/gitleaks_8.30.1_checksums.txt | sha256sum --check --strict -` before extracting; extract only the `gitleaks` member; run `env -i PATH="$PATH" HOME="$HOME" ./gitleaks git --redact --verbose` so no GITLEAKS_ variable (or any other) reaches it. No cache for the binary. Update PLT-010 with this. Tests: the job matches PLT-010 exactly (steps in order, checksum before extraction, same command, env -i, no GITLEAKS_ anywhere in the job, pinned checkout, full history); actionlint passes. No throwaway PR with a secret: this PR's own `secrets` run on the real history is the proof. After merging, `secrets` becomes a required check in the ruleset. Housekeeping: F-JG-010 actual recorded, F1f-1b-1 ticked, CHG-JG-015 pull request #16 (merged).
## Spec changes   IDs added / changed / removed
- Changed: PLT-010 adds the CI job `secrets`, its exact script, the proof on GitHub and the branch-protection step; "Updating gitleaks" and "Checked by" extended; new scenario "secret scan in CI"; "pins weakened" covers the job.
- Changed: PLT-009 states the workflow's jobs are exactly `spec-check`, `backend` and `secrets`.
- Decided at approval (product owner): all seven proposed points: `--proto-redir '=https'` added; explicit `--output`; `shell: bash`; the files land in the checked-out folder, untracked; `tar` extracts the stored member `gitleaks`, safe because the checksum has already proved the archive is the official one; the test builds the expected script from the helper's constants; gitleaks skips merge-commit diffs (known limit).
- Changed after review: PLT-009's "added later" sentence now says gitleaks over the history is the `secrets` job.
- CVA-SPEC.md: no change.
- Dependencies: none new. The job uses `curl`, `grep`, `sha256sum`, `tar` and `env` from the Ubuntu runner, and actions/checkout at the PLT-009 SHA.
## Tasks          checklist, each ends with a passing test
- [x] `secrets` job in `ci.yml`: id and name `secrets`, `ubuntu-latest`, checkout at the PLT-009 SHA with `fetch-depth: 0`, one `shell: bash` step with exactly PLT-010's five lines
- [x] Tests in `backend/tests/test_platform_ci.py`: `test_plt_010_secrets_job_matches_the_spec` (workflow keys, triggers, permissions; whole job equal, the script built from the helper's URL, file name, program name, checksums path and command), `test_plt_010_secrets_job_checks_before_it_extracts_and_runs` (curl → grep/sha256sum → tar → env -i), `test_plt_010_secrets_job_has_no_gitleaks_variable` (no `GITLEAKS_` in the workflow file, no `env` on the job or its steps); PLT-009 job set now `spec-check`, `backend`, `secrets`; actionlint passes (PLT-009 test)
- [x] Reviewer: PLT-010 test now also checks the workflow's triggers and permissions and scans the whole workflow file for `GITLEAKS_`; program name taken from the helper; stale PLT-009 sentence fixed
- [x] Proof: this pull request's `secrets` run on the real history passes
## Proof          tests run, pull request link
- `uv run --directory backend pre-commit run --all-files`: all six hooks Passed
- `uv run mypy`: Success: no issues found in 14 source files
- `uv run ruff check`: All checks passed!; `uv run ruff format --check`: 38 files already formatted
- `uv run lint-imports`: Contracts: 5 kept, 0 broken.
- `uv run pytest -q`: 231 passed (Windows)
- Proof on GitHub, pull request #17 (run 50799509294): `secrets` passed; log `gitleaks_8.30.1_linux_x64.tar.gz: OK` (checksum before extraction), 30 commits scanned, no leaks found; `backend` passed (231 passed); `spec-check` passed. After merge, the `main` ruleset requires `backend`, `spec-check` and `secrets`.
- Estimate: F-JG-011
- Pull request: #17 (merged)
## Review         (added by /explain-diff when a human review is done)
