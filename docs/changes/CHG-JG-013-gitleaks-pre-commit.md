# CHG-JG-013: gitleaks secret scan in pre-commit (F1c-2)          Status: Done
## Request        what was asked
F1c-2 gitleaks secret scan in pre-commit (F-JG-008, SEC-28, ENG-11, ADR-0017). No ADR: ADR-0017 already chose gitleaks in pre-commit; installation is a spec detail. Use the official gitleaks pre-commit hook repository with `rev` frozen to the release's commit SHA (tag in a comment), and pin the Go version with `language_version` so pre-commit builds the same gitleaks every time; no Go install needed on the machine if pre-commit can fetch it. The hook scans staged changes before every commit with gitleaks' default rules and no allowlist. Record this as a new requirement in specs/platform/spec.md (including that the first commit after install downloads and builds gitleaks once). Before writing tests, confirm on this Windows machine that `pre-commit run gitleaks --all-files` works. Tests: in a temporary git repo with the hooks installed, a commit adding a fake secret (built at run time, never written in the test file) is blocked by the gitleaks hook, and a clean commit passes. Housekeeping: F-JG-007 actual recorded, F1c-1 ticked, CHG-JG-012 pull request #12 (merged).
## Spec changes   IDs added / changed / removed
- Added: PLT-008 Secret scan before commit (SEC-28, ENG-11, ADR-0017, stack.md).
- Added beyond the request, approved by the product owner: "no allowlist" spelled out as no `.gitleaks.toml`, no `.gitleaksignore` and no inline allow comments in the repository, with a test.
- Changed: PLT-007 points to PLT-008 for the secret scan; spec Source line adds SEC-28 and PLT-008.
- CVA-SPEC.md: no change. No ADR (ADR-0017 chose gitleaks in pre-commit).
- Dependencies (coding-standards §7): gitleaks v8.30.1 (MIT licence), built by pre-commit from the official hook repository; Go 1.24.11 (BSD-3-Clause) downloaded by pre-commit. Neither is a Python dependency or in `uv.lock`.
## Checked before tests (this Windows machine, scratch repository)
- Go is not installed; `pre-commit run gitleaks --all-files` with the pinned `rev` and `language_version: 1.24.11` downloaded Go, built gitleaks and passed (first run 2 min 24 s).
- With the hooks installed, a commit adding a fake GitHub token generated at run time was blocked: "Detect hardcoded secrets ... Failed", RuleID `github-pat`, Secret REDACTED, HEAD unchanged. A clean commit passed.
## Tasks          checklist, each ends with a passing test
- [x] gitleaks entry in `.pre-commit-config.yaml`: `https://github.com/gitleaks/gitleaks`, `rev: 83d9cd684c87d95d656c1458ef04895a7f1cbd8e  # frozen: v8.30.1`, hook `gitleaks` with `language_version: 1.24.11`; header comments updated
- [x] Shared test helpers: the temporary hooked repository moved from the PLT-007 test into `backend/tests/hooked_repo.py`, with a session-scoped `hooked_repo` fixture and a resetting `repo` fixture in `backend/tests/conftest.py`, so PLT-007 and PLT-008 commit in the same repository. Every PLT-007 assertion kept; its config test now checks the local repo entry, and the whole-config check moved to PLT-008
- [x] Tests in `backend/tests/test_platform_secret_scan.py`: `test_plt_008_config_has_the_pinned_gitleaks_hook` (top-level keys exactly `repos`; repos exactly local and gitleaks; gitleaks entry exact; tag comment present), `test_plt_008_repository_has_no_allowlist`, `test_plt_008_allowlist_is_detected[×3]` (`.gitleaks.toml`, `.gitleaksignore`, inline allow comment), `test_plt_008_ignored_allowlist_file_at_the_root_is_detected`, `test_plt_008_secret_blocks_the_commit` (fake GitHub token generated at run time; gitleaks hook Failed, output has REDACTED and not the token, HEAD unchanged), `test_plt_008_clean_commit_passes_the_secret_scan`
- [x] Reviewer: one gap fixed (a top-level `exclude` or `files` in the config could hide paths from gitleaks; the whole-config check lost in the refactor is restored); two wrong config comments fixed; a git-ignored `.gitleaks.toml` or `.gitleaksignore` at the root is now detected
## Proof          tests run, pull request link
- `cd backend && uv sync --locked && uv lock --check`: pass
- `uv run --directory backend pre-commit run --all-files`: ruff check, ruff format --check, mypy, lint-imports, Detect hardcoded secrets all Passed
- `uv run mypy`: Success: no issues found in 14 source files
- `uv run ruff check`: All checks passed!; `uv run ruff format --check`: 35 files already formatted
- `uv run lint-imports`: Contracts: 5 kept, 0 broken.
- `uv run pytest -q`: 200 passed (Python 3.12.16)
- Estimate: F-JG-008
- Pull request: not opened yet
## Review         (added by /explain-diff when a human review is done)
