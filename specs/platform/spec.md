# Platform: backend project and layers
Source: CVA-SPEC.md §8.1, §8.2, §19, ENG-1, ENG-3, ENG-4, ENG-7, ENG-9, ENG-11, ENG-12, ENG-15, SEC-28, SEC-29, SEC-56, SEC-57, SEC-60, SEC-61, SEC-62, SEC-63, SEC-64, SEC-88, SEC-22, SEC-27, SEC-46, SEC-50, SEC-54, NFR-8, NFR-9, NFR-10, OPS-1, TST-1, TST-16, §8.3, §15, §22; PLT-001 to PLT-029
Related ADRs: ADR-0001 (architecture style), ADR-0002 (backend language and framework), ADR-0018 (deployment and repository layout, Docker runtime; supersedes ADR-0007), ADR-0004 (job queue and scheduler), ADR-0005 (object storage), ADR-0009 (LLM abstraction and replay), ADR-0013 (authentication and sessions), ADR-0014 (audit chain and anchoring), ADR-0015 (encryption and keys), ADR-0016 (antivirus scanner), ADR-0017 (test and security tooling), ADR-0019 (logs and metrics)

## PLT-001 Backend project
The backend SHALL be one Python project in `backend/`, defined by `backend/pyproject.toml`, pinned to Python 3.12, with its dependencies locked in a committed `backend/uv.lock` (ADR-0002, ADR-0018, stack.md).
- `requires-python` allows Python 3.12 only, and `backend/.python-version` names 3.12.
- The package is `cva`, in `backend/src/cva/`; tests live in `backend/tests/`; CI tools that are not part of `cva` (the security gate and the verified-binary runner, PLT-013) live in `backend/tools/`.
- The runtime dependencies are FastAPI and uvicorn (PLT-017), Pydantic (PLT-028), prometheus-client (PLT-029, ADR-0019), and SQLAlchemy, Alembic and psycopg (DB-003). The development dependencies are pytest, pytest-cov, import-linter, ruff, mypy, pre-commit, bandit, pip-audit, pyyaml (the gate reads YAML), types-pyyaml (its type stubs for mypy), httpx2 (FastAPI's test client, PLT-017) and testcontainers (DB-012) (stack.md, ADR-0001, ADR-0002, ADR-0017).
### Scenario: normal case
- GIVEN a clean checkout and `uv` installed
- WHEN a developer runs `uv sync --locked` and then `uv run pytest` in `backend/`
- THEN the environment is built from `uv.lock` on Python 3.12, and the tests pass
### Scenario: lock file out of date
- GIVEN `pyproject.toml` was changed without updating `uv.lock`
- WHEN a developer runs `uv lock --check` or `uv sync --locked`
- THEN the command fails
### Scenario: wrong Python version
- WHEN the tests run on any Python other than 3.12
- THEN the PLT-001 test fails

## PLT-002 Layer packages
The `cva` package SHALL contain exactly the five layer packages of CVA-SPEC §8.2: `domain`, `application`, `ports`, `adapters` and `interfaces`. Each one is importable and has a `README.md` that states what the layer contains and which layers it may import (dependencies point inward only, §8.2). Feature modules (M1–M6, ingestion, platform) are packages inside each layer except `ports`, for example `cva/domain/benchmark/`, never directly under `cva`. `cva.ports` holds only the ports (PLT-003). Decided in CHG-JG-006, with the `ports` exception in CHG-JG-007; it follows from the ADR-0018 layout, where the five layers sit directly under `cva`. Apart from `__init__.py`, no Python module sits directly under `cva`, and `cva/__init__.py` holds only a docstring; entry points live in `interfaces` (§8.2). Decided in CHG-JG-008. The packages hold no business code yet.
### Scenario: normal case
- WHEN the tests import `cva.domain`, `cva.application`, `cva.ports`, `cva.adapters` and `cva.interfaces`
- THEN every import succeeds
### Scenario: missing or extra layer
- GIVEN a layer package is missing, a package (folder) that is not one of the five is added directly under `cva`, a layer has no `README.md`, a `.py` module other than `__init__.py` is added directly under `cva`, or `cva/__init__.py` holds more than a docstring
- WHEN the tests run
- THEN the PLT-002 test fails

## PLT-003 Port interfaces
The `cva.ports` package SHALL hold one interface for each port named in CVA-SPEC §8.2, with exactly these names: `MarketDataSource`, `CollateralSystem`, `ValuerRegistry`, `LLMProvider`, `ObjectStorage`, `JobQueue`, `IdentityProvider`, `AVScanner`, `KeyProvider`, `Clock`, `AuditSink` (ADR-0001).
- One file per port in `backend/src/cva/ports/`, named after the port in snake case (for example `market_data_source.py`, `llm_provider.py`, `av_scanner.py`). `cva/ports/` holds only `README.md`, `__init__.py` and the 11 port files; any other file or folder is not allowed (`__pycache__` aside). `ports/__init__.py` holds only a docstring.
- Each port is a `typing.Protocol` class with a docstring. Reason: adapters satisfy a port by shape, so `simulated_*` and `prod_*` adapters need not inherit from it, and mypy `--strict` (F1b) checks them against it; a Protocol also cannot be instantiated. Decided in CHG-JG-007.
- Port files import only the Python standard library and `cva.domain` (D-21, PLT-004). The outside-library part is checked by the PLT-004 import check; the `cva` part by the PLT-004 import-linter contracts.
- A port has no methods or attributes until the first change that uses it gives it its methods. `Clock` (PLT-024) and `AuditSink` (PLT-026) have theirs; the other nine have none yet.
### Scenario: normal case
- WHEN the tests import each of the 11 port modules
- THEN each module defines its port as a class that subclasses `typing.Protocol` directly and has a docstring
### Scenario: no implementation
- WHEN a test tries to instantiate a port, or lists its public members
- THEN instantiation raises `TypeError`, and the port's public members are exactly those its requirement names: `now` for `Clock`, `record` for `AuditSink`, none for the other nine
### Scenario: wrong set of ports or imports
- GIVEN a port is missing or misnamed, an extra file or folder is added to `cva/ports/`, `ports/__init__.py` holds more than a docstring, or a port file imports an outside library that is not in the standard library
- WHEN the tests run
- THEN a PLT-003 test fails

## PLT-004 Layer import rules
Each backend layer SHALL import only what D-21 allows (docs/spec-questions.md; §8.2, ENG-7):

| Layer | May import from `cva` | Outside libraries |
|---|---|---|
| `domain` | nothing outside `cva.domain` | standard library only |
| `ports` | `cva.domain` | standard library only |
| `application` | `cva.domain`, `cva.ports` | standard library + Pydantic |
| `adapters` | `cva.ports`, `cva.domain` | libraries in `stack.md` |
| `interfaces` | `cva.application`, `cva.ports`, `cva.domain`; `cva.adapters` only from `cva.interfaces.platform.wiring` | libraries in `stack.md` |

- A layer may always import its own modules.
- `cva.interfaces.platform.wiring` is the only module that may import `cva.adapters`. It builds the simulated or production adapters from configuration at startup and passes them to the use cases (DP6).
- FastAPI and SQLAlchemy appear only in `adapters` and `interfaces` (`stack.md`).
- Rules between feature modules are added when the modules exist (ADR-0001, §12.10).
- **Checked by:** the rules between `cva` layers by import-linter contracts in `backend/pyproject.toml` (F1a-2a). The outside-library rules by one AST import check in `backend/tests/` (F1a-2b): it reads every `import` and `from … import` statement in each layer's `.py` files and compares the top-level name with `sys.stdlib_module_names` and the libraries the table allows for that layer; imports of `cva` itself and relative imports are left to the contracts. In `adapters` and `interfaces` the check allows any library; that it is one of the `stack.md` libraries is enforced when the dependency is added (coding-standards §7), not by this check. The adapter-only libraries in `stack.md` are already excluded from `domain`, `ports` and `application` by their allow-lists. Reason: import-linter cannot express "standard library only", and FastAPI, SQLAlchemy and Pydantic are not installed yet. The check reads import statements only, not imports made at run time (for example `importlib.import_module`). CI runs both from F1f-1a (PLT-009).
### Scenario: normal case
- WHEN `lint-imports` runs in `backend/` on the current tree
- THEN every contract is kept
### Scenario: forbidden import between layers
- GIVEN a module in any layer imports a `cva` layer that PLT-004 does not allow for it
- WHEN `lint-imports` runs
- THEN a contract is broken and the PLT-004 test fails
### Scenario: wiring exception
- GIVEN `cva.interfaces.platform.wiring` imports `cva.adapters`
- WHEN `lint-imports` runs
- THEN the contracts are kept; the same import in any other `cva.interfaces` module breaks a contract
### Scenario: forbidden outside library
- GIVEN a module in `domain` or `ports` imports any library outside the standard library, a module in `application` imports one other than Pydantic, or a module in `domain`, `ports` or `application` imports FastAPI or SQLAlchemy
- WHEN the tests run
- THEN the PLT-004 import check fails
### Scenario: allowed outside library
- GIVEN a module in `application` imports Pydantic, or a module in `adapters` or `interfaces` imports FastAPI or SQLAlchemy
- WHEN the tests run
- THEN the PLT-004 import check passes

## PLT-005 Lint, format and complexity
The backend code in `backend/src`, `backend/tests` and `backend/tools` SHALL pass ruff lint and ruff format, with cyclomatic complexity at most 10 per function (ENG-3, ADR-0017, stack.md).
- ruff is a development dependency pinned to one exact version (`==`), because its lint results and formatting can change between versions. It is configured in `backend/pyproject.toml` with target version Python 3.12.
- Lint rules: `E`, `W` (pycodestyle), `F` (Pyflakes), `I` (import order), `B` (bugbear), `UP` (pyupgrade) and `C90` (mccabe) with `max-complexity = 10`. No other rules for now.
- No rule is ignored, globally or per file, and the code has no `# noqa` comments, including the per-file `# ruff: noqa` and `# flake8: noqa` forms. The code also has no formatter suppressions: `# fmt: off`, `# fmt: on`, `# fmt: skip`, `# yapf: disable` or `# yapf: enable`. ruff is configured only in `backend/pyproject.toml`: no `ruff.toml` or `.ruff.toml` in `backend/`, and no ruff configuration file under `backend/src`, `backend/tests` or `backend/tools`.
- Line length and the other format settings are ruff's defaults (line length 88); nothing in CVA-SPEC.md, the ADRs or the standards sets them.
- Security rules (`S`) are not used: security scanning of Python is Bandit and Semgrep (PLT-014).
- `[tool.ruff.lint.flake8-bugbear]` sets `extend-immutable-calls = ["fastapi.Depends"]`, so `B008` does not report FastAPI's `Depends(...)` parameter defaults; every other call in a default is still reported. It tells `B008` which call is safe; it ignores no rule.
- **Checked by:** `uv run ruff check` and `uv run ruff format --check` in `backend/`, through a PLT-005 test. CI runs them from F1f-1a (PLT-009).
### Scenario: normal case
- WHEN `ruff check` and `ruff format --check` run in `backend/` on the current tree
- THEN both pass
### Scenario: FastAPI dependency default
- GIVEN a function whose parameter default is `Depends(get_thing)`, and another whose default is a call to an ordinary function, `make()`
- WHEN `ruff check` runs
- THEN the first passes and the second is reported as `B008`
### Scenario: complexity limit
- GIVEN a function with cyclomatic complexity 11 in `backend/src`, `backend/tests` or `backend/tools`
- WHEN `ruff check` runs
- THEN it reports `C901` and the PLT-005 test fails; a function with complexity 10 passes
### Scenario: rule set weakened
- GIVEN the ruff rule set, `max-complexity`, `extend-immutable-calls` or the target version in `backend/pyproject.toml` differs from the above, a rule is ignored, a `noqa` comment is added, a formatter suppression comment is added, or another ruff configuration file is added
- WHEN the tests run
- THEN the PLT-005 test fails

## PLT-006 Strict type checking
`cva.domain`, `cva.application` and `cva.ports`, and the tool modules `security_gate`, `verified_binary` (PLT-013), `stack` (PLT-016, PLT-019), `osv_release` (PLT-015), `trivy_release` (PLT-020) and `completion_gate` (WF-003, specs/workflow/spec.md) in `backend/tools`, SHALL pass mypy in strict mode (ENG-1, ADR-0017, stack.md).
- mypy is a development dependency pinned to one exact version (`==`), because its results can change between versions.
- It is configured only in `backend/pyproject.toml` (`[tool.mypy]`): `strict = true`, `python_version = "3.12"`, `mypy_path = "src,tools"` (so mypy reads `cva` from the source tree next to the configuration, not from the installed package, and finds the gate in `tools`), the packages to check and `modules = ["security_gate", "verified_binary", "stack", "osv_release", "trivy_release", "completion_gate"]`, so a plain `uv run mypy` in `backend/` with no arguments checks exactly `cva.domain`, `cva.application`, `cva.ports` and those six tool modules. No `[[tool.mypy.overrides]]`.
- The Pydantic mypy plugin is on: `plugins = ["pydantic.mypy"]` in `[tool.mypy]`, and `[tool.pydantic-mypy]` sets `init_forbid_extra = true`, `init_typed = true` and `warn_required_dynamic_aliases = true`. Reason: Pydantic models are allowed in `cva.application` (PLT-004); the plugin also checks `model_construct` and aliases, and without `init_typed` it would type a model's arguments as `Any`, which is weaker than mypy without it.
- Nothing else is checked by mypy for now: not `cva.adapters`, `cva.interfaces` or `backend/tests`.
- No `mypy.ini` or `.mypy.ini` in `backend/`, and no `setup.cfg` there with a mypy section.
- The three layers and `backend/tools` have no `# type: ignore` comments, in any form (including with an error code such as `# type: ignore[arg-type]`).
- The three layers and `backend/tools` have no inline mypy configuration comments (`# mypy: ...`, for example `# mypy: ignore-errors`) and do not use `typing.no_type_check`, because each turns checking off for a file or function the same way `# type: ignore` does.
- `cva.domain` and `cva.application` contain no `.pyi` stub files, because a stub hides the `.py` file next to it from mypy.
- **Checked by:** `uv run mypy` in `backend/`, through a PLT-006 test. CI runs it from F1f-1a (PLT-009).
### Scenario: normal case
- WHEN `mypy` runs in `backend/` on the current tree
- THEN it reports no errors
### Scenario: type error in a strict layer
- GIVEN a module in `cva.domain`, `cva.application` or `cva.ports`, or `backend/tools/security_gate.py` or `backend/tools/verified_binary.py`, with a type error or a function without type annotations
- WHEN `mypy` runs
- THEN it reports an error and the PLT-006 test fails
### Scenario: Pydantic model misused
- GIVEN a Pydantic model in `cva.application` with an `int` field, and a call to its `model_construct` with a string for that field
- WHEN `mypy` runs
- THEN it reports an error; on a copy without the plugin, mypy does not
### Scenario: layers outside the strict set
- GIVEN an untyped function in `cva.adapters` or `cva.interfaces`
- WHEN `mypy` runs
- THEN it is not reported
### Scenario: checking weakened
- GIVEN the `[tool.mypy]` or `[tool.pydantic-mypy]` settings differ from the above, another mypy configuration file is added, a `# type: ignore`, a `# mypy:` comment or `typing.no_type_check` is added in a strict layer or in `backend/tools`, or a `.pyi` stub is added to `domain` or `application`
- WHEN the tests run
- THEN the PLT-006 test fails

## PLT-007 Pre-commit hooks
Before every commit, the backend checks SHALL run, and before every commit that changes `frontend/` the frontend checks SHALL run; any failing check SHALL block the commit (ENG-11, ADR-0017, stack.md).
- pre-commit is a development dependency of the backend project, so its version is locked in `backend/uv.lock`.
- A repo-root `.pre-commit-config.yaml` has four local hooks (`language: system`, `pass_filenames: false`) that run the commands named in PLT-004, PLT-005 and PLT-006, through `uv run` in `backend/`, so they use the versions locked in `backend/uv.lock` and no separate copies:
  - `uv run --directory backend ruff check`
  - `uv run --directory backend ruff format --check`
  - `uv run --directory backend mypy`
  - `uv run --directory backend lint-imports`
- Three more local hooks in the same block (`language: system`, `pass_filenames: false`, `files: ^frontend/`) run the frontend checks of FE-004 and FE-005 through the npm scripts, so they use the versions in `frontend/package-lock.json`: `npm --prefix frontend run lint` (id `frontend-eslint`, name `frontend eslint`), `npm --prefix frontend run format:check` (`frontend-prettier`, `frontend prettier --check`), `npm --prefix frontend run typecheck` (`frontend-typecheck`, `frontend typecheck`). They run only when the commit changes a file under `frontend/`, and then check the whole frontend. The FE-006 and FE-007 text checks and the Vitest tests run in CI (FE-008), not before each commit.
- The hooks run these commands only. The PLT-004 outside-library import check and the configuration checks of PLT-005 and PLT-006 (for example no `noqa`, no `# type: ignore`) are pytest tests; they run in CI from F1f-1a (PLT-009), not before each commit.
- The four backend hooks run on every commit, whichever files it changes (`always_run: true`); the three frontend hooks only when it changes `frontend/`. pre-commit sets aside unstaged changes to tracked files while the hooks run, but each command checks the whole of `backend/`, so files under `backend/` that were never added to git are checked too: a broken untracked file blocks an unrelated commit.
- The secret scan (gitleaks, SEC-28) is in the same file (PLT-008), and so is the workflow check (actionlint, PLT-009).
- **Install (once per clone):** from the repo root, `uv sync --directory backend`, `npm ci --prefix frontend` and then `uv run --directory backend pre-commit install`. `uv`, and Node.js 26.15.0 with its npm (FE-002), must be on `PATH`. To run the hooks without committing: `uv run --directory backend pre-commit run --all-files`.
- Hooks can be skipped locally (`git commit --no-verify`); CI runs the same checks from F1f-1a (PLT-009), so a skipped hook is still caught before merge.
- **Checked by:** PLT-007 tests that install the hooks in a temporary git repository holding a copy of `.pre-commit-config.yaml`, `backend/` and the frontend's own files (installed there with `npm ci`), and commit there: a backend-only commit skips the frontend hooks; a clean frontend commit passes them; a frontend lint, format or type error blocks the commit with that hook failed; the local hooks are exactly the seven above.
### Scenario: clean commit
- GIVEN the hooks are installed and the change passes every check
- WHEN a developer commits
- THEN the commit is made
### Scenario: lint error
- GIVEN the hooks are installed and a staged change has a ruff error
- WHEN a developer commits
- THEN the ruff hook fails and the commit is not made
### Scenario: type error
- GIVEN the hooks are installed and a staged change has a type error in `cva.domain`
- WHEN a developer commits
- THEN the mypy hook fails and the commit is not made
### Scenario: format error
- GIVEN the hooks are installed and a staged change is not formatted as ruff format would format it
- WHEN a developer commits
- THEN the ruff format hook fails and the commit is not made
### Scenario: frontend error
- GIVEN the hooks are installed and a staged change in `frontend/` has an ESLint, Prettier or type error
- WHEN a developer commits
- THEN the matching frontend hook fails and the commit is not made
### Scenario: forbidden import between layers
- GIVEN the hooks are installed and a staged change makes `cva.domain` import `cva.adapters`
- WHEN a developer commits
- THEN the lint-imports hook fails and the commit is not made

## PLT-008 Secret scan before commit
Before every commit, gitleaks SHALL scan the staged changes for secrets and block the commit if it finds one (SEC-28, ENG-11, ADR-0017, stack.md).
- `.pre-commit-config.yaml` uses the official gitleaks hook repository, `https://github.com/gitleaks/gitleaks`, hook `gitleaks`, with `rev` frozen to the commit of release v8.30.1 (`83d9cd684c87d95d656c1458ef04895a7f1cbd8e`, tag in a comment) and `language_version: 1.24.11`, the Go version in that release's `go.mod`. pre-commit downloads that Go version and builds that gitleaks version itself, so no Go install is needed and every machine runs the same gitleaks.
- The hook runs as the gitleaks repository defines it: `gitleaks git --pre-commit --redact --staged --verbose`. It scans only the staged changes, and `--redact` keeps the secret's value out of the output (CLAUDE.md: never log secrets).
- gitleaks' default rules, with no allowlist: no `.gitleaks.toml`, no `.gitleaksignore` and no inline allow comments (the word gitleaks, a colon and the word allow, written together) anywhere in the repository, because each one tells gitleaks to skip a finding.
- **First commit after install:** pre-commit downloads Go and builds gitleaks once (a few minutes, network needed), then reuses it from its cache (`~/.cache/pre-commit`).
- **Updating gitleaks:** change `rev` to the new release's commit, the tag comment and `language_version` to that release's `go.mod` Go version, in one change.
- CI scans the history with gitleaks from F1f-1b (ADR-0017); scanning compose files and images is F1e-4c.
- The hook runs with the committer's environment, which the repository can't control, so a `GITLEAKS_` variable there (for example `GITLEAKS_CONFIG`) can change its rules. The CI scan (PLT-010, F1f-1b-2) runs with every `GITLEAKS_` variable removed and is the gate.
- **Checked by:** a PLT-008 test that commits in the same temporary git repository as PLT-007, with the hooks installed.
### Scenario: secret in a commit
- GIVEN the hooks are installed and a staged change contains a secret that matches a gitleaks default rule
- WHEN a developer commits
- THEN the gitleaks hook fails, the output shows the secret only as REDACTED, and the commit is not made
### Scenario: clean commit
- GIVEN the hooks are installed and a staged change contains no secret
- WHEN a developer commits
- THEN the gitleaks hook passes
### Scenario: scan weakened
- GIVEN the gitleaks entry in `.pre-commit-config.yaml` differs from the above, the file has top-level keys other than `repos` or hook repositories other than the local hooks, gitleaks and actionlint (PLT-009), or a `.gitleaks.toml`, a `.gitleaksignore` or an inline allow comment is added
- WHEN the tests run
- THEN the PLT-008 test fails

## PLT-009 Backend checks in CI
On every pull request and every push to `main`, CI SHALL run the backend checks, and the run SHALL fail if any check fails (§19, ENG-7, ENG-9, ENG-11, ADR-0017).
- `.github/workflows/ci.yml` runs on `pull_request` (types `opened`, `synchronize`, `reopened`, `labeled`, `unlabeled`) and on `push` to `main`, with `permissions: contents: read` for the whole workflow.
- Job `backend` (id and name both `backend`, so it can be a required status check, ENG-9) on `ubuntu-latest`, with these named steps in this order, the backend commands running in `backend/`:
  1. check out the repository
  2. install uv 0.13.15 (the version used locally), with setup-uv's own cache off (`enable-cache: false`) and the uv cache at `${{ runner.temp }}/uv-cache` (`cache-local-path`)
  3. install Node.js exactly as in the `frontend` job (FE-008), because the PLT-007 tests install the frontend in their temporary repository
  4. restore and save a cache of that uv cache folder and `~/.cache/pre-commit` (the PLT-007/PLT-008/PLT-009 tests build gitleaks and actionlint there), keyed on `backend/uv.lock`, `.github/semgrep/uv.lock` (the PLT-014 tests run Semgrep) and `.pre-commit-config.yaml`
  5. `uv sync --locked` (hash-locked install, SEC-60)
  6. `uv lock --check`
  7. `uv run ruff check` (PLT-005)
  8. `uv run ruff format --check` (PLT-005)
  9. `uv run mypy` (PLT-006)
  10. `uv run lint-imports` (PLT-004)
  11. `uv run pytest` (PLT-001; it measures coverage and fails below the PLT-011 80% gate; it also runs every pytest-based check, including PLT-004's outside-library check and the PLT-005/PLT-006 configuration checks)
  12. `uv run coverage report --include="src/cva/domain/*,src/cva/application/*" --fail-under=90` (PLT-011, the domain + application gate)
  13. `uv run coverage report --include="tools/security_gate.py,tools/verified_binary.py" --fail-under=90` (PLT-011, the gate for the two security tools)
  14. `make -C .. secrets` and `make -C .. up` (start the stack; PLT-021's proof needs it on Linux Docker Engine)
  15. `proxy` has no way out (PLT-021, D-24), a `bash` step: from inside `proxy`'s network (a container started with `--network container:<proxy>` from the `api` image, which has Python), connecting to `example.com:443` and to `generativelanguage.googleapis.com:443` must both fail, and the same probe from inside `egress-proxy`'s network must connect to `generativelanguage.googleapis.com:443` (so a broken probe cannot pass). It is a CI step, not a pytest test: Docker Desktop cannot enforce it (D-24), and a test is never skipped
  16. `make -C .. down`, run even when an earlier step failed (`if: always()`)
- This is the start of the §19 order (hash-locked install → lint, format, types, layer contracts → tests). gitleaks over the history is the `secrets` job (PLT-010, F1f-1b) and the coverage gates are steps 11 to 13 (PLT-011); steps 14 to 16 are PLT-021's Linux proof; Dependabot is PLT-012 (F1f-1f); the scanners are the `sast` and `dependency-scan` jobs (PLT-014, PLT-015). The image scan and SBOMs are the `images` job (PLT-020); configuration and licence scans come later (SEC-61).
- Every third-party action, in every job of every workflow in `.github/workflows/`, is pinned to a full 40-character commit SHA, with its release tag in a comment (ADR-0017): `actions/checkout` v7.0.1, `astral-sh/setup-uv` v10.4.2, `actions/cache` v6.1.0, `actions/setup-node` v7.2.0 (FE-008), `actions/upload-artifact` v7.0.2 (PLT-020).
- The workflow's jobs are exactly `spec-check`, `backend`, `secrets` (PLT-010), `sast` (PLT-014), `dependency-scan` (PLT-015), `frontend` (FE-008, specs/frontend/spec.md) and `images` (PLT-020).
- Every job has a timeout, so a stuck step (for example a download) fails the run instead of holding a runner for GitHub's default 6 hours: `timeout-minutes: 45` for `backend`, whose tests took about 21 minutes on a developer's laptop on 22 Dec 2026 with the network and container tests (image builds, the stack smoke test, Trivy), and `timeout-minutes: 30` for every other job (product owner decision, 22 Dec 2026).
- The `spec-check` job stays and runs on pull requests only, because it compares the branch with its base. `CODE_PATHS` adds `config/`, `prompts/`, `deploy/`, `perf/` and `quality/` (ADR-0018 repository layout; `quality/` holds the ADR-0017 quality-report script), and its comment points to the ADR-0018 repository layout (it said CVA-SPEC.md §8.6, which does not exist; ADR-0018 supersedes ADR-0007). Its `actions/checkout` uses the same pinned SHA as the `backend` job.
- actionlint checks the workflow, through its official pre-commit hook in `.pre-commit-config.yaml`, set up exactly like gitleaks (PLT-008): repository `https://github.com/rhysd/actionlint`, hook `actionlint`, `rev` frozen to the commit of release v1.7.12 (`914e7df21a07ef503a81201c76d2b11c789d3fca`, tag in a comment) and `language_version: 1.25.0`, the Go version in that release's `go.mod`. pre-commit builds it once and caches it. The hook runs before every commit that changes a file in `.github/workflows/`. actionlint also runs shellcheck on `run:` scripts when shellcheck is installed; it is installed on GitHub's Ubuntu runners but may not be on a developer's machine.
- **Branch protection (ENG-9):** the repository owner marks `backend`, `spec-check`, `secrets`, `sast`, `dependency-scan`, `frontend` and `images` as required status checks on `main` in the GitHub settings (ruleset "main"); this setting is not in the repository.
- **Checked by:** PLT-009 tests: `uv run --directory backend pre-commit run actionlint --all-files` passes; the actionlint entry in `.pre-commit-config.yaml` matches the above; every `uses:` in every workflow file is pinned to a 40-character SHA with a tag comment; the workflow's top-level keys, triggers and permissions, the whole `backend` job and the keys of the `spec-check` job match the above, every job's `timeout-minutes` is 30 except `backend`'s 45, so for example `continue-on-error`, a step `if` other than step 16's `if: always()`, or an extra `env` fails the test. Proof on GitHub: a throwaway pull request with a lint error fails the `backend` check and is closed without merging; recorded in the change record.
### Scenario: clean pull request
- GIVEN a pull request whose backend passes every check
- WHEN CI runs
- THEN the `backend` job passes
### Scenario: failing check
- GIVEN a pull request with a lint error, format error, type error, broken layer contract or failing test in `backend/`
- WHEN CI runs
- THEN the `backend` job fails, and with the required check set the pull request cannot be merged
### Scenario: workflow weakened
- GIVEN a third-party action is not pinned to a commit SHA, a backend step is missing or changed, the actionlint entry differs from the above, or actionlint reports a problem
- WHEN the tests run
- THEN a PLT-009 test fails

## PLT-010 Full-history secret scan
The whole git history of a repository SHALL be scannable for secrets with the official gitleaks release, the same version as the pre-commit hook (PLT-008), checked against pinned SHA-256 checksums before it runs (SEC-28, SEC-61, ADR-0017). F1f-1b-1 proves the scan with tests; F1f-1b-2 runs it in CI on this repository's whole history, as the `secrets` job.
- **Pinned checksums:** `.github/gitleaks/gitleaks_8.30.1_checksums.txt` holds, unchanged, the two lines of the release's published `gitleaks_8.30.1_checksums.txt` for `gitleaks_8.30.1_linux_x64.tar.gz` and `gitleaks_8.30.1_windows_x64.zip`, so `sha256sum --check` can read it. The version in its name is PLT-008's (v8.30.1).
- **Download:** from `https://github.com/gitleaks/gitleaks/releases/download/v8.30.1/`, the file for the machine running the scan: Linux x86-64 → `gitleaks_8.30.1_linux_x64.tar.gz`, Windows x86-64 → `gitleaks_8.30.1_windows_x64.zip`. On any other platform the scan stops with an error naming the supported ones; it is not skipped.
- **Checksum first:** the downloaded file's SHA-256 is compared with the pinned one before the file is opened. On a mismatch the scan stops with an error, and nothing is extracted or run. Only the `gitleaks` (or `gitleaks.exe`) program is extracted from the archive, found by that exact name at the top of the archive, and its bytes are written to a fixed file name chosen by the helper inside the temporary folder, never to the path stored in the archive; a member with any other path (for example `../x`) is not used.
- **Command:** `gitleaks git --redact --verbose`, run in the repository's root folder, the same flags as the PLT-008 hook without its staged-only ones: every non-merge commit on every branch git has, gitleaks' default rules, no allowlist (PLT-008), `--redact` so a secret's value never appears in the output (CLAUDE.md: never log secrets), and `--verbose` so each finding is printed with its rule, file and commit (and the commit's author, already public in the history). Exit code 0 means no leaks; 1 means a leak was found. The tests and the F1f-1b-2 CI job use exactly this command.
- **No gitleaks settings from the environment:** the scan runs with every environment variable whose name starts with `GITLEAKS_` removed, because gitleaks reads a custom config (and so an allowlist) from some of them, for example `GITLEAKS_CONFIG`. The test helper removes them; the CI job runs gitleaks with an empty environment apart from `PATH` and `HOME`, and sets no `GITLEAKS_` variable anywhere.
- The tests download the release once per test session into pytest's temporary folder, with no cache in the repository; network access is needed, as for PLT-007 and PLT-008.
- **CI job `secrets` (F1f-1b-2):** in `.github/workflows/ci.yml`, on the same triggers as `backend` (every pull request and every push to `main`) and under the workflow's `permissions: contents: read`. Id and name both `secrets`, so it can be a required status check; on `ubuntu-latest`, `timeout-minutes: 30` (PLT-009); no cache for the program, which is downloaded on every run. Its steps, in this order:
  1. check out the repository with `actions/checkout` at the same pinned SHA as the other jobs (PLT-009), with `fetch-depth: 0`, so every branch and commit is there
  2. one named step, `shell: bash`, whose script is exactly these lines, run in the repository's root folder:
     ```
     set -euo pipefail
     curl --fail --location --proto '=https' --proto-redir '=https' --output gitleaks_8.30.1_linux_x64.tar.gz https://github.com/gitleaks/gitleaks/releases/download/v8.30.1/gitleaks_8.30.1_linux_x64.tar.gz
     grep ' gitleaks_8.30.1_linux_x64.tar.gz$' .github/gitleaks/gitleaks_8.30.1_checksums.txt | sha256sum --check --strict -
     tar -xzf gitleaks_8.30.1_linux_x64.tar.gz gitleaks
     env -i PATH="$PATH" HOME="$HOME" ./gitleaks git --redact --verbose
     ```
  - `curl --fail` stops on an HTTP error; `--proto '=https'` and `--proto-redir '=https'` allow HTTPS only, also on the release's redirect to GitHub's download host.
  - `sha256sum --check --strict` runs before `tar`; if the line is missing (`grep` fails, `pipefail`) or the hash differs, the step stops and nothing is extracted or run.
  - `tar` extracts only the member named `gitleaks`, which the release puts at the top of the archive, to `./gitleaks`; the archive's other files are not extracted. The downloaded files are not committed; `gitleaks git` scans commits, not the working folder.
  - `env -i` starts gitleaks with an empty environment except `PATH` and `HOME`, so no `GITLEAKS_` variable, or any other, reaches it.
  - The URL, file name, version and command are the ones in the test helper (`backend/tests/gitleaks_release.py`), so CI and the tests run the same gitleaks the same way. The helper runs the extracted gitleaks through `backend/tools/verified_binary.py` (PLT-013), and downloads with a literal URL for each platform, passed to `urlopen` as its only argument (Semgrep's `dynamic-urllib-use-detected` accepts a literal URL only then). So the timeout is set before any download instead: the download function first calls `socket.setdefaulttimeout(120)` (seconds; `DOWNLOAD_TIMEOUT_SECONDS` in the helper), and a stuck download fails instead of hanging the run.
- **Proof on GitHub:** the `secrets` job of the pull request that adds it scans this repository's real history and must pass; there is no throwaway pull request with a secret, because the history tests already prove a secret is found.
- **Branch protection (ENG-9):** after merge, the repository owner adds `secrets` to the required status checks of the `main` ruleset; this setting is not in the repository.
- **Updating gitleaks:** replace the checksums file (new name, the new release's two lines) in the same change as PLT-008's `rev`, tag comment and `language_version`, and the version and file name in the test helper and the `secrets` job.
- **Checked by:** PLT-010 tests: the checksums file is exactly the two published lines and its version is PLT-008's tag; a file whose SHA-256 differs is refused before extraction; an archive whose program member has another path (for example `../gitleaks`) is not used and nothing is written outside the temporary folder; on a temporary git repository, with the downloaded gitleaks, a fake secret in an earlier commit that a later commit deletes is found (exit code 1, rule `github-pat`, the earlier commit's hash, `REDACTED`, and the secret's value absent from the output), and a clean history passes (exit code 0); the download function's first statement sets the 120-second socket timeout (a copy without it is detected); with `GITLEAKS_CONFIG` set to a config that allowlists everything, the deleted secret is still found; the `secrets` job is exactly as above (triggers and permissions from the workflow, id, name, runner, the pinned checkout with `fetch-depth: 0`, one bash step with exactly those lines, built from the helper's URL, file name and command, so the checksum check comes before `tar` and `env -i` before `./gitleaks`), and the text `GITLEAKS_` appears nowhere in the job; actionlint passes on the workflow (PLT-009). The fake secret is built when the test runs, never written in a file in this repository.
### Scenario: secret deleted from the latest version but still in history
- GIVEN a repository where one commit adds a secret matching a gitleaks default rule and a later commit deletes it
- WHEN `gitleaks git --redact --verbose` runs in it
- THEN it exits with code 1, the finding names the earlier commit, and the output shows the secret only as REDACTED
### Scenario: clean history
- GIVEN a repository whose history has no secret
- WHEN `gitleaks git --redact --verbose` runs in it
- THEN it exits with code 0
### Scenario: allowlist from the environment
- GIVEN `GITLEAKS_CONFIG` (or any other `GITLEAKS_` variable) is set, pointing to a config that allowlists everything
- WHEN the scan runs on a history with a secret
- THEN the variable is not passed to gitleaks, and the secret is still found
### Scenario: download tampered with
- GIVEN the downloaded file's SHA-256 differs from the pinned checksum
- WHEN the scan prepares gitleaks
- THEN it stops with an error and nothing is extracted or run
### Scenario: secret scan in CI
- GIVEN a pull request, or a push to `main`
- WHEN CI runs
- THEN the `secrets` job scans the whole history with the checked gitleaks and fails if it finds a secret; with `secrets` required in the ruleset, the pull request cannot be merged
### Scenario: pins weakened
- GIVEN the checksums file differs from the release's published lines, its version differs from PLT-008's tag, or the `secrets` job differs from the above (for example the checksum check moved after `tar`, `env -i` removed, a `GITLEAKS_` variable added, or a shorter checkout history)
- WHEN the tests run
- THEN a PLT-010 test fails

## PLT-011 Coverage measured and gated
Every `uv run pytest` in `backend/` without `--no-cov` SHALL measure the coverage of `backend/src/cva` and of the six tool modules in `backend/tools` (PLT-006), with branches, and fail when the total for all of them is below 80%; the coverage of `cva.domain` and `cva.application` together (the backend CI job's step 12), and of the two security tools together (step 13), SHALL then each be checked by a separate command after it, each failing below 90% (TST-1, ADR-0017, stack.md).
- **Tool:** pytest-cov (MIT), which runs coverage.py (Apache-2.0), as a development dependency with a lower bound (`>=`), as pytest is, locked in `backend/uv.lock`.
- **Configuration, only in `backend/pyproject.toml`** (no `.coveragerc`, `setup.cfg`, `tox.ini`, `pytest.ini`, `.pytest.ini`, `pytest.toml` or `.pytest.toml`; pytest reads each of these before `pyproject.toml`, even an empty one, which would drop the `addopts` below):
  - `[tool.pytest.ini_options]`: `addopts = ["--cov", "--cov-report=term-missing", "--strict-markers"]`, so a plain `uv run pytest`, and so the backend CI job's pytest step (PLT-009), measures coverage and prints the missed lines, and an unregistered marker is an error; `pythonpath = ["tools"]`, so tests import the two security tools and run them in the test process, where coverage sees them; `markers = ["network: needs internet access ..."]` (see "Network tests" below).
  - `[tool.coverage.run]`: `source_pkgs = ["cva", "security_gate", "verified_binary", "stack", "osv_release", "trivy_release", "completion_gate"]` (the `cva` package from `src/` and the six tool modules from `tools/`, not the tests; a module no test imports counts as 0%), `branch = true`.
  - `[tool.coverage.report]`: `fail_under = 80`, `precision = 2`. coverage.py compares the total rounded to `precision` decimals with `fail_under`; with its default of 0 decimals, 79.5% would round to 80 and pass.
- **No exclusion settings and no pragmas:** the coverage configuration has no `exclude_lines`, `exclude_also`, `omit`, `partial_branches` or any other setting beyond those above, and the code in `backend/src/cva` and `backend/tools` has no coverage exclusion pragmas (`# pragma: no cover`, `# pragma: no branch`, with or without the colon, in any spacing and in any case: stricter than coverage.py, which recognises each word only in lower or upper case), because each removes code from the count, as `# noqa` does for ruff (PLT-005). coverage.py's three built-in defaults apply: function bodies that are only `...`, `if TYPE_CHECKING:` blocks, and the never-taken branch of constant `while True:` / `if True:` conditions — none of them can hide code that runs.
- **Domain + application gate (F1f-1g-2):** after `uv run pytest`, in `backend/`: `uv run coverage report --include="src/cva/domain/*,src/cva/application/*" --fail-under=90`. It reads the data file the pytest run just wrote, so it counts lines and branches with the same settings and `precision = 2`, over the two layers together. coverage.py has only one `fail_under` setting, used by the 80% gate, so 90 and the two layers are written in this one command; the backend CI job runs it as its own step (PLT-009, step 12).
  - While the two layers hold no executable code, only their empty `__init__.py` files are measured: 0 statements, reported as 100.00%, so the gate passes. The first executable line in either layer counts at once.
  - If no file of either layer is measured (the packages were removed, against PLT-002), coverage.py prints "No data to report." and the step fails.
  - Locally, run the same command after `uv run pytest`; it reads `backend/.coverage`.
- **Security tools (F1f-1c):** after `uv run pytest`, in `backend/`: `uv run coverage report --include="tools/security_gate.py,tools/verified_binary.py" --fail-under=90`, the backend CI job's step 13 (PLT-009), over the two together. The gate decides whether a security finding fails the build, and the runner runs downloaded programs, so they are held to 90% like domain and application. They are also part of the 80% total.
- **Network tests:** tests that need internet access (Semgrep rules fetch and Semgrep runs, pip-audit, OSV-Scanner: PLT-014, PLT-015) carry the `network` marker. Offline, locally, `uv run pytest -m "not network"` deselects them (its coverage totals are then not meaningful). CI never deselects them: step 11 is exactly `uv run pytest`, `addopts` has no `-m`, `-k`, `--deselect` or `--ignore`, no `PYTEST_ADDOPTS` is set anywhere in the workflow, and no network test is skipped (no `skip`, `skipif` or `importorskip` in a network test).
- `.coverage` (coverage.py's data file) is listed in `.gitignore`.
- **Running a few tests:** a run of only some tests also checks the 80% total and can fail; add `--no-cov` for such runs. The pre-commit hooks (PLT-007) do not run pytest.
- On 2026-12-21 the coverage of `cva` is 100% (22 statements, no branches).
- **Checked by:** PLT-011 tests: the configuration above is exactly in `backend/pyproject.toml` (its `[tool.coverage]` and `[tool.pytest]` tables hold nothing else, so any exclusion, omit or other setting fails) and in no other file (`.coveragerc`, `setup.cfg`, `tox.ini`, `pytest.ini`, `.pytest.ini`, `pytest.toml`, `.pytest.toml` in `backend/`); the pytest-cov requirement has a `>=` lower bound; each pragma form is detected in a temporary copy, and `backend/src/cva` and `backend/tools` have none (the test builds the pragma strings when it runs); on a temporary copy (the real `pyproject.toml` and `uv.lock`, with its own small `src/cva` and tests, run with no coverage variables from the outer run), `uv run pytest` fails when `cva` is below 80%, including at 79.59%, and when the lines are covered but the branches bring the total below 80%, and passes at exactly 80% and above; on the same copy, the domain + application command fails when the two layers together are below 90% (including at 89.80%, and when they are below 90% while all of `cva` is above 80% and `uv run pytest` passes), passes at exactly 90% (also when one layer is below 90% and the other brings the two together to 90%) and above, and passes while both layers hold only empty `__init__.py` files; code in a feature subpackage (`src/cva/domain/benchmark/`) below 90% fails and at or above passes, so the `*` pattern is shown to reach subfolders; with neither layer package present, it fails with "No data to report."; the command the tests run is the CI step's command, split into words; the backend job's step 12 is exactly that command (PLT-009 test); the security-tools command fails on a temporary copy where the two tools together are below 90% and passes at 90%, and step 13 is exactly that command; the `network` marker is registered, every PLT-014 and PLT-015 test that needs the network carries it (enforced when the tests are collected: a test using the `semgrep_rules`, `osv_program` or `online` fixture without the marker stops the run), and the CI rules under "Network tests" hold (a test reads `ci.yml` and `pyproject.toml`).
### Scenario: coverage below the gate
- GIVEN the tests leave the total coverage of `cva`, lines and branches together, below 80%
- WHEN `uv run pytest` runs, locally or in the backend CI job
- THEN it fails and names the required 80%
### Scenario: coverage at or above the gate
- GIVEN the total coverage of `cva` is 80% or more
- WHEN `uv run pytest` runs
- THEN the coverage gate passes
### Scenario: domain and application below 90%
- GIVEN the tests leave the coverage of `cva.domain` and `cva.application` together below 90%, even if all of `cva` is at 80% or more
- WHEN the domain + application command runs after `uv run pytest`, locally or in the backend CI job
- THEN it fails
### Scenario: domain and application at or above 90%, or still empty
- GIVEN the two layers together are at 90% or more, or hold no executable code yet
- WHEN the domain + application command runs
- THEN it passes
### Scenario: security tools below 90%
- GIVEN the tests leave the coverage of `tools/security_gate.py` and `tools/verified_binary.py` together below 90%
- WHEN step 13 runs after `uv run pytest`
- THEN it fails
### Scenario: gate weakened
- GIVEN the coverage configuration differs from the above (for example a lower `fail_under`, fewer decimals, branches off, a source other than `cva` and the six tool modules, or coverage switched off in `addopts`), is set in another file, an exclusion pragma is added, the domain + application step or the security-tools step is missing or changed, or CI deselects or skips the network tests
- WHEN the tests run
- THEN a PLT-011 test fails

## PLT-012 Dependency updates (Dependabot)
Dependabot SHALL propose updates to the Python dependencies of the backend and of the Semgrep project, to the frontend's npm dependencies and to the GitHub Actions in the workflows once a week, only for releases at least 7 days old (SEC-60, ADR-0017).
- `.github/dependabot.yml` is exactly:
  ```yaml
  version: 2
  updates:
    - package-ecosystem: "uv"
      directory: "/backend"
      schedule:
        interval: "weekly"
      cooldown:
        default-days: 7
      labels:
        - "no-spec-change"
        - "dependencies"
    - package-ecosystem: "uv"
      directory: "/.github/semgrep"
      schedule:
        interval: "weekly"
      cooldown:
        default-days: 7
      labels:
        - "no-spec-change"
        - "dependencies"
    - package-ecosystem: "npm"
      directory: "/frontend"
      schedule:
        interval: "weekly"
      cooldown:
        default-days: 7
      labels:
        - "no-spec-change"
        - "dependencies"
    - package-ecosystem: "docker"
      directory: "/backend"
      schedule:
        interval: "weekly"
      cooldown:
        default-days: 7
      ignore:
        - dependency-name: "python"
          versions: [">= 3.13"]
        - dependency-name: "*astral-sh/uv"
      labels:
        - "no-spec-change"
        - "dependencies"
    - package-ecosystem: "docker"
      directory: "/frontend"
      schedule:
        interval: "weekly"
      cooldown:
        default-days: 7
      ignore:
        - dependency-name: "node"
          update-types: ["version-update:semver-major"]
      labels:
        - "no-spec-change"
        - "dependencies"
    - package-ecosystem: "docker"
      directory: "/deploy/egress-proxy"
      schedule:
        interval: "weekly"
      cooldown:
        default-days: 7
      labels:
        - "no-spec-change"
        - "dependencies"
    - package-ecosystem: "docker"
      directory: "/deploy/proxy"
      schedule:
        interval: "weekly"
      cooldown:
        default-days: 7
      labels:
        - "no-spec-change"
        - "dependencies"
    - package-ecosystem: "docker"
      directory: "/deploy/db"
      schedule:
        interval: "weekly"
      cooldown:
        default-days: 7
      ignore:
        - dependency-name: "postgres"
          versions: [">= 17"]
      labels:
        - "no-spec-change"
        - "dependencies"
    - package-ecosystem: "github-actions"
      directory: "/"
      schedule:
        interval: "weekly"
      cooldown:
        default-days: 7
      labels:
        - "no-spec-change"
        - "dependencies"
  ```
- **`uv`** reads `backend/pyproject.toml` and `backend/uv.lock`, and `.github/semgrep/pyproject.toml` and `.github/semgrep/uv.lock` (Semgrep's own project, PLT-014); **`npm`** reads `frontend/package.json` and `frontend/package-lock.json` (FE-003); **`docker`** reads the `FROM` lines of `backend/Dockerfile`, `frontend/Dockerfile`, `deploy/egress-proxy/Dockerfile`, `deploy/proxy/Dockerfile` and `deploy/db/Dockerfile` and proposes new digests (PLT-018, PLT-021, PLT-023, DB-001). The `postgres` image stays on version 16 (ADR-0003). Its `ignore` rules (product owner decision, 22 Dec 2026): the backend's `python` image gets 3.12 patch releases only (`>= 3.13` ignored, so a Python minor upgrade stays a deliberate change; PLT-001 pins 3.12); the `uv` image is never proposed (`*astral-sh/uv` matches the name with or without its registry host): it moves by hand together with the CI jobs' uv version and the `uv_build` bound; the frontend's `node` image ignores major versions (FE-002 pins Node.js 26). GitHub's documentation does not say how Dependabot reads tag suffixes such as `-slim-trixie` or `-alpine3.25` as versions; the first Dependabot run after merge is checked against these rules; **`github-actions`** with `/` reads `.github/workflows/`.
- **Cooldown:** a new release is proposed only 7 days after it is published, as protection against a bad release that is withdrawn soon after. It applies to version updates, not to security updates.
- **Labels:** the two labels replace Dependabot's default labels. `no-spec-change` makes the `spec-check` job skip (PLT-009), so a version bump needs no spec change; every other required check must still pass. Dependabot ignores a label that does not exist in the repository; both labels exist (`dependencies` was created on 21 Dec 2026 for this requirement).
- **Updated by hand, not by Dependabot:** the gitleaks and actionlint pre-commit hooks (`rev`, tag comment and `language_version` change together, PLT-008, PLT-009); the gitleaks checksums file, the test helper and the `secrets` job (PLT-010); the uv version in the CI jobs (`0.13.15`), the `uv` image in `backend/Dockerfile` and the `uv_build` bound; the Node.js version (FE-002); the Semgrep rules commit (PLT-014); the OSV-Scanner version and its checksums file (PLT-015); the Trivy version, its checksums file and the `images` job's download step (PLT-020); the Debian `squid` package version in `deploy/egress-proxy/Dockerfile` (PLT-021) and the Debian `nginx` package version in `deploy/proxy/Dockerfile` (PLT-023). Dependabot's `pre-commit` ecosystem is not used, because it would change `rev` alone.
- **Action pins:** the PLT-009 test checks each action's exact commit SHA and tag, and PLT-009 lists them. A Dependabot pull request that moves an action therefore fails `backend` until a person adds the new SHA and tag to PLT-009 and its test in the same pull request; it is then a spec change, and `spec-check` passes on its own. That human check is intended: before the new SHA goes into PLT-009, a person checks the action's release (what changed, and that the SHA is the tag's commit).
- **npm versions:** FE-003's test checks that every frontend dependency version is exact and that every package in the lock file has an integrity hash, not which version each one is, so a Dependabot npm pull request needs no spec change and `no-spec-change` applies. Node.js and npm are pinned exactly and updated by hand (FE-002). Dependabot runs its own Node.js and npm; if `engine-strict` (FE-002) stops its update jobs, that shows in the first run (Proof on GitHub).
- **Dependabot alerts and security updates** (alerts for known-vulnerable dependencies, and pull requests that fix them) are switched on by the repository owner in the GitHub settings (Settings → Code security); this setting is not in the repository.
- **Proof on GitHub:** after merge, Dependabot's first run appears under Insights → Dependency graph → Dependabot, with no configuration error.
- **Checked by:** PLT-012 tests: `.github/dependabot.yml` parses as YAML and equals the above exactly (any other key, ecosystem, directory, interval, cooldown or label fails), and there is no other `dependabot.*` file in `.github/`; the existing actionlint test still passes (actionlint does not read `dependabot.yml`).
### Scenario: weekly update
- GIVEN a new release of a backend or frontend dependency or an action, published at least 7 days ago
- WHEN Dependabot's weekly run finds it
- THEN it opens a pull request labelled `no-spec-change` and `dependencies`, and CI runs on it
### Scenario: configuration changed
- GIVEN `.github/dependabot.yml` differs from the above
- WHEN the tests run
- THEN a PLT-012 test fails

## PLT-013 Scanner exceptions and the security gate
A scanner finding SHALL fail the build unless an exception in the one exceptions file covers it, and every exception SHALL be complete, owned and time-boxed (SEC-62, ADR-0017).
- **The file:** `config/security-exceptions.yaml`, the only place exceptions live. It holds exactly these 15 entries (the file is the full text, with each entry's `reason`):
  - semgrep `dangerous-subprocess-use-audit`, scope `backend/tools/verified_binary.py`, owner JG, expires 2027-03-21: the verified-binary runner below.
  - For `.github/semgrep/uv.lock` (PLT-015), reviewed 22 Dec 2026, owner JG, expires 2027-01-21 (30 days, shorter than the 90-day limit), scope the package name, one entry per advisory for each scanner under the ID that scanner reports (pip-audit the CVE, OSV-Scanner the GHSA):
    - `mcp` 1.29.0: CVE-2026-59951 / GHSA-84m7-p3x7-pcfv, CVE-2026-116684 / GHSA-w4fh-qvv9-3v23, CVE-2026-116685 / GHSA-5h93-6whr-6q8j, CVE-2026-116686 / GHSA-rwrf-2pqf-9j8j, CVE-2026-115563 / GHSA-qx49-fqc8-xw99. They affect MCP server and client code that `semgrep scan` as CI runs it never starts (only `semgrep mcp` does); semgrep 1.189.0 and 1.190.0 pin `mcp==1.29.0` exactly, so upgrading Semgrep does not fix them.
    - `wcmatch` 8.5.2: CVE-2026-132276 / GHSA-53pm-wgxf-c6qf, a slowdown when a file name is matched against a pattern with several `*`. `semgrep scan` calls the affected function for rules with `paths` patterns, but at rules commit 42b26ef those patterns have at most one `*` (worst case about 1.5 ms on crafted names, measured 22 Dec 2026), the 30-minute job timeout caps any slowdown, and a PLT-014 test fails if a rule's path pattern has more than one `*`. The fix, wcmatch 11.2, is outside Semgrep's `wcmatch~=8.3`.
    - `wcmatch` 8.5.2: CVE-2026-141598 / GHSA-5fhc-4v76-7q52 (reviewed 23 Dec 2026, owner US), a slowdown for patterns with three or more `**`. Semgrep adds at most two to our rule patterns, which have at most one `*` (worst case about 2 ms, measured 23 Dec 2026). The existing PLT-014 test guards this. The fix, wcmatch 13.0, is outside Semgrep's `wcmatch~=8.3`.
  Each entry is renewed (a new `expires`, at most 90 days ahead, in a reviewed pull request, after checking it again) or removed before it expires; the gate checks every entry before any scan, so after 21 Jan 2027 every scan job (`sast` and `dependency-scan`) fails until the fourteen lock entries are renewed or removed, and after 21 Mar 2027 likewise until the runner's entry is. `config/` is in spec-check's code paths (PLT-009), so adding an exception is a reviewed pull request with a change record, or with the `no-spec-change` label and a reason.
- **Entry:** every field is required and non-empty:
  ```yaml
  exceptions:
    - scanner: bandit        # bandit | semgrep | pip-audit | osv-scanner | trivy
      id: B602               # Bandit test ID, Semgrep rule id, or advisory ID (PYSEC-, GHSA-, CVE-, ...)
      scope: backend/src/cva/adapters/example.py   # SAST: the exact path of one file from the repository root; dependency scanners: the package name
      owner: JG              # initials, never a name
      reason: "why the finding is accepted, and what removes it"
      expires: 2027-03-01    # ISO date: the last day the exception applies
  ```
  No other keys, at the top level or in an entry.
- **Scope:** for Bandit and Semgrep, the exact path of one file from the repository root, with `/` separators: no glob characters (`*`, `?`, `[`, `]`), no leading `/`, no `\`, no `..`, no empty or `.` part (so not `./x`, `a//x`, `a/./x` or a trailing `/`), not an absolute path, and the file must exist when the gate runs, otherwise the entry fails validation. An exception therefore covers one file, never a folder or a pattern. For pip-audit and OSV-Scanner, the package name.
- **Time-box:** `expires` is at most `exception_max_days_ahead` days after today (UTC). The number is in `config/defaults/security-gate.yaml` (`exception_max_days_ahead: 90`), not in code. An entry expires after its `expires` day; an expired entry, or one beyond the limit, fails the build whether or not any finding uses it.
- **Gate:** `backend/tools/security_gate.py`, run with `uv run python tools/security_gate.py <scanner> ...` in `backend/`. For each scanner it:
  1. validates the exceptions file and the setting: a missing, empty or unknown field, an unknown scanner, an invalid date, an expired entry, an entry beyond the time-box, a SAST scope that is not an existing file's exact path, or two entries with the same scanner, id and scope (package names compared normalised) fails, with the entry's position and the reason;
  2. runs the scanner with its fixed command (PLT-014, PLT-015) and reads its JSON; any exit code other than the scanner's "no findings" and "findings" codes, or output that is not the expected JSON, fails;
  3. drops findings an exception covers: same scanner, same id (for dependency scanners the advisory ID or one of its aliases), and the finding's file is the scope's file (SAST, exact path) or its package name equals the scope (dependency scanners, names compared normalised); for `trivy` (PLT-020) the scope is the package name (normalised) for a vulnerability, or the file's exact path in the image (it starts with `/`) for a secret;
  4. fails if a blocking finding is left, printing for each the scanner, id, and file and line or package and version, never the code or text it matched; it lists exceptions that matched nothing, without failing.
- **No suppression outside the file:** the code in `backend/src`, `backend/tests` and `backend/tools` has no `# nosec` and no `nosemgrep` comments, in any spacing or case; Bandit has no configuration file and no skipped tests; Semgrep has no excluded rules. No `.bandit`, `bandit.yaml`, `bandit.yml`, `.semgrep.yml`, `.semgrep.yaml` or `.semgrepignore` exists anywhere in the repository (outside `.git` and virtual environments), apart from the root `.semgrepignore` (PLT-014): Bandit reads a `.bandit` in any folder it scans.
- **Verified-binary runner:** `backend/tools/verified_binary.py` holds only the code that runs a downloaded program whose checksum was verified before: it takes an absolute path to an existing file and a fixed argument list, and runs it without a shell. Nothing else is in that file. The gitleaks test helper (PLT-010) and the gate's OSV-Scanner (PLT-015) and Trivy (PLT-020) runs use it; no other code runs a program from a variable path. It is the only scope of a SAST exception: `security_gate.py` and the tests have none, and run `uv` and `git` by literal program names.
- **YAML is read only with `yaml.safe_load`:** the exceptions file and the setting are untrusted input, so the gate never calls `yaml.load`, `yaml.load_all`, `yaml.full_load`, `yaml.unsafe_load` or any other loader, passes no `Loader`, does not import `yaml` under another name and does not use the `yaml` module as a value (for example `getattr(yaml, ...)`).
- **Coverage:** the gate and the runner are measured by every `uv run pytest` and must reach 90% together, with branches (PLT-011, step 13); their tests call them in the test process, and run only the scanners as separate programs.
- **Checked by:** PLT-013 tests (on temporary copies of the exceptions file and setting): an expired entry fails; an entry beyond 90 days fails and one at 90 days passes; each missing or empty field fails; an unknown scanner, an unknown key and an invalid date fail; two entries with the same scanner, id and scope fail, including package names that differ only in spelling (`Jinja2`, `jinja2`); a SAST scope with a glob character, a leading `/`, `\`, `..`, an empty or `.` part (`./x`, `a//x`, `a/./x`, a trailing `/`) or an absolute path fails, and so does one naming a missing file or a folder; a valid, current entry removes exactly its finding and no other (a SAST scope covers only its own file); the real file and setting are valid, the setting is 90, and the file holds exactly the 13 entries above (each field compared), and the `wcmatch` reason names its guard test, which exists; the runner refuses a relative path and a missing file, and `verified_binary.py` defines nothing but its runner; each suppression comment form is detected in a temporary copy (comment strings built at run time) and the current tree has none; no scanner configuration file exists anywhere in the repository apart from the root `.semgrepignore`, and one in a subfolder of a temporary copy is detected; the gate's syntax tree has no call to a `yaml` function other than `safe_load`, no `Loader`, no aliased `yaml` import and no use of `yaml` as a value (the test fails on temporary copies that call `yaml.load`, `getattr(yaml, 'load')` or `import yaml as y`).
### Scenario: expired exception
- GIVEN an entry whose `expires` is before today
- WHEN any scan job runs
- THEN the gate fails and names the entry, even if no finding uses it
### Scenario: covered finding
- GIVEN a finding and a complete, current exception with its scanner, id and scope
- WHEN the gate runs
- THEN that finding does not fail the build, and any other finding still does

## PLT-014 Static analysis (SAST)
CI SHALL run Bandit over the backend code and Semgrep CE over the backend and frontend code, and the build SHALL fail on any high or critical finding not covered by an exception (SEC-61, SEC-62, ADR-0017).
- **Bandit** is a backend development dependency pinned to one exact version (`bandit==1.9.4`, Apache-2.0). The gate runs, in `backend/`, `uv run --locked --project <backend> bandit -r src tests tools --severity-level high -f json -q` (`-q` because above 50 files Bandit prints a progress bar on stdout, which breaks the JSON; it changes no finding; Bandit's levels are low, medium and high; high blocks, at any confidence).
- **Semgrep CE** (`semgrep==1.189.0`, LGPL-2.1) is in its own locked project, `.github/semgrep/pyproject.toml` and `.github/semgrep/uv.lock` (hash-locked; no package of its own), so its many dependencies stay out of the backend. The gate runs it with `uv run --locked --project .github/semgrep semgrep scan --config <rules>/python --config <rules>/javascript --config <rules>/typescript --metrics=off --json backend/src backend/tests backend/tools frontend` from the repository root (`--project`, not `--directory`, so the paths stay relative to the root). `--metrics=off`: no telemetry; the gate also sets `SEMGREP_ENABLE_VERSION_CHECK=0`, so Semgrep does not look online for a newer version. The project also has a `.python-version` (3.12), as `backend/` does.
- **Semgrep rules:** the `python/`, `javascript/` and `typescript/` folders of `https://github.com/semgrep/semgrep-rules` at commit `42b26ef1bb1f6335270e25cc27133deb16edd416` (13 Dec 2026), fetched with git by that commit (the SHA is a hash of the content, so results are reproducible). The gate's `fetch-semgrep-rules <folder>` command does the fetch, in CI and in the tests. The rules are never committed: the Semgrep Rules License v1.0 allows them "only for your own internal business purposes" and does not allow distributing them. Moving to a newer commit is done by hand (PLT-012).
- **Semgrep severity:** a result with rule severity `WARNING` or `ERROR` blocks (and `MEDIUM`, `HIGH` or `CRITICAL`, Semgrep's newer names); `INFO` (and `LOW`) is printed and does not block. Any other severity, including one Semgrep may add later, blocks (fail closed); severities are compared without regard to case. `WARNING` blocks because in the pinned rules `eval-detected`, `exec-detected` and `pickle` are `WARNING`, and Bandit does not block them. Any entry in Semgrep's `errors` list (a rule or file it could not process) fails. A Semgrep id is the rule's own `id` (the last part of the reported rule name), for example `subprocess-shell-true`. Paths are compared with `/` separators (Semgrep and Bandit print `\` on Windows).
- **Frontend:** `frontend/node_modules/`, `frontend/.next/` and `frontend/coverage/` are git-ignored, and Semgrep skips git-ignored files inside a git repository, so it scans only the frontend's own files. On 22 Dec 2026 the JavaScript and TypeScript rules reported one `INFO` result on a minimal start page (`jsx-not-internationalized`), which does not block.
- **Rule path patterns:** the `wcmatch` exceptions (PLT-013, both advisories) rely on every `paths` include and exclude pattern in the pinned rules (all three folders) having at most one `*`; on 22 Dec 2026 the `javascript/` rules have 11 rules with patterns, each with one `*`, and `typescript/` none. A network test (`test_plt_014_pinned_rules_path_patterns_have_at_most_one_star`) fetches the rules at the pinned commit and fails if any pattern in the three folders has more than one, or if there are no patterns at all; so moving to a new rules commit cannot leave those exceptions' reasons silently untrue.
- **Bandit stays at high only:** Semgrep blocks `eval`, `exec` and `pickle`; Bandit's medium findings are noisy for this code (for example `/tmp` in tests, and later `0.0.0.0` bind addresses).
- **`.semgrepignore`** at the repository root holds only a comment saying why it exists: without it Semgrep uses its built-in ignore list, which skips every folder named `tests/`, so `backend/tests` would not be scanned (on 21 Dec 2026 Semgrep scanned only `backend/src` without it). Semgrep applies that built-in list only inside a git repository (checked 22 Dec 2026: a plain folder's `tests/` is scanned, a git repository's is not), and CI's checkout is one. An empty file replaces that list; it excludes nothing.
- **Existing code fixed for Semgrep, not excepted:** tests run `uv` and other programs by literal names, not by a looked-up path; two strings written side by side in a list are joined with `+`; the gitleaks helper downloads with a literal URL for each platform. The tests that import every layer package (PLT-002) and every port module (PLT-003) import them with literal `import` statements; a test lists the `.py` files in each folder (without importing them) and checks the literal list matches it exactly, so a new module cannot be missed.
- **Windows:** Semgrep 1.189.0 runs natively on Windows (checked 21 Dec 2026 on Windows 10: 24 backend files scanned, no errors; on a probe file it reported `subprocess-shell-true` and `eval-detected`), so the PLT-014 tests run locally as well as in CI; none is CI-only.
- **Job `sast`** (id and name `sast`) on `ubuntu-latest`, `timeout-minutes: 30` (PLT-009), under the workflow's `permissions: contents: read` (no job-level permissions), actions pinned as in PLT-009: check out; install uv 0.13.15 (as in `backend`); cache the uv cache keyed on `backend/uv.lock` and `.github/semgrep/uv.lock`; `uv sync --locked` in `backend/`; `uv sync --locked --project ../.github/semgrep` (the job's steps run in `backend/`); fetch the rules into `$RUNNER_TEMP/semgrep-rules` (`uv run python tools/security_gate.py fetch-semgrep-rules ...`); gate `bandit`; gate `semgrep --rules $RUNNER_TEMP/semgrep-rules`.
- **Checked by:** PLT-014 tests (temporary copies): a file with `subprocess.call(cmd, shell=True)` fails the `bandit` gate with `B602` and the `semgrep` gate with `subprocess-shell-true` (`ERROR`); a file with `eval(text)` fails the `semgrep` gate with `eval-detected` (`WARNING`); the same file in `backend/tests` of a temporary git repository is not reported without `.semgrepignore` and fails the gate with the repository's `.semgrepignore`, so `backend/tests` is shown to be scanned; an `INFO` result alone passes; an unknown severity blocks; lower-case `info` and `low` do not block; the call that runs Semgrep gets `SEMGREP_ENABLE_VERSION_CHECK=0` and not the caller's `VIRTUAL_ENV`; with a matching exception, each passes; both gates pass on the current tree (with the one SAST exception of PLT-013); `.semgrepignore` holds only comment lines; every path pattern in the pinned rules has at most one `*` (a rule file with `*_*.py` in a temporary folder is detected, and an `include` or `exclude` that is not a list of strings fails); the `sast` job, the Semgrep project (`semgrep==1.189.0`, Python 3.12, a `.python-version` equal to the backend's, lock in step) and the rules commit match the above. Frontend: in a temporary root, `eval(text)` in `frontend/app/probe.ts` fails the gate with `eval-detected` (`javascript/` rules) and `a ? 1 : 1` with `useless-ternary` (`typescript/` rules); in a temporary git repository with the repository's `.gitignore`, the same `eval` in `frontend/node_modules/`, `frontend/.next/` and `frontend/coverage/` is not reported while the one in `frontend/app/` is; a missing rules folder (any of the three) fails the gate.
### Scenario: known-bad pattern
- GIVEN code in `backend/` that calls a subprocess with `shell=True`, or frontend code with a blocking Semgrep finding
- WHEN the `sast` job runs
- THEN it fails, naming `B602` and `subprocess-shell-true` with file and line

## PLT-015 Dependency vulnerability scans
CI SHALL scan the locked dependencies of the backend and of the Semgrep project with pip-audit and OSV-Scanner, and the frontend's with OSV-Scanner, and the build SHALL fail on any known vulnerability not covered by an exception (SEC-61, SEC-62, ADR-0017).
- **Every vulnerability blocks:** pip-audit reports no severity, and an advisory without a score cannot be shown to be below high, so every reported vulnerability counts as blocking, from both scanners (stricter than SEC-62's critical and high). False positives are handled by exceptions (PLT-013).
- **pip-audit** is a backend development dependency pinned to one exact version (`pip-audit==2.10.1`, Apache-2.0). For each locked project, `backend` and `.github/semgrep`, from the repository root: `uv export --locked --all-groups --no-emit-project --format requirements-txt --project <project> -o <temp file>`; then, in `backend/`, `uv run --locked --project <backend> pip-audit -r <temp file> --require-hashes --disable-pip --strict -f json` for each file, the two results read as one: it audits exactly the hash-locked sets in the two `uv.lock` files and installs nothing. A project whose export fails (for example a missing lock) fails the gate.
- **OSV-Scanner** v2.7.1 (Apache-2.0), the official release binary, verified like gitleaks (PLT-010): its upstream checksums file is committed as `.github/osv-scanner/osv-scanner_SHA256SUMS`, and the binary is used only if its SHA-256 matches that file. Command: `osv-scanner scan source --lockfile backend/uv.lock --lockfile .github/semgrep/uv.lock --lockfile frontend/package-lock.json --format json` (pip-audit reads Python packages only, so the npm lock is OSV-Scanner's), run by the gate through `backend/tools/verified_binary.py` (PLT-013). The helper `backend/tools/osv_release.py` (moved from `backend/tests/` so `make security` can use it, PLT-019) downloads the release as the gitleaks helper does (literal URL for each platform, the 120-second socket timeout first, checksum first).
- Both scanners query online advisory databases (PyPI's and osv.dev), so the scans and their tests need network access. `frontend/package-lock.json` (FE-003) is scanned too. Both `backend/uv.lock` and `.github/semgrep/uv.lock` are scanned: Semgrep runs in CI on every pull request, so its dependencies' advisories are shown, not hidden (changed 22 Dec 2026; earlier only the backend lock was scanned). Its findings are handled like the backend's: fixed by an update (Dependabot, PLT-012) or excepted after a check (PLT-013).
- **Job `dependency-scan`** (id and name `dependency-scan`) on `ubuntu-latest`, `timeout-minutes: 30` (PLT-009), under the workflow's `permissions: contents: read` (no job-level permissions), actions pinned as in PLT-009: check out; install uv 0.13.15; cache the uv cache keyed on `backend/uv.lock` and `.github/semgrep/uv.lock` (the gate exports both projects); `uv sync --locked` in `backend/`; download OSV-Scanner and check its checksum (one `bash` step with `set -euo pipefail`, `curl --proto '=https'`, `sha256sum --check --strict`, as in the `secrets` job); gate `pip-audit`; gate `osv-scanner`.
- **Checked by:** PLT-015 tests (temporary copies): a root whose `backend/uv.lock` pins `jinja2==2.10` and whose `.github/semgrep/uv.lock` pins `requests==2.19.1` (versions with published advisories) fails the `pip-audit` gate and the `osv-scanner` gate, each naming both packages, so both locks are shown to be scanned; with a `frontend/package-lock.json` pinning `lodash` 4.17.15 the `osv-scanner` gate also names `lodash`; a missing `frontend/package-lock.json` fails the `osv-scanner` gate; with exceptions for their advisories, each passes; both gates pass on the two current locks (with the PLT-013 exceptions); pip-audit scans exactly the two `uv.lock` files and OSV-Scanner exactly the three lock files; a missing `.github/semgrep/uv.lock`, next to its `pyproject.toml`, fails the `pip-audit` gate; a tampered OSV-Scanner download is rejected; the helper's download function sets the 120-second socket timeout first; the `dependency-scan` job and the OSV-Scanner pin match the above. The tests check the package name, not specific advisory IDs, because advisory data changes.
### Scenario: known-vulnerable pin
- GIVEN `backend/uv.lock`, `.github/semgrep/uv.lock` or `frontend/package-lock.json` pins a package version with a published advisory
- WHEN the `dependency-scan` job runs
- THEN it fails, naming the package, version and advisory ID

## PLT-016 Local secrets from Compose secret files
Secrets SHALL reach the containers only as Compose secret files, generated on the developer's machine and never committed, never put in environment variables and never built into images (SEC-28, ADR-0018; F1e-4c).
- **Folder:** `secrets/` at the repository root, git-ignored as a whole (`/secrets/` in `.gitignore`). It holds one file per secret, named after it, and nothing is committed there.
- **Which secrets:** `config/defaults/secrets.yaml` lists them (`secrets:`, a list of names). Today it lists four: `app_secret_key` (F2 decides what it signs), `db_admin_password`, `db_migration_password` and `db_runtime_password` (DB-001). Each service gets only the secrets it uses: `api` gets `app_secret_key` and `db_runtime_password`; `migrate` gets `db_migration_password`; `db` gets the three database passwords. Names are lower-case letters, digits and `_`.
- **Generator:** `make secrets` runs `uv run --directory backend python tools/stack.py secrets`. For each listed name with no file yet it writes `secrets/<name>` holding `secrets.token_urlsafe(48)` (Python's `secrets` module, 64 characters) and a newline. It never overwrites an existing file, never prints a value (it prints only `created: <name>` or `kept: <name>`), and on POSIX makes the folder `secrets/` accessible by its owner only (`0700`) and each file readable by all (`0644`): the folder protects the secrets on the host, and the container's non-root user (PLT-018) can read the file Compose bind-mounts at `/run/secrets/<name>` (product owner decision, 22 Dec 2026). To replace a secret, delete its file and run `make secrets` again.
- **Compose:** each secret is a top-level `secrets:` entry with `file: ../secrets/<name>`; a service that needs it lists it under its own `secrets:` and reads `/run/secrets/<name>`. A service's `environment` holds only names from the allow-list `APP_ENV`, `CVA_SECRETS_DIR`, `CVA_REQUIRED_SECRETS`, `HTTPS_PROXY` and `NO_PROXY` (PLT-021), `NEXT_TELEMETRY_DISABLED`, `HOSTNAME`, `PORT`, `CVA_DATABASE_URL` (no password in it), `CVA_DATABASE_PASSWORD_SECRET` (the secret's name), `POSTGRES_DB` and `POSTGRES_PASSWORD_FILE` (a path), none of them secret. `CVA_REQUIRED_SECRETS` holds the names (never values) of the secrets that service mounts, comma-separated, because `config/defaults/secrets.yaml` is not in the backend image (D-23).
- **Code:** the backend reads secrets only as files from the directory in `CVA_SECRETS_DIR` (`/run/secrets` in Compose), never from other environment variables, and never logs their values.
- **Images:** each image's build context has a `.dockerignore` that leaves out `.env*`, `secrets/`, `.git/`, `node_modules/`, `.next/`, `.venv/`, `coverage/` and caches; the context folders (`backend/`, `frontend/`, `deploy/egress-proxy/`, `deploy/proxy/`, `deploy/db/`) do not contain `secrets/` anyway.
- **Scans:** gitleaks already scans every commit and the history (PLT-008, PLT-010). The rendered Compose file (`docker compose config`) is checked for secret values outside `secrets:`. Every built image is scanned for secrets with Trivy (PLT-020); any secret finding blocks.
- **Checked by:** PLT-016 tests: the generator creates each listed file with a 64-character random value, two runs keep the first values, two names get different values, nothing is printed but the names, and on POSIX (CI) the folder is `0700` and each file `0644`; `git check-ignore` ignores `secrets/<name>`; `config/defaults/secrets.yaml` is valid and lists exactly the four names above, and each service mounts exactly its own; the rendered Compose file declares every listed secret as a file under `secrets/`, gives each service only allow-listed environment names, and holds no generated secret value; each of the five `.dockerignore` files is exactly as above; Trivy finds a planted fake secret in a probe image built in a temporary folder (the value is built when the test runs) and none in the real images.
### Scenario: secrets generated
- GIVEN a clean checkout
- WHEN a developer runs `make secrets`
- THEN `secrets/app_secret_key` holds a new random value, it is git-ignored, and nothing secret is printed
### Scenario: secret in an image
- GIVEN an image that contains a secret
- WHEN the image scan runs
- THEN it fails, naming the file in the image

## PLT-017 Backend API health and environment check
The backend SHALL serve unauthenticated `GET /healthz` and `GET /readyz` with no data, and SHALL refuse to start unless `APP_ENV` names a known environment and every demo-only feature it enables is allowed there (NFR-10, OPS-1, SEC-88, §4.1, §15; F1e-1).
- **Runtime dependencies** (the first, PLT-001): `fastapi==0.168.1` (MIT) and `uvicorn==0.57.0` (BSD-3-Clause), each released 14 Dec 2026, at least 7 days old; development: `httpx2==2.18.1` (BSD-3-Clause, released 7 Dec 2026, for FastAPI's test client; Starlette's test client warns when it gets `httpx` instead, CHG-JG-024). `prometheus-client` is PLT-029. Locked in `backend/uv.lock`.
- **App:** `cva.interfaces.http.app.create_app()` builds the FastAPI app; `python -m cva.interfaces.http` runs the startup check and then uvicorn on `0.0.0.0:8000` (inside the container only; host ports are PLT-018). FastAPI's documentation routes are off (`docs_url`, `redoc_url`, `openapi_url` all `None`).
- **Routes**, exactly:
  - `GET /healthz`: `200` with `{"status": "ok"}` while the process is up (liveness).
  - `GET /readyz`: `200` with `{"status": "ready"}` when every secret named in `CVA_REQUIRED_SECRETS` (PLT-016) is a non-empty file in `CVA_SECRETS_DIR` and the database answers a query as `cva_runtime` (DB-002); otherwise `503` with `{"status": "not ready"}`, naming no secret and no cause. Later dependencies (queue) join this check when they exist.
  - `GET /metrics`: PLT-029.
  - `/healthz` and `/readyz` are "Anyone (no data)" and `/metrics` is "Internal network only" in §4.1. Their bodies are not RFC 9457 problems; other errors are (PLT-027). A route table in `cva.interfaces.http` declares each route's permission; a test checks that every route of the app is in the table. The full authorization matrix test (SEC-16 to SEC-19) comes with F3.
- **Environment (OPS-1):** `APP_ENV` is one of `dev`, `test`, `demo`, `production`. It is configuration, not a secret, and Compose sets it (PLT-018: `dev`).
- **Startup check (SEC-88):** the pure function `cva.application.environment.check_startup(app_env, demo_features)` returns the environment or raises `StartupRefused`: when `app_env` is missing or not one of the four, or when any demo-only feature in `demo_features` is enabled and `app_env` is not `demo`. Demo-only features (for example the demo seed users, §4) register in `cva.application.environment.DEMO_ONLY_FEATURES` when they are built; today it is empty, and the check is tested with probe features. `python -m cva.interfaces.http` also refuses to start when `CVA_SECRETS_DIR` or `CVA_REQUIRED_SECRETS` is unset or empty (D-23), naming only the settings that are missing. On refusal the process writes one JSON line naming the reason (never a secret; PLT-025) and exits with code 1 before serving.
- **Checked by:** PLT-017 tests (FastAPI test client, in the test process): `/healthz` returns exactly the body above; `/readyz` returns 200 with the secret files and a working database, and 503 without a secret file, with an empty one or without the database, and its body names no secret; the app has exactly these three routes (plus none for documentation) and each is in the route table; `check_startup` accepts the four environments, refuses a missing, empty or unknown value, refuses an enabled probe demo feature outside `demo` and accepts it in `demo`; `DEMO_ONLY_FEATURES` is empty; `python -m cva.interfaces.http` with `APP_ENV=staging`, or without `CVA_SECRETS_DIR`, `CVA_REQUIRED_SECRETS`, `CVA_DATABASE_URL` or `CVA_DATABASE_PASSWORD_SECRET`, exits 1 without serving.
### Scenario: demo feature outside demo
- GIVEN `APP_ENV=production` and a demo-only feature switched on
- WHEN the API starts
- THEN it refuses to start and says which feature and environment

## PLT-018 One-command stack (`make up`)
`make up` SHALL build the images and start, with Docker Compose, every component that exists today, and wait until each one is healthy (§8.3, §22, NFR-10, ADR-0018; F1e-1).
- **Compose file:** `deploy/compose.yaml`, project name `cva`. Services today, exactly:
  - `api`: the backend image (`backend/Dockerfile`), command `python -m cva.interfaces.http`, `APP_ENV: ${APP_ENV:-dev}` (the environment, `dev` unless the shell sets `APP_ENV`), `CVA_SECRETS_DIR: /run/secrets`, `HTTPS_PROXY: http://egress-proxy:3128` and `NO_PROXY: localhost,127.0.0.1,api,web,egress-proxy,proxy,db,migrate` (PLT-021), `CVA_REQUIRED_SECRETS: app_secret_key,db_runtime_password` (equal to the secrets `api` mounts, checked by a test), those two secrets, `CVA_DATABASE_URL: postgresql+psycopg://cva_runtime@db:5432/cva?connect_timeout=3`, `CVA_DATABASE_PASSWORD_SECRET: db_runtime_password`, started only after `migrate` succeeds, health check `GET /healthz` from inside the container (Python's `urllib`).
  - `web`: the frontend image (`frontend/Dockerfile`), Next.js standalone server on port 3000, `NEXT_TELEMETRY_DISABLED: "1"`, health check `GET /` from inside the container (Node's `fetch`).
  - `egress-proxy` (PLT-021) and `proxy` (PLT-023).
  - `db` (DB-001): PostgreSQL 16, volume `db_data`, health check `pg_isready`.
  - `migrate` (DB-003): the backend image, `alembic upgrade head` as `cva_migration`, started when `db` is healthy; it runs once and exits.
  - Nothing else yet: `queue`, `objectstore`, `worker`, `scheduler`, `sim-external` and `av` come with the features that use them.
- **Networks** (§8.3, PLT-021): `internal` (`internal: true`: no route out, no published ports) joins every service; `outbound` joins only `egress-proxy`; `edge` joins only `proxy`.
- **Host ports:** only `proxy` publishes one, `127.0.0.1:8080` (PLT-023). `api` and `web` publish none, in every environment (SEC-29).
- **Images** (one per deployable, ADR-0018), base images pinned by digest:
  - backend: build and run on `python:3.12.16-slim-trixie@sha256:d348349087e79cfc52b4a3eda389c62ff9cee8f71f01cafb9e0f4e3e7eb70c14` (PSF and Debian licences); uv copied from `ghcr.io/astral-sh/uv:0.13.15@sha256:9e1afff0fa28872489c48436636abdb8b81f1a7cb4ad2052e73cb28b834f0027` (MIT/Apache-2.0) in the build stage only; `uv sync --locked --no-dev` (hash-locked, SEC-60); runs as user `10001`.
  - frontend: build on `node:26.15.0-trixie-slim@sha256:d1bc497dd8ceb2b022365a924f667bca16d1cfe64079911ede70f426a8346818` with `npm ci` and `next build` (`output: "standalone"` in `next.config.ts`); run on `gcr.io/distroless/cc-debian13:nonroot@sha256:147226966a55b5d45e282d5c504872f2b0abcc2ef2a3a7eba44f8e175f872bdd` (Apache-2.0) with the same Node.js 26.15.0 binary copied from the build stage, as user `65532`. Distroless has no shell or package manager; on 22 Dec 2026 Trivy found 1 high finding in it (libc6, no fix yet) against 80 in the `node` slim image.
  - Every `FROM` line names a tag and a digest; Dependabot's `docker` ecosystem proposes new digests (PLT-012), with the 7-day cooldown. A base image's digest may be younger than 7 days when it is chosen by hand: base-image rebuilds carry the distribution's security fixes and are treated like security updates (product owner decision, 22 Dec 2026; `python:3.12.16-slim-trixie` was rebuilt on 19 Dec).
- **`make up`:** `docker compose -f deploy/compose.yaml up --build --wait --wait-timeout 300`, after checking that every secret file exists (otherwise it stops and says to run `make secrets`); then it prints the app's address, read from `docker compose port proxy 8080` (never written into the Makefile): `CVA is up: http://127.0.0.1:8080/`. `make down` stops the stack: `docker compose -f deploy/compose.yaml down`.
- **Runtime:** Docker only, with Compose v2 (product owner decision, 22 Dec 2026): Docker Desktop on developer laptops and for demos from them (within its licence; on Windows with WSL 2), Docker Engine on Linux for an installation inside the bank (free, no licence limits), and Docker Engine on CI's Ubuntu runners. Rancher Desktop is not used (ADR-0018).
- **Container tests** carry the pytest marker `container`: they need a running Docker engine. A test that uses a container fixture without the marker is refused at collection, as for `network` (PLT-011). CI always runs them (the `backend` job's `uv run pytest`, which PLT-011's test proves deselects nothing); locally, `uv run pytest -m "not container"` leaves them out when no engine runs.
- **Checked by:** PLT-018 tests: the rendered Compose file has exactly the services, images, commands, networks, ports, secrets and health checks above; every `FROM` is pinned by digest; and a smoke test (container marker) in a temporary copy with generated secrets runs `make up`, then gets `200` and the PLT-017 bodies from `/healthz` and `/readyz` inside the `api` container (`docker compose exec`) and the start page heading from `http://127.0.0.1:8080/` through `proxy`, checks every container runs as non-root, and runs `make down`; with `APP_ENV` changed to `staging` the `api` container exits with code 1.
### Scenario: one command
- GIVEN a machine with a running Docker engine and `make secrets` done
- WHEN a developer runs `make up`
- THEN `migrate` succeeds, `db`, `api`, `web`, `egress-proxy` and `proxy` start and are healthy, `/healthz` and `/readyz` answer inside `api`, and the start page answers through `proxy`

## PLT-019 Makefile commands
A root `Makefile` SHALL provide the §22 commands; each command that has nothing to run yet SHALL say so and fail (§22, ADR-0018; F1e-3).
- Targets, all `.PHONY`: the §22 commands `up`, `ingest`, `snapshot`, `reset`, `check`, `golden`, `security`, `e2e`, `record`, `quality`, and two helpers, `secrets` (PLT-016) and `down` (PLT-018).
- **Working now:**
  - `up`, `down`, `secrets`: as in PLT-016 and PLT-018.
  - `check`: the backend checks of the `backend` CI job (PLT-009 steps 5 to 13) and the frontend checks of the `frontend` job (FE-008 steps 3 to 8), stopping at the first failure.
  - `security`: every security gate on the working tree: `bandit`, `semgrep` (rules fetched at the pinned commit into a temporary folder outside the project, deleted after every run, so the rules are never kept in the project, as their licence requires), `pip-audit`, `osv-scanner` and `trivy` on the built images, with the OSV-Scanner and Trivy release binaries downloaded into `.cache/bin` and used only when their SHA-256 matches the committed checksums (PLT-015, PLT-020), and Trivy's database cached in `.cache/trivy`. `.cache/` is git-ignored. Running `make security` leaves no scanner configuration in the tree, so `make check` afterwards is unaffected (PLT-013).
- **Not built yet** (`ingest`, `snapshot`, `reset`, `golden`, `e2e`, `record`, `quality`): each prints `make <target>: not built yet (<where it is planned>)` and exits with code 2, so `make check && make golden` can never look green by accident. The message names the build-order item: `ingest` A1, `snapshot` and `reset` the snapshot/reset item of §8.4, `golden` the golden-set item, `e2e` the §20 storyline tests, `record` the LLM replay item (ADR-0009), `quality` the ADR-0017 quality report.
- Recipes call `docker`, `uv` and `npm` directly, with no shell-specific syntax, so they behave the same under GNU Make on Windows and Linux.
- **Windows:** GNU Make 4.4.1, installed with `winget install ezwinports.make` (GPL-3.0; a build tool, not shipped).
- **Checked by:** PLT-019 tests: `make -n <target>` lists exactly the commands above for each working target; each not-built target prints its message and exits 2; the target list is exactly the twelve above; `security` (with the scanners replaced by stubs) passes the Semgrep rules from a temporary folder outside the project, which is gone after the run, and leaves only `.cache/bin` behind; the full runs of `up`, `down` and `secrets` are in the PLT-016 and PLT-018 tests, and `check` and `security` run in CI as their own jobs.

## PLT-020 Image scan and SBOM
CI SHALL build every image, scan it with Trivy for vulnerabilities and secrets, fail on any high or critical vulnerability with a fix available or any secret not covered by an exception, and keep a CycloneDX SBOM of each image (SEC-61, SEC-62, SEC-63, ADR-0017).
- **Trivy** v0.77.0 (Apache-2.0, released 1 Dec 2026, so at least 7 days old), only as the official release binary from `https://github.com/aquasecurity/trivy/releases`, verified like OSV-Scanner (PLT-015): its checksums file is committed as `.github/trivy/trivy_0.77.0_checksums.txt` and the binary is run only through `backend/tools/verified_binary.py` when its SHA-256 matches. Never `aquasecurity/trivy-action`, `aquasecurity/setup-trivy` or the Docker Hub `trivy` image: all three were compromised in March 2026 (product owner rule). A new Trivy version must be at least 7 days old, like every other tool.
- **Vulnerability database:** Trivy downloads it at run time from its default OCI repositories, `mirror.gcr.io/aquasec/trivy-db:2` and then `ghcr.io/aquasecurity/trivy-db:2`; the Java database is not used (no Java in the images).
- **Gate:** `security_gate.py trivy --image <ref>` runs `trivy image --scanners vuln,secret --format json --quiet <ref>` (Trivy's database is downloaded at run time; `--cache-dir` under the runner's temporary folder). Blocking: every secret finding; every `HIGH`, `CRITICAL` or unknown-severity (Trivy's `UNKNOWN`, or any severity it adds later) vulnerability that has a fixed version. Not blocking, but printed with its count on every run: those with no fixed version yet, and every `LOW` and `MEDIUM`. SEC-62 states this since CHG-JG-022 (D-22, "block what can be acted on", product owner decision, 22 Dec 2026): a finding with no fix cannot be acted on by updating, so it is shown, not hidden, and it blocks automatically on the first run after a fix is published. The base images had 53 such findings in `python:3.12.16-slim-trixie` on 22 Dec 2026; a slimmer Python base image (Alpine) was tried and not kept, because it had findings with a fix that block (CHG-JG-023). An unknown severity counts as `HIGH`/`CRITICAL` (product owner decision, 22 Dec 2026: 19 unknown-severity findings with no fix were in `cva/api:local` that day). Exceptions work as for the other scanners (PLT-013), with scanner `trivy`, id the CVE or secret rule id, and scope the package name or the file path in the image.
- **Copied by hand, not listed by Trivy:** the `web` image's Node.js binary and Debian's `libatomic.so.1` (Node.js needs it; distroless cc lacks it) are copied from the build stage, so they are in no package database and neither Trivy nor the SBOM lists them. They are tracked by hand: Node.js by its pinned version (FE-002), `libatomic` by coming from the same pinned Debian trixie base (`node:26.15.0-trixie-slim`), so it moves with that image's digest (PLT-012, PLT-018).
- **SBOM:** `trivy image --format cyclonedx --quiet --output <file> <ref>` for each image, where `<file>` is the image reference with every run of characters other than letters, digits, `.` and `-` replaced by `-`, plus `.cdx.json` (`cva-api-local.cdx.json`); the gate checks it is CycloneDX JSON; uploaded as the build artifact `sbom` with `actions/upload-artifact` v7.0.2 (pinned to commit `cf430e030ddbb5b0abf93d22962f4752f3646cd9`).
- **Job `images`** (id and name `images`) on `ubuntu-latest`, `timeout-minutes: 30`, under the workflow's `permissions: contents: read`: check out; install uv 0.13.15; `uv sync --locked` in `backend/`; download Trivy and check its checksum (one `bash` step as in `dependency-scan`); `docker compose -f deploy/compose.yaml build`; gate `trivy` for each image built by the Compose file (`cva/api:local`, `cva/web:local`, `cva/egress-proxy:local`, `cva/proxy:local`, `cva/db:local`); write the SBOMs; upload them.
- **Checked by:** PLT-020 tests: the job is exactly the above; a probe image built in a temporary folder from a pinned base with a known-vulnerable package (fixed version available) and a planted fake secret fails the gate naming both; with exceptions for them it passes; an unfixed `HIGH` alone does not block; an unknown or new severity blocks with a fixed version and does not without one; the real images pass with the PLT-013 exceptions; each SBOM is CycloneDX JSON listing the image's packages.
### Scenario: vulnerable image
- GIVEN an image with a high or critical vulnerability that has a fix, or a secret
- WHEN the `images` job runs
- THEN it fails, naming the finding and the image

## PLT-021 Internal networks and the egress proxy
Every service SHALL sit on a network with no route out; only `egress-proxy` SHALL also reach the outside, and it SHALL forward only to the hosts in the configured allow-list (§8.3, NFR-8, SEC-56, SEC-57, TST-16, ADR-0018; F1e-2).
- **Networks** in `deploy/compose.yaml`: `internal` with `internal: true` (Docker gives it no route out, no DNS for outside names, and no published ports), joined by every service; `outbound`, an ordinary bridge network, joined only by `egress-proxy`; `edge` (PLT-023), joined only by `proxy`, with the bridge option `com.docker.network.bridge.enable_ip_masquerade: "false"`: Docker does no address translation for it, so on Docker Engine for Linux `proxy`'s packets leave with a private source address that gets no reply, while its published port still works. This holds where the network around the host does not route Docker's subnets back: it is proved on CI's runners (PLT-009 step 15); for an installation inside the bank it must be checked there, or a host firewall rule added ([P], D-24).
- **Docker Desktop gap (D-24):** on Docker Desktop (engine 29.6.2, 22 Dec 2026) the masquerade option does not stop `proxy` connecting out (Docker Desktop's own network layer forwards the traffic), and the only setting that does (`internal: true` with `gateway_mode_ipv4: isolated`) also stops the published port. On laptops, `proxy` is therefore held by its configuration alone: nginx has no `resolver`, forwards only to `web:3000` and `api:8000`, and has no volumes and no secrets. The network-level proof runs on Linux in CI (PLT-009 steps 14 to 16).
- **`egress-proxy`:** Squid, run unmodified, from Debian's `squid` package (`squid=6.13-2+deb13u4`, GPL-2.0, a separate service, so our code is not affected) installed by `apt-get` in our own image `deploy/egress-proxy/Dockerfile` on `debian:trixie-20261218-slim@sha256:faa19aad47c2bab02ff384beff2e98af8a452d6a089015a639b502e123d48979` (rebuilt 20 Dec 2026; base-image rebuilds carry security fixes and may be younger than 7 days, PLT-018, product owner decision 22 Dec 2026: the 23 Nov digest had 9 high findings with fixes). The `squid` package was uploaded on 30 Oct 2026. There is no Docker Official Image for Squid (`library/squid` does not exist); Debian's package is built and signed by Debian, and `apt` checks each file's SHA-256 against Debian's signed `Release` file. Trivy scans the image's Debian packages, `squid` included (PLT-020), so a fixable high or critical finding blocks; Dependabot proposes new `debian` digests (PLT-012); a new `squid` version is set by hand (PLT-012), and a superseded pinned version fails the build, so it cannot go stale silently.
- **Configuration:** `deploy/egress-proxy/squid.conf`, copied into the image. It listens on port 3128 on every interface and publishes no host port; only `egress-proxy` is on `outbound`, so of the containers only services on `internal` reach it (on Linux the Docker host itself can also reach it on the `outbound` bridge; the host already has its own way out). It allows only `CONNECT` to port 443 of a host in the allow-list and denies everything else, plain HTTP included. No cache (`cache deny all`), no `Via` or `X-Forwarded-For` headers.
- **Allow-list** (SEC-57): `config/defaults/egress-allow-list.txt`, one host per line, mounted read-only into `egress-proxy` as a Compose config (never built into the image). Today it is exactly `generativelanguage.googleapis.com`, the host of the Gemini API's OpenAI-compatible endpoint `https://generativelanguage.googleapis.com/v1beta/openai/` (Google's documentation, read 22 Dec 2026; ADR-0009).
- **Logs:** every request, allowed or denied, writes one line to standard output (`docker compose logs egress-proxy`): time, client address, method, destination host and port, HTTP status and Squid's result code. Never the URL path or query, headers or bodies (SEC-27): a `CONNECT` tunnel carries TLS that Squid cannot read, and a denied plain-HTTP request is logged by host only.
- **Clients:** `api` gets `HTTPS_PROXY: http://egress-proxy:3128` (ADR-0009: the LLM adapter uses it) and `NO_PROXY: localhost,127.0.0.1,api,web,egress-proxy,proxy,db,migrate`, so calls to itself and to the other services go direct and never through `egress-proxy`. `NO_PROXY` lists every service in the Compose file; a new service is added to it. `web` gets neither: it makes no outbound calls.
- **Checked by:** PLT-021 tests: the rendered Compose file attaches every service to `internal`, only `egress-proxy` to `outbound`, only `proxy` to `edge`, and `internal` has `internal: true`; `squid.conf` holds exactly the rules above; the allow-list file holds exactly `generativelanguage.googleapis.com`; `api`'s `NO_PROXY` is exactly `localhost`, `127.0.0.1` and every service name of the rendered Compose file; and an egress test (TST-16; container and network markers), with the stack up, from inside `api`: a direct connection to an outside address fails and an outside name does not resolve; `CONNECT generativelanguage.googleapis.com:443` through `egress-proxy` gets `200 Connection established`; `CONNECT example.com:443` gets `403`, and the plain-HTTP request `http://example.com/<probe path>?<probe query>` gets `403`; the `egress-proxy` log has a denied line for `example.com`, and neither the probe path nor the probe query appears in it; inside `api`, Python's proxy settings (`urllib.request.getproxies` and `proxy_bypass`) send `localhost`, `127.0.0.1` and each service name direct and `generativelanguage.googleapis.com` through `egress-proxy`; a real request from `api` to `http://web:3000/` with `HTTP_PROXY` also pointing at `egress-proxy` (which would refuse it) gets `200`, so it went direct; and after the test the `egress-proxy` log names no service.
### Scenario: no way out but the allow-list
- GIVEN the stack is up
- WHEN `api` connects out directly, or through `egress-proxy` to a host not in the allow-list
- THEN the connection fails or is refused, and the denied attempt is logged without its path or query
### Scenario: the LLM host is allowed
- GIVEN the allow-list holds `generativelanguage.googleapis.com`
- WHEN `api` opens a tunnel to it through `egress-proxy`
- THEN the tunnel is established

## PLT-022 Container hardening
Every container SHALL run hardened: non-root, read-only root filesystem, all capabilities dropped, no privilege escalation, never privileged, with CPU, memory and process limits and a health check (SEC-64, ADR-0018; F1e-4a).
- **Every service** in `deploy/compose.yaml`: `read_only: true`; `cap_drop: [ALL]` and no `cap_add`; `security_opt: ["no-new-privileges:true"]`; `privileged` never set; `cpus`, `mem_limit` and `pids_limit` set; a `healthcheck`; a numeric non-root `user` in the image (`api` 10001, `web` 65532, `egress-proxy` 13 (Debian's `proxy` user), `proxy` 33 (Debian's `www-data` user), `db` 999 (the image's `postgres` user), `migrate` 10001). The one-off `migrate` has no health check: it must exit with code 0.
- **Health checks** of the two Debian images use `bash`'s `/dev/tcp` (the images have no HTTP client): `egress-proxy` checks that port 3128 accepts a connection (Squid does not log it); `proxy` sends `GET / HTTP/1.0` to `127.0.0.1:8080` and needs a `2xx` or `3xx` status line.
- **Writable paths** only as `tmpfs`, where the program needs them: `api` `/tmp`; `web` `/tmp` and `/app/.next/cache`; `egress-proxy` `/var/spool/squid`, `/var/log/squid`, `/run` and `/tmp`; `proxy` `/tmp` (nginx's pid file and temporary files; its log goes to standard error); `db` `/var/run/postgresql` and `/tmp`, plus its data volume `db_data`; `migrate` `/tmp`.
- **Limits** (a starting size for the demo laptop, to be measured, not a requirement of CVA-SPEC.md): `api` and `web` 1 CPU, 512 MiB, 256 processes; `egress-proxy`, `proxy` and `migrate` 0.5 CPU, 256 MiB, 128 processes; `db` 1 CPU, 1 GiB, 256 processes.
- **Checked by:** PLT-022 tests: the rendered Compose file sets every item above for every service; and with the stack up (container marker), `docker inspect` of each running container shows `ReadonlyRootfs` true, `CapDrop` `["ALL"]`, `CapAdd` empty, `no-new-privileges:true` in `SecurityOpt`, `Privileged` false, `NanoCpus`, `Memory` and `PidsLimit` above zero, a non-root numeric `User`, and health `healthy`; and writing to `/` fails inside `api`.

## PLT-023 Host ports and the `proxy`
Only `proxy` SHALL publish a host port, in every environment; `api`, `web` and `egress-proxy` SHALL publish none (§8.3, SEC-29, SEC-53, ADR-0018; F1e-4b).
- **Why now:** a container whose only network is `internal: true` cannot publish a port (checked on Docker 29.6.2, 22 Dec 2026), so once PLT-021 puts `api` and `web` on `internal`, the browser can reach the app only through `proxy`.
- **`proxy`:** nginx from Debian's signed `nginx` package (`nginx=1.26.3-3+deb13u12`, first published 2 Dec 2026, BSD-2-Clause), installed by `apt-get` in our own image `deploy/proxy/Dockerfile` on the same pinned `debian:trixie-20261218-slim` base as `egress-proxy` (PLT-021), with our `deploy/proxy/nginx.conf` copied in; it starts with `nginx -e stderr -g "daemon off;"`. Chosen over the Docker Official Image `nginx:1.30.9-alpine-slim` (product owner decision, 22 Dec 2026): that image had 9 high findings with a fix (BusyBox) whose fixed package was under 7 days old. It listens on 8080 as Debian's `www-data` user (33) and forwards `/` to `web:3000` and `/api/v1/` to `api:8000` (the single origin of §8.3, SEC-53); every other route and the API's own probes are not exposed. `server_tokens off`; no `resolver` (it cannot look up any other host); no access log, and the error log at level `crit` only (lower levels name the request path and query in their lines; request paths and queries are never logged). Errors go to standard error. Its configuration is built into the image: `proxy` has no volumes and no secrets. TLS with HSTS (SEC-26), the security headers (SEC-52) and rate limits (SEC-55) are F2; until then `proxy` serves plain HTTP on the loopback address only.
- **Ports:** `proxy` publishes `127.0.0.1:8080` → `8080`, in every environment; nothing else publishes a port.
- **Checked by:** PLT-023 tests: for each `APP_ENV` value (`dev`, `test`, `demo`, `production`), the rendered Compose file publishes exactly one port, `127.0.0.1:8080` on `proxy`; `nginx.conf` is exactly the committed file, has no `resolver`, and its only `proxy_pass` targets are `http://web:3000` and `http://api:8000`; the rendered Compose file gives `proxy` no volumes and no secrets; with the stack up (container marker), `http://127.0.0.1:8080/` returns the start page and nothing answers on host ports 8000 and 3000; and no host address on port 3000 or 8000 (`127.0.0.1:` or `localhost:` followed by `3000` or `8000`) appears in `README.md`, the `Makefile`, `docs/` (except `docs/changes/` and `docs/plan/estimates.csv`: history is not edited), `specs/` or `backend/tests/`. The containers' own listening ports (`api` 8000, `web` 3000) stay: `proxy` forwards to them and their health checks call them inside the container.
### Scenario: only the proxy is reachable
- GIVEN the stack is up in any environment
- WHEN a browser on the machine opens `http://127.0.0.1:8080/`
- THEN the start page loads through `proxy`, and `api` and `web` cannot be reached directly from the host

## PLT-024 Clock in UTC
The `Clock` port SHALL give the current time as a timezone-aware UTC `datetime`, and a time without a time zone SHALL be refused (SEC-46; F2b-1).
- **Port:** `Clock.now() -> datetime`.
- **Rule:** `cva.domain.time.as_utc(value)` returns `value` converted to UTC, and raises `NaiveTime` (a `ValueError`) when `value` has no time zone.
- **Adapters** in `cva.adapters.clock`: `SystemClock`, whose `now()` is `datetime.now(UTC)`; and `FixedClock(at)` for tests, which passes `at` through `as_utc` and always returns it.
- `cva.interfaces.platform.wiring.system_clock()` gives the app its `SystemClock`.
- The NTP requirement of SEC-46 goes in the runbook (Step 12).
- **Checked by:** PLT-024 tests: `SystemClock().now()` has a UTC offset of zero and `tzinfo` `UTC`; `FixedClock` returns its time converted to UTC for offsets `+00:00`, `+03:00` and `-05:00`; `FixedClock` and `as_utc` raise `NaiveTime` for a naive time.
### Scenario: naive time
- GIVEN a `datetime` without a time zone
- WHEN `as_utc` or `FixedClock` gets it
- THEN it raises `NaiveTime`

## PLT-025 Structured JSON logs
The API SHALL write its logs as one JSON object per line on standard output, with the `request_id` of the request being handled, and SHALL never write passwords, tokens, secrets, report text, quotes, borrower refs or personal data in them (NFR-9, SEC-27, coding-standards §4, stack.md, ADR-0019; F2b-2a).
- **Setup:** `cva.interfaces.platform.logs.configure(clock)` uses the standard library's `logging` (no new library): one handler on the root logger, writing to standard output through `JsonFormatter`. The `cva` and `uvicorn` loggers log at `INFO` and above; loggers outside `cva` and `uvicorn` log at `WARNING` and above, enforced by a level filter on the handler, so a library logger that sets a lower level of its own is still held at `WARNING`. uvicorn runs with `log_config=None` and `access_log=False`, so its own messages use the same handler and its plain-text access log is off.
- **Fields:** each line has exactly `time` (from the `Clock`, ISO 8601 in UTC), `level`, `logger`, `event` (the message) and `request_id` (`null` outside a request), plus only these, when the code gives them: `method`, `route`, `status`, `duration_ms`, `error_type`, `error_at`, `reason` (the startup refusal's reason, below), and the audit fields of PLT-026. Any other field given to a log call is dropped.
- **Fixed events:** in `cva` code, `event` is a fixed text, given as a literal string with no further arguments; values go only in the allowed fields.
- **`method`** is one of `GET`, `HEAD`, `POST`, `PUT`, `PATCH`, `DELETE`, `OPTIONS`; any other value is written as `OTHER`, in logs and in metrics (PLT-029).
- **Exceptions:** a line never holds an exception's message, its traceback, source text or variable values. An unhandled error gives only `error_type` (the exception's class name) and `error_at` (the module and line number where the exception was raised, for example `cva.interfaces.http.app:42`).
- **`request_id`:** a new UUID4 for each request, made by the API's request middleware (never taken from the request) and kept in a context variable while the request is handled. A log call cannot replace it; outside a request, an audit event's own `request_id` is written (PLT-026).
- **One `request` line per request**, with `method`, `route` (the matched route's path template, for example `/readyz`; `null` when no route matched; never the raw path or the query string), `status` and `duration_ms`.
- **Startup:** the startup refusal in `python -m cva.interfaces.http` (PLT-017) is written as a JSON line too: `event` `startup_refused`, with the reason in `reason` (never a secret).
- **Checked by:** PLT-025 tests: every line is JSON with only the allowed keys; the lines of one request share its `request_id`, which is a UUID4, two requests have different ones, and a log call cannot replace it; a token planted in the query string, a header, a cookie, the body (also a body that is validated and refused) and the HTTP method appears in no line, and the planted method is written as `OTHER`; an exception whose message holds a planted token logs only `error_type` and `error_at`, and `error_at` is the module and line of the `raise`; a log line from a library logger below `WARNING` is not written; every logging call in `backend/src/cva` has a literal message and no further arguments (an AST check); `python -m cva.interfaces.http` runs uvicorn with `log_config=None` and `access_log=False`; each startup refusal is one JSON line; in the running stack, the `api` container's log lines are JSON (container test).
### Scenario: token in a request
- GIVEN a request with a planted token in its query string, headers, cookie, body and HTTP method
- WHEN the API handles it
- THEN no log line contains the token, its `request` line has the route template, not the raw path, and its method is `OTHER`

## PLT-026 Audit events to the JSON logs
The `AuditSink` port SHALL take audit events, and until F4 its only adapter SHALL write them to the JSON logs, with no passwords, tokens or personal data (SEC-22, SEC-27, ADR-0014; product owner, 23 Dec 2026; F2b-2b).
- **Event:** `cva.domain.audit` holds `AuditCategory` (`change`, `security`, `access`; SEC-22) and the frozen `AuditEvent`, with exactly these fields: `category`, `action`, `occurred_at` (passed through `as_utc`), `request_id`, `actor_id` (a UUID, or none), `entity`, `entity_id`, `ip`. They are the `audit_log` columns (§9) that F2 needs. There is no free-form payload, so a password or token has no field to go in; `before` and `after` come with F4, with SEC-47's redaction.
- **Port:** `AuditSink.record(event: AuditEvent) -> None`.
- **Adapter:** `cva.adapters.audit.LogAuditSink` writes one `INFO` line on the `cva.audit` logger with `event` `"audit"` and the event's fields except `ip`, which is personal data (coding-standards §4) and is stored only in `audit_log` from F4.
- **Usernames:** a username typed at login is never written to the JSON logs. A failed login for an existing user is recorded by user id. ADR-0013's recorded usernames come with `audit_log` in F4.
- F4 replaces this adapter, in `cva.interfaces.platform.wiring`, with the hash-chained `audit_log` adapter; the port stays the same.
- **Checked by:** PLT-026 tests: one recorded event gives one JSON line with exactly these fields, and no `ip`; `AuditEvent` has exactly the fields above (none for a username), refuses an unknown field and a naive `occurred_at`.
### Scenario: security event
- GIVEN a `security` event with an actor and an IP address
- WHEN `LogAuditSink` records it
- THEN one JSON line holds its category, action, time, request, actor and entity, and not the IP address

## PLT-027 Errors as RFC 9457 problems
Every error response of the API SHALL be an RFC 9457 problem with `request_id` and no internals (§15, SEC-54, stack.md; F2b-3a).
- **One error mapper,** `cva.interfaces.http.errors`, for HTTP errors (for example `404`, `405`), validation errors (`422`) and any exception the code does not handle (`500`).
- **Body,** with content type `application/problem+json`: `type` `"about:blank"`, `title` (the standard reason phrase of the status, as Python's `http.HTTPStatus` gives it; for example "Unprocessable Entity" for `422`), `status` and `request_id`. A `422` adds `errors`: a list of `{"location": [...], "type": "..."}` from validation, without the input values or messages. A location may name a field the client sent, such as an unknown one.
- **Headers:** the mapper keeps the headers of the HTTP error, for example `Allow` on `405` and `Retry-After` on `429`.
- **`500`:** title "Internal Server Error" and nothing about the cause. This is the one error-mapping layer of ENG-5, not a handler that hides errors: every such error is logged at `ERROR`. The request middleware catches the exception, so no traceback reaches the response or the logs; the `request_failed` log line has `error_type` and `error_at` (the module and line number where the exception was raised), never the message, traceback, source text or variable values (PLT-025).
- `/healthz` and `/readyz` keep their PLT-017 bodies.
- **Checked by:** PLT-027 tests: an unknown path (`404`), a wrong method (`405`, with its `Allow` header), a probe route with a bad body (`422`) and a probe route that raises an exception with a planted message (`500`) each return the body above with the content type, and a `request_id` equal to the request's log line; the planted message is in neither the body nor the logs, and the `request_failed` line has `error_type` and `error_at`.
### Scenario: unhandled error
- GIVEN a route that raises an exception
- WHEN it is called
- THEN the response is `500` with the problem body and `request_id`, and holds no traceback or exception message

## PLT-028 Strict request validation
Every request body SHALL be validated by a strict Pydantic model that refuses unknown fields and does not convert types (SEC-50, stack.md; F2b-3b).
- **Dependency:** `pydantic==2.14.4` (MIT) is a direct runtime dependency, pinned to the version already in `backend/uv.lock`.
- `cva.interfaces.http.schemas.StrictModel` is a Pydantic `BaseModel` with `ConfigDict(strict=True, extra="forbid")`. Every request body model is a subclass of it.
- In strict mode a UUID, date, datetime, `Decimal` or enum sent as a JSON string is refused. The first body that needs one adds a shared field type that accepts only a JSON string in the right format; `StrictModel` itself is never loosened.
- Path and query parameters are validated by the first routes that have them.
- No route has a request body yet; the login routes (F2e-3a) are the first.
- **Checked by:** PLT-028 tests: every route of the app with a request body takes exactly a `StrictModel` subclass, and a plain model, an optional model, a `dict` or a scalar body is detected (on a probe app); `StrictModel`'s configuration is exactly the above; a probe route refuses an unknown field and a string `"1"` for an integer field with `422` (PLT-027), and accepts a valid body.
### Scenario: unknown field
- GIVEN a request body with a field its model does not declare
- WHEN it is sent
- THEN the response is a `422` problem and the route's code does not run

## PLT-029 Metrics
The API SHALL serve `GET /metrics` in the Prometheus text format, reachable only on the internal network (NFR-9, §4.1, §15, ADR-0019; F2b-4).
- **Library:** `prometheus-client==0.27.0` (Apache-2.0 AND BSD-2-Clause, released 15 Dec 2026), a runtime dependency, used only in `cva.interfaces`. Each app has its own registry.
- **Per process:** `/metrics` on `api` shows only the `api` process. How `worker` and `scheduler` expose job, queue, LLM and data-quality metrics is decided with F7, on the internal network only (ADR-0019).
- **Metric now:** `cva_http_request_duration_seconds`, a histogram with labels `method` (as in PLT-025: one of the seven methods, otherwise `OTHER`), `route` (the path template; `unmatched` when no route matched) and `status`, with the library's default buckets. The other NFR-9 metrics come with their features.
- **Route:** `/metrics` is in the route table as "internal network only" (§4.1), with no sign-in (§15). Like the probes it is served at the root path, and `proxy` forwards only `/api/v1/` to `api` (PLT-023), so it cannot be reached through `proxy`.
- **Checked by:** PLT-029 tests: through the test client, `/metrics` returns `200` in the Prometheus text format, and after a request to `/healthz` holds `cva_http_request_duration_seconds` with `route="/healthz"`; a request to an unknown path is counted as `route="unmatched"`, never with its raw path; a request with a planted method is counted as `method="OTHER"`; the buckets are the library's defaults; only `cva.interfaces` imports `prometheus_client`. Container tests: `http://api:8000/metrics` answers from inside the stack, and `http://127.0.0.1:8080/metrics` and `http://127.0.0.1:8080/api/v1/metrics` do not return the metric.
### Scenario: through the proxy
- GIVEN the stack is up
- WHEN `/metrics` is requested through `proxy` at `127.0.0.1:8080`
- THEN the metrics are not returned

## Project documents (ENG-12, ENG-15)
The pull-request template (`.github/pull_request_template.md`) and `REVIEW.md` follow ENG-12, `CHANGELOG.md` follows ENG-15 (Keep a Changelog, SemVer; the `v0.1.0-demo` tag comes at release), and `README.md` holds the setup in at most 10 steps (§19). They are documents, checked in review, not by tests.

## Change log
- CHG-JG-006 2026-12-21: created; PLT-001 backend project, PLT-002 layer packages (F1a-1a)
- CHG-JG-007 2026-12-21: added PLT-003 port interfaces (F1a-1b); PLT-002: no feature-module packages in `ports`, and "no ports" removed now that `cva.ports` holds them
- CHG-JG-008 2026-12-21: added PLT-004 layer import rules (D-21, F1a-2a); PLT-003 now points to D-21 and PLT-004; PLT-001 development dependencies are pytest and import-linter; Source line no longer says the layer check comes later; PLT-002: no Python module directly under `cva` apart from a docstring-only `__init__.py` (closes the gap where a top-level module could import `cva.adapters` unchecked)
- CHG-JG-009 2026-12-21: PLT-004 outside-library rules checked by an AST import check in the tests (F1a-2b), "Checked by" updated and two scenarios added; PLT-003 ports may import `cva.domain` (D-21), the port import check now covers outside libraries only; PLT-002 sentence on modules directly under `cva` moved before "The packages hold no business code yet." (wording unchanged)
- CHG-JG-010 2026-12-21: added PLT-005 lint, format and complexity (ruff; ENG-3, F1b-1); PLT-001 development dependencies now include ruff; Source line adds ENG-3; Related ADRs add ADR-0017; after review: per-file `noqa` forms and other ruff configuration files banned, and formatter suppressions banned (product owner decision)
- CHG-JG-011 2026-12-21: added PLT-006 strict type checking (mypy; ENG-1, F1b-2); PLT-001 development dependencies now include mypy; Source line adds ENG-1; `.pyi` stubs banned in `domain` and `application` (product owner decision after review)
- CHG-JG-012 2026-12-21: added PLT-007 pre-commit hooks (ENG-11, F1c-1); PLT-001 development dependencies now include pre-commit; Source line adds ENG-11; after review: the hooks run only the commands (the pytest checks run in CI), untracked files under `backend/` are checked too, and format and import-rule scenarios added
- CHG-JG-013 2026-12-21: added PLT-008 secret scan before commit (gitleaks; SEC-28, F1c-2); PLT-007 points to PLT-008; Source line adds SEC-28
- CHG-JG-014 2026-12-21: added PLT-009 backend checks in CI (§19, ENG-7, ENG-9, F1f-1a); actionlint through its official pre-commit hook; PLT-007 and PLT-008 name it; Source line adds §19 and ENG-9; "from F1f-1" references now name F1f-1a or F1f-1b
- CHG-JG-015 2026-12-21: added PLT-010 full-history secret scan with the checksum-verified gitleaks release (SEC-28, SEC-61, F1f-1b-1), run with every `GITLEAKS_` environment variable removed; PLT-008 notes that the hook uses the committer's environment and the CI scan is the gate; Source line adds SEC-61
- CHG-JG-016 2026-12-21: PLT-010 adds the CI job `secrets` (F1f-1b-2): pinned checkout with full history, checksum-checked download, only `gitleaks` extracted, run with `env -i`; PLT-009 lists the workflow's three jobs
- CHG-JG-017 2026-12-21: added PLT-011 coverage measured with the overall 80% gate (TST-1, F1f-1g-1); PLT-001 adds pytest-cov; PLT-009's pytest step runs the gate; Source line adds TST-1
- CHG-JG-018 2026-12-21: PLT-011 renamed "Coverage measured and gated" and adds the ≥ 90% gate for `cva.domain` and `cva.application` together (F1f-1g-2), as the backend job's step 11 (PLT-009)
- CHG-JG-019 2026-12-21: added PLT-012 Dependabot for uv (`/backend`) and GitHub Actions, weekly, 7-day cooldown, labels `no-spec-change` and `dependencies` (SEC-60, F1f-1f); Source line adds SEC-60 and ENG-12, ENG-15; project documents section (F1f-2)
- CHG-JG-020 2026-12-21: added PLT-013 scanner exceptions and the security gate (SEC-62), PLT-014 SAST with Bandit and Semgrep CE, PLT-015 dependency scans with pip-audit and OSV-Scanner (SEC-61); PLT-005 and PLT-006 cover `backend/tools`; PLT-009 adds the `sast` and `dependency-scan` jobs and the five required checks; PLT-012 adds `/.github/semgrep` and the Dependabot alerts setting; PLT-001's development dependencies add bandit, pip-audit, pyyaml and types-pyyaml; SAST exception scopes are exact file paths; unknown Semgrep severities block; every CI job has a 30-minute timeout and the download helpers a 120-second socket timeout; PLT-015 also scans `.github/semgrep/uv.lock`, with 30-day exceptions for its six reviewed advisories (mcp, wcmatch) and a PLT-014 guard on rule path patterns (F1f-1c, F1f-1d, F1f-1e)
- CHG-JG-021 2026-12-22: the frontend joins the shared checks (F1d, specs/frontend/spec.md): PLT-007 adds three frontend hooks (product owner decision); PLT-009 adds the `frontend` job and required check, the `setup-node` pin, and a Node.js step in the `backend` job for the PLT-007 tests (later steps renumbered); PLT-012 adds the `npm` entry; PLT-014 runs Semgrep's JavaScript and TypeScript rules over `frontend/`; PLT-015 adds `frontend/package-lock.json` to OSV-Scanner
- CHG-JG-022 2026-12-22: added PLT-016 local secrets (F1e-4c), PLT-017 backend health and environment check and PLT-018 one-command stack (F1e-1), PLT-019 Makefile (F1e-3), PLT-020 image scan and SBOM; PLT-001 runtime dependencies; PLT-009 `images` job, seventh required check, `upload-artifact` pin; PLT-012 `docker` entries; PLT-013 scanner `trivy`
- CHG-US-001 2026-12-22: PLT-006 and PLT-011 add the `completion_gate` tool module (WF-003, specs/workflow/spec.md) to strict typing and coverage
- CHG-JG-023 2026-12-22: added PLT-021 internal networks and the egress proxy (F1e-2), PLT-022 container hardening (F1e-4a), PLT-023 host ports and the `proxy` (F1e-4b); PLT-009 adds backend job steps 14 to 16 (the Linux proof that `proxy` has no way out, D-24); PLT-012 adds Dependabot `ignore` rules, the two `deploy/` image folders and the hand-updated Debian `squid` and `nginx` versions; PLT-016 allows `HTTPS_PROXY` and `NO_PROXY` and covers four `.dockerignore` files; PLT-018 adds the networks, `egress-proxy`, `proxy` and `APP_ENV` from the shell, and moves the smoke test to the proxy; PLT-020 scans four images; references to ADR-0007 now point to ADR-0018 (which supersedes it)
- CHG-US-002 2026-12-23: PLT-013 adds two exceptions for wcmatch CVE-2026-141598 / GHSA-5fhc-4v76-7q52 (15 entries); PLT-014's rule path pattern guard covers both wcmatch advisories
- CHG-US-003 2026-12-23: the database joins the stack (specs/database/spec.md): PLT-001 dependencies; PLT-012 `/deploy/db`; PLT-016 three database secrets, each service gets only its own; PLT-017 `/readyz` checks the database; PLT-018 `db` and `migrate`; PLT-020 `cva/db:local`; PLT-021 `NO_PROXY`; PLT-022 `db`, `migrate` and the one-off exception
- CHG-JG-024 2026-12-23: added PLT-024 Clock in UTC, PLT-025 structured JSON logs, PLT-026 audit events to the JSON logs, PLT-027 RFC 9457 errors, PLT-028 strict request validation, PLT-029 metrics (F2b); PLT-003 `Clock` and `AuditSink` get their methods; PLT-005 `extend-immutable-calls` for `fastapi.Depends`; PLT-006 Pydantic mypy plugin; PLT-001 Pydantic, `httpx2` and `prometheus-client` (ADR-0019); PLT-017 `httpx2`, `/metrics` route (F2a)
