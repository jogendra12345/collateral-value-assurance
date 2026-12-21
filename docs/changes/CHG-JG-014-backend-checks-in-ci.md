# CHG-JG-014: Backend checks in CI (F1f-1a)          Status: Approved
## Request        what was asked
F1f-1a Backend checks in CI (F-JG-009, ENG-7, ENG-9, §19, ADR-0017): in .github/workflows/ci.yml add a job with a fixed name `backend`, on pull_request and on push to main, `permissions: contents: read`, every third-party action pinned to a commit SHA with the version in a comment. Steps: checkout, setup-uv, `uv sync --locked` and `uv lock --check` in backend/, then ruff check, ruff format --check, mypy, lint-imports and pytest, each as its own named step running the spec's "Checked by" command; cache the uv cache and ~/.cache/pre-commit. Keep the spec-check job; add config/, prompts/ and deploy/ to CODE_PATHS and fix its §8.6 comment. Record this as a new requirement in specs/platform/spec.md. Tests: actionlint passes on the workflow; a test checks every `uses:` is pinned to a 40-character SHA. Proof: a throwaway pull request, after the product owner has set the required check. Also: F1f-1 split into F1f-1a to F1f-1g in docs/plan/build-order.md, built in the order 1a, 1b, 1g, 1f, 1c, 1d, 1e. Housekeeping: F-JG-008 actual recorded, F1c-2 ticked, CHG-JG-013 pull request #13 (merged).
## Spec changes   IDs added / changed / removed
- Added: PLT-009 Backend checks in CI (§19, ENG-7, ENG-9, ENG-11, ADR-0017).
- Changed: PLT-007 and PLT-008 name the actionlint hook; the PLT-008 config test allows exactly the local hooks, gitleaks and actionlint.
- Decided at approval (product owner): `perf/` and `quality/` also added to `CODE_PATHS`; actionlint from its official pre-commit hook (rev frozen to the v1.7.12 commit, `language_version: 1.25.0`), not actionlint-py; spec-check's `actions/checkout` pinned to the same SHA.
- Changed: spec Source line adds §19, ENG-9 and PLT-009.
- `ci.yml` spec-check: `CODE_PATHS` adds `config/`, `prompts/`, `deploy/`, `perf/`, `quality/`; comment points to ADR-0007 (CVA-SPEC.md has no §8.6); runs on pull requests only, because `push` is now a trigger and the job needs a base branch.
- Changed after review: PLT-009 names setup-uv's `enable-cache: false` and the uv cache folder (`cache-local-path: ${{ runner.temp }}/uv-cache`, saved by the cache step), extends the pin rule to every workflow file, and says the whole `backend` job is checked; "from F1f-1" references in PLT-004 to PLT-008 now name F1f-1a or F1f-1b.
- CVA-SPEC.md: no change.
- Dependencies (coding-standards §7): actionlint v1.7.12 (MIT), the workflow checker named in the plan, built by pre-commit from its official hook repository with Go 1.25.0 (BSD-3-Clause); not a Python dependency. GitHub actions (all MIT): actions/checkout, astral-sh/setup-uv, actions/cache.
## Tasks          checklist, each ends with a passing test
- [x] `ci.yml`: workflow on `pull_request` and `push` to `main`, `permissions: contents: read`; `backend` job with ten named steps (checkout, setup-uv 0.13.15 with its cache off and `cache-local-path`, cache of the uv cache and `~/.cache/pre-commit`, `uv sync --locked`, `uv lock --check`, ruff check, ruff format --check, mypy, lint-imports, pytest), working directory `backend`; every action pinned to a commit SHA with its tag in a comment; spec-check runs on pull requests only, `CODE_PATHS` adds `config/`, `prompts/`, `deploy/`, `perf/`, `quality/`, comment points to ADR-0007, checkout pinned
- [x] actionlint hook in `.pre-commit-config.yaml`: `https://github.com/rhysd/actionlint`, `rev: 914e7df21a07ef503a81201c76d2b11c789d3fca  # frozen: v1.7.12`, `language_version: 1.25.0`
- [x] Tests in `backend/tests/test_platform_ci.py`: `test_plt_009_workflow_triggers_and_permissions` (top-level keys exact), `test_plt_009_backend_job_runs_the_checks_in_order` (whole job equal), `test_plt_009_every_action_in_every_workflow_is_pinned` (parsed YAML, every workflow file, SHA and tag per action), `test_plt_009_unpinned_action_is_detected[×6]` (tag, short SHA, no comment, branch, flow style, quoted key), `test_plt_009_spec_check_job_is_kept_and_fixed`, `test_plt_009_config_has_the_pinned_actionlint_hook`, `test_plt_009_actionlint_passes_on_the_workflow`, `test_plt_009_broken_workflow_is_caught_by_actionlint` (temporary repository); PLT-008 config test allows exactly local, gitleaks and actionlint
- [x] Reviewer: whole-job and top-level comparisons added (a `continue-on-error`, step `if`, extra `env` or permission override now fails a test); pin check reads the parsed YAML of every workflow file; uv cache folder set explicitly so the cache step saves it; stale "F1f-1" references fixed. Open until the first GitHub run: actionlint with shellcheck (installed on the runner, not here)
- [ ] Proof: throwaway pull request with a lint error fails `backend`; closed unmerged (after this pull request is merged and `backend` is a required check)
## Proof          tests run, pull request link
- `cd backend && uv sync --locked && uv lock --check`: pass
- `uv run --directory backend pre-commit run --all-files`: ruff check, ruff format --check, mypy, lint-imports, Detect hardcoded secrets, Lint GitHub Actions workflow files all Passed
- `uv run mypy`: Success: no issues found in 14 source files
- `uv run ruff check`: All checks passed!; `uv run ruff format --check`: 36 files already formatted
- `uv run lint-imports`: Contracts: 5 kept, 0 broken.
- `uv run pytest -q`: 213 passed (Python 3.12.16)
- Estimate: F-JG-009
- Pull request: not opened yet
## Review         (added by /explain-diff when a human review is done)
