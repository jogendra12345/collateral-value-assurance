# CHG-JG-020: SAST, dependency scans and scanner exceptions (F1f-1c + F1f-1d + F1f-1e)          Status: Done
## Request        what was asked
PR 2 of the rest of F1 (product owner, 21 Dec 2026): /change F1f-1c + F1f-1d + F1f-1e (SEC-61, SEC-62, ADR-0017; Estimate: paused (F1)), one change record. Design first, approved with these changes:
- A: `expires` at most 90 days ahead, the number in config, not code; an entry beyond it fails.
- B: every dependency vulnerability blocks (pip-audit and OSV-Scanner); exceptions handle false positives.
- C: no scheduled scan in this PR.
- Semgrep is not a backend dev dependency: it has its own locked project in `.github/semgrep/` (semgrep==1.189.0), run with `uv run`, and that directory is a third `uv` entry in `.github/dependabot.yml` (PLT-012 and its test change). Bandit and pip-audit stay backend dev dependencies.
- `backend/tools/security_gate.py`: PLT-005 (ruff paths) and PLT-006 (mypy strict) are extended explicitly to `backend/tools`, with their tests.
- The spec notes that Dependabot alerts and security updates are switched on in the repository settings by the owner.
Facts checked for the design: the Semgrep Rules License v1.0 allows the rules "only for your own internal business purposes" and does not allow distributing them, so they are fetched by commit and never committed; switching to Opengrep would not change the rules licence (it has no engine clause; the Opengrep rules repository is archived). Semgrep 1.190.0 and OSV-Scanner v2.8.0 were under 7 days old, so 1.189.0 and v2.7.1 are pinned (as with PLT-012's cooldown). Housekeeping: F1f-1f and F1f-2 ticked, CHG-JG-019 #20 (merged).
Spec review, approved with these changes:
1. Semgrep `WARNING` and `ERROR` both block, `INFO` does not; Bandit stays at high (Semgrep covers eval/exec/pickle; Bandit medium is noisy).
2. Decisions 2–5 approved: `--project`, pyyaml and types-pyyaml, only `backend/uv.lock` scanned, `jinja2==2.10` as the test package.
3. The gate reads YAML only with `yaml.safe_load`, with a test that fails if another loader is used.
4. The gate is security-critical: `backend/tools/security_gate.py` must reach 90% line and branch coverage, checked in the backend job (PLT-011 and its test change).
5. Network tests carry a marker so they can be deselected offline locally; CI runs them every time, with a test that the CI command does not deselect them.
6. Semgrep on Windows: checked natively with 1.189.0 on this laptop (24 files scanned, no errors; the probe's `subprocess-shell-true` and `eval-detected` reported), so no Semgrep test is CI-only. No existing test is CI-only either: the Go-dependent pre-commit tests also run locally.
Rule for this PR (product owner): `config/security-exceptions.yaml` stays `exceptions: []`; a finding is fixed in the code, or shown before anything is done.
Building, the `.semgrepignore` question: Semgrep's built-in ignore list skips every `tests/` folder, so it scanned only `backend/src`. With a comment-only `.semgrepignore`, on a temporary clone, it reported 13 blocking findings in existing tests: 12 fixable (3 `string-concat-in-list`, 2 `non-literal-import`, 1 `dynamic-urllib-use-detected`, 6 `dangerous-subprocess-use-audit` with a looked-up program path) and 1 not (`dangerous-subprocess-use-audit` where `gitleaks_release.py` runs the downloaded, verified gitleaks; the gate's OSV-Scanner run would be the same). The rule metadata could not separate it from `eval`/`exec`/`pickle` (all "audit", "LOW" confidence). Decided (product owner), replacing the rule above with "exactly this one exception":
1. One module, `backend/tools/verified_binary.py`, runs a checksum-verified downloaded binary (absolute path, fixed arguments, no shell), used by the gitleaks test helper and the gate's OSV-Scanner run; nothing else in that file.
2. One exception only: semgrep, `dangerous-subprocess-use-audit`, scope `backend/tools/verified_binary.py` (exact path), owner JG, expires 90 days from today (2027-03-21). `security_gate.py` and the tests get none.
3. `verified_binary.py` gets the gate's treatment: ruff, mypy strict, no pragmas, 90% coverage (`source_pkgs`, mypy `modules`, step 12 `--include`).
4. The `non-literal-import` fixes keep literal imports, with a test that the literal list equals the modules found by listing files.
5. The other 11 findings are fixed as proposed; `.semgrepignore` approved (comment only, saying why it exists).
Building, while fixing those: Semgrep's `dynamic-urllib-use-detected` also flagged `urlopen(LINUX_URL)` with a module constant, so each helper passes its literal URL to `urlopen` as the only argument; the timeout argument had to go (it is restored below). The full test run also found that a comment in the new gate test spelt out a suppression word; the comment was reworded, the check unchanged.
Reviewer (8 findings), decided by the product owner:
1. SAST scope is an exact repository-relative file path only: no glob characters, and the file must exist when the gate runs; otherwise the entry fails. Dependency scope stays the package name (PLT-013).
2. An unknown Semgrep severity blocks (fail closed), with a test (PLT-014).
3. Every CI job gets `timeout-minutes: 30`, and the two download helpers call `socket.setdefaulttimeout(120)` before `urlopen` (PLT-009, PLT-010, PLT-015).
4. types-pyyaml: the newest release at least 7 days old, as with every other pin: 6.0.12.20261206 (6 Dec 2026), not 6.0.12.20261220. The same cooldown was applied to the other packages this PR added that were under 7 days old: in `backend/uv.lock` pyparsing 3.3.3 and urllib3 2.8.0; in `.github/semgrep/uv.lock` bracex 3.2.4, markdown-it-py 4.3.0, protobuf 7.37.0, python-multipart 0.0.34, sse-starlette 3.8.0, starlette 1.10.0, urllib3 2.8.0 and uvicorn 0.56.0. mypy 2.5.0, ruff 0.17.8 and import-linter, pinned before this PR, are also under 7 days old; left as they are (outside this change).
5. The reviewer's other six fixed as proposed: Bandit and Semgrep configuration files are checked anywhere in the tree; a test proves Semgrep scans `backend/tests` with the `.semgrepignore`; the version-check variable and the Semgrep project's `.python-version` are tested; duplicate dependency scopes are compared normalised; the `sast` and `dependency-scan` jobs run under the workflow's permissions (spec wording); this record's PLT-006 and PLT-011 lines name both tools. The YAML-use test also catches an aliased import and `getattr(yaml, ...)`.
The Semgrep lock (product owner, 22 Dec 2026): a one-off pip-audit of `.github/semgrep/uv.lock` reported mcp 1.29.0 (five advisories) and wcmatch 8.5.2 (one), present before the cooldown change. Decided: make them visible, not hidden.
1. Decision 2 of the spec review is reversed: the `dependency-scan` job's two gates also scan `.github/semgrep/uv.lock` (pip-audit through a `uv export` of that project, OSV-Scanner with a second `--lockfile`) (PLT-015).
2. Each advisory checked before any exception. The pip-audit ID is the CVE and the OSV-Scanner ID the GHSA:

   | Advisory | Package | Affects | Reachable in `semgrep scan` as CI runs it | Fix |
   |---|---|---|---|---|
   | CVE-2026-59951 / GHSA-84m7-p3x7-pcfv | mcp 1.29.0 | MCP HTTP server keeps sessions without limit | No: only `semgrep mcp` starts a server | none: semgrep 1.189.0 and 1.190.0 pin `mcp==1.29.0` |
   | CVE-2026-116684 / GHSA-w4fh-qvv9-3v23 | mcp 1.29.0 | MCP server bearer auth accepts other services' tokens | No: server only | none |
   | CVE-2026-116685 / GHSA-5h93-6whr-6q8j | mcp 1.29.0 | MCP client sends headers across redirects | No: Semgrep never imports `mcp.client` | none |
   | CVE-2026-116686 / GHSA-rwrf-2pqf-9j8j | mcp 1.29.0 | MCP client fetches `$ref` URLs in tool schemas | No: client not used | none |
   | CVE-2026-115563 / GHSA-qx49-fqc8-xw99 | mcp 1.29.0 | MCP client OAuth credentials sent to a server-chosen host | No: client not used | none |
   | CVE-2026-132276 / GHSA-53pm-wgxf-c6qf | wcmatch 8.5.2 | Slowdown matching a name against a pattern with several `*` | The function is called (rule `paths` filters), the slow case is not: at rules commit 42b26ef, 8 of 378 rules have path patterns, each with one `*`; worst case about 1.5 ms on crafted names, while the advisory's pattern took about 0.9 s at 80 characters | none: the fix is wcmatch 11.2; Semgrep allows `~=8.3` |
3. Approved: all six get exceptions for each scanner (12 entries), scope the package name, owner JG, expires 2027-01-21 (30 days, not 90), with the reasons above. The test "holds exactly the one exception" becomes "holds exactly these entries".
4. Guard: a network test fetches the pinned rules and fails if any rule path pattern has more than one `*`, named in PLT-014 and in the wcmatch reason, so that exception cannot go stale silently when the rules commit moves.
5. mypy, ruff and import-linter left as they are. Checked 22 Dec 2026: no other package this PR adds or changes, in either lock, is under 7 days old.
Second reviewer pass (8 gaps, all fixed): the spec now says an expired entry fails every scan job (the gate checks every entry first, as its scenario says); lower-case `info`/`low` tested; the Semgrep call's environment tested, not only the helper; the missing-lock test keeps `pyproject.toml`; the wcmatch guard test is checked to exist; the guard fails on an `include`/`exclude` that is not a list; SAST scopes with `./`, `//`, `/./` or a trailing `/` fail; stale "one exception" wording fixed here, in PLT-013/PLT-014 and in a `ci.yml` comment.
Final review (product owner): the `dependency-scan` job's cache key also covers `.github/semgrep/uv.lock`, since the gate exports that project (PLT-015 and its test).
Building: the phrase "no Semgrep release" in a reason tripped the suppression-comment check (`no semgrep`); reworded, check unchanged. Semgrep's built-in ignore list applies only inside a git repository (a plain folder's `tests/` is scanned), so the `backend/tests` scan test runs in a temporary git repository, as CI's checkout is.
## Spec changes   IDs added / changed / removed
- Added: PLT-013 Scanner exceptions and the security gate (SEC-62).
- Added: PLT-014 Static analysis (SAST): Bandit, Semgrep CE, job `sast` (SEC-61, SEC-62).
- Added: PLT-015 Dependency vulnerability scans: pip-audit, OSV-Scanner, job `dependency-scan` (SEC-61, SEC-62).
- Changed: PLT-001 development dependencies add bandit, pip-audit, pyyaml, types-pyyaml; `backend/tools/` for CI tools.
- Changed: PLT-005 covers `backend/tools`; the `S` rules sentence names PLT-014.
- Changed: PLT-006 checks the two security tools (`mypy_path = "src,tools"`, `modules = ["security_gate", "verified_binary"]`); no `# type: ignore` or `# mypy:` in `backend/tools`.
- Changed: PLT-009 jobs are exactly `spec-check`, `backend`, `secrets`, `sast`, `dependency-scan`; five required checks; backend step 12 (security-gate coverage); the backend cache key adds `.github/semgrep/uv.lock`.
- Changed: PLT-011 measures `security_gate` and `verified_binary` too (`source_pkgs`, `pythonpath`), step 12 at 90% for the two together; `--strict-markers` and the `network` marker; CI never deselects network tests; no coverage pragmas in `backend/tools`.
- Changed: PLT-012 third `uv` entry `/.github/semgrep`; hand-updated list adds the Semgrep rules commit and the OSV-Scanner version and checksums; Dependabot alerts and security updates switched on by the owner.
- Changed: spec Source line adds SEC-62; PLT-001 to PLT-015.
- Changed after the Semgrep-lock decision: PLT-013 the file holds 13 entries (12 for `.github/semgrep/uv.lock`, 30 days); PLT-014 the rule path-pattern guard; PLT-015 scans both locks.
- Changed after the reviewer: PLT-009 every job `timeout-minutes: 30`; PLT-010 and PLT-015 the helpers' 120-second socket timeout; PLT-013 SAST scopes are exact file paths that must exist, duplicates compare package names normalised, no scanner configuration file anywhere, stricter YAML-use check; PLT-014 unknown severities block, `backend/tests` scan proof, version check and `.python-version` tested, jobs under the workflow's permissions.
- Changed after the `.semgrepignore` finding: PLT-013 adds `backend/tools/verified_binary.py` and its one exception (the file holds exactly that entry); PLT-014 adds `.semgrepignore` and the fixes to existing tests; PLT-001, PLT-006, PLT-009 step 12, PLT-010, PLT-011 and PLT-015 name the runner.
- New config: `config/security-exceptions.yaml` (exactly 13 entries: the runner's, and 12 for `.github/semgrep/uv.lock`), `config/defaults/security-gate.yaml` (`exception_max_days_ahead: 90`).
- CVA-SPEC.md: no change. ADR-0017's Opengrep fallback does not solve the rules licence: to be noted by `/adr` later; nothing here depends on it.
## Tasks          checklist, each ends with a passing test
- [x] Exceptions file (13 entries), setting, gate and verified-binary runner (PLT-013), `yaml.safe_load` only, with tests
- [x] Existing tests fixed for Semgrep; literal-import lists checked against the files (PLT-002, PLT-003); `.semgrepignore` (PLT-014)
- [x] Gate coverage at 90% (step 12) and the `network` marker (PLT-011), with tests
- [x] ruff and mypy cover `backend/tools` (PLT-005, PLT-006), with tests
- [x] Bandit and Semgrep project, rules fetch, `sast` job (PLT-014), with tests
- [x] pip-audit, OSV-Scanner checksums and helper, `dependency-scan` job (PLT-015), with tests
- [x] PLT-009 and PLT-012 tests updated; `.github/dependabot.yml` third entry
- [x] Both locks scanned, the 12 reviewed exceptions and the rule path-pattern guard (PLT-013, PLT-014, PLT-015), with tests
- [x] Job timeouts and download timeouts (PLT-009, PLT-010, PLT-015), with tests
- [ ] Owner: add `sast` and `dependency-scan` to the "main" ruleset (after merge)
- [ ] Owner: switch on Dependabot alerts and security updates in the repository settings (after merge)
## Proof          tests run, pull request link
Full CI sequence on the final tree, Windows 10, 22 Dec 2026 (network tests included):
- `uv sync --locked`, `uv lock --check`: exit 0
- `uv run ruff check`: All checks passed!; `uv run ruff format --check`: 46 files already formatted
- `uv run mypy`: Success: no issues found in 16 source files
- `uv run lint-imports`: Contracts: 5 kept, 0 broken.
- `uv run pytest`: 469 passed; `Required test coverage of 80.0% reached. Total coverage: 96.97%`
- Step 11 (domain + application): `TOTAL 0 0 0 0 100.00%`, exit 0
- Step 12 (security tools): `TOTAL 338 8 102 6 96.82%`, exit 0
- Gate `fetch-semgrep-rules`: `semgrep rules at 42b26ef1bb1f6335270e25cc27133deb16edd416`
- Gate `bandit`: `bandit: 0 blocking, 0 excepted, 0 not blocking`
- Gate `semgrep`: `semgrep: 0 blocking, 1 excepted, 0 not blocking` (`dangerous-subprocess-use-audit backend/tools/verified_binary.py:21`)
- Gate `pip-audit` (both locks): `pip-audit: 0 blocking, 6 excepted, 0 not blocking` (mcp ×5, wcmatch ×1)
- Gate `osv-scanner` (both locks, v2.7.1 checksum-verified): `osv-scanner: 0 blocking, 6 excepted, 0 not blocking`
- `uv run --directory backend pre-commit run --all-files`: all six hooks Passed
- After the cache-key change: `pytest tests/test_platform_dependency_scan.py tests/test_platform_ci.py -m "not network"`: 45 passed; `pre-commit run actionlint --all-files`: Passed
- Estimate: paused (F1)
- Pull request: opened from branch `feat/f1f-1c-1d-1e-scanners`; its number is set in the follow-up commit
## Review         (added by /explain-diff when a human review is done)
