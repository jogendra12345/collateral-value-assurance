# CHG-JG-019: Dependabot and project documents (F1f-1f + F1f-2)          Status: Done
## Request        what was asked
/change F1f-1f Dependabot (SEC-60, ADR-0017; Estimate: paused (F1)): .github/dependabot.yml with two ecosystems — "uv" for /backend and "github-actions" for / — weekly, each PR labelled `no-spec-change` (so spec-check doesn't block version bumps; the label already exists) and `dependencies`, with a cooldown of 7 days before a new release is proposed (supply-chain protection against freshly published bad releases). Record it as a new requirement in specs/platform/spec.md. Tests: the config matches the spec exactly; actionlint and a YAML check pass. Note in the spec that the gitleaks and actionlint pre-commit pins and the gitleaks checksums file are updated by hand (PLT-008, PLT-010), because Dependabot doesn't manage them. PLT-012 approved as written with the exact action pins kept (product owner); the `dependencies` label created with gh; PLT-012 adds that a person checks the release when Dependabot bumps an action. Extended to PR 1 of the new plan (product owner, 21 Dec 2026: the rest of F1 in 5 pull requests, noted in docs/plan/build-order.md) with F1f-2 (ENG-12, ENG-15): adapt .github/pull_request_template.md (Estimate line allows "paused (F1)"; checklist names the three required CI checks, local hooks installed, human review and TST-21 independent review); keep REVIEW.md unless something contradicts the spec; CHANGELOG.md at the root (Keep a Changelog, SemVer, "Unreleased" summarising F1 so far by PLT ID and pull request; v0.1.0-demo at release); README.md (what CVA is, the ADR-0007 layout, today's setup in at most 10 steps, `make up` in F1e). A sentence in the spec pointing to ENG-12/ENG-15 is enough for the documents. Housekeeping: F1f-1g-2 and F1f-1g ticked, CHG-JG-018 pull request #19 (merged).
## Spec changes   IDs added / changed / removed
- Added: PLT-012 Dependency updates (Dependabot) (SEC-60, ADR-0017).
- Changed: PLT-009 "added later" sentence names PLT-012.
- Changed: spec Source line adds SEC-60, ENG-12, ENG-15 and PLT-012.
- Added: "Project documents (ENG-12, ENG-15)" section: template, REVIEW.md, CHANGELOG.md and README.md, checked in review, not by tests.
- Documents (F1f-2): `.github/pull_request_template.md` adapted; `CHANGELOG.md` added; `README.md` replaced; `REVIEW.md` unchanged (nothing in it contradicts the spec).
- Changed after review: PLT-012 says both labels exist; its "Checked by" names the no-other-`dependabot.*`-file check; CHANGELOG entries carry this pull request's number (#20); the template maps TST-21's "high" to REVIEW.md's "Important".
- CVA-SPEC.md: no change.
- Dependencies: none (Dependabot is part of GitHub).
## Tasks          checklist, each ends with a passing test
- [x] `.github/dependabot.yml`: `uv` for `/backend` and `github-actions` for `/`, weekly, `cooldown.default-days: 7`, labels `no-spec-change` and `dependencies`
- [x] Tests in `backend/tests/test_platform_dependabot.py`: the file parses and equals PLT-012 exactly; no other `dependabot.*` file; the actionlint test still passes
- [x] Documents: pull-request template adapted; `CHANGELOG.md` (Keep a Changelog, SemVer, Unreleased by PLT ID and pull request); `README.md` (what CVA is, ADR-0007 layout, setup in 9 steps); `REVIEW.md` unchanged
- [x] Reviewer: label sentence, "Checked by", CHANGELOG pull request numbers, template wording
- [ ] Proof: Dependabot's first run shows no configuration error (after merge)
## Proof          tests run, pull request link
- `uv run --directory backend pre-commit run --all-files`: all six hooks Passed
- `uv run mypy`: Success: no issues found in 14 source files
- `uv run ruff check`: All checks passed!; `uv run ruff format --check`: 40 files already formatted
- `uv run lint-imports`: Contracts: 5 kept, 0 broken.
- `uv run pytest -q`: 267 passed; `Required test coverage of 80.0% reached. Total coverage: 100.00%`
- Step 11 command: `TOTAL 0 0 0 0 100.00%`, exit 0 (Windows)
- Estimate: paused (F1)
- Pull request: not opened yet
## Review         (added by /explain-diff when a human review is done)
