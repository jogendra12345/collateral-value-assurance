# Platform: backend project and layers
Source: CVA-SPEC.md §8.1, §8.2, §19, ENG-1, ENG-3, ENG-4, ENG-7, ENG-9, ENG-11, ENG-12, ENG-15, SEC-28, SEC-60, SEC-61, TST-1; PLT-001 to PLT-012
Related ADRs: ADR-0001 (architecture style), ADR-0002 (backend language and framework), ADR-0007 (deployment and repository layout), ADR-0004 (job queue and scheduler), ADR-0005 (object storage), ADR-0009 (LLM abstraction and replay), ADR-0013 (authentication and sessions), ADR-0014 (audit chain and anchoring), ADR-0015 (encryption and keys), ADR-0016 (antivirus scanner), ADR-0017 (test and security tooling)

## PLT-001 Backend project
The backend SHALL be one Python project in `backend/`, defined by `backend/pyproject.toml`, pinned to Python 3.12, with its dependencies locked in a committed `backend/uv.lock` (ADR-0002, ADR-0007, stack.md).
- `requires-python` allows Python 3.12 only, and `backend/.python-version` names 3.12.
- The package is `cva`, in `backend/src/cva/`; tests live in `backend/tests/`.
- The project has no runtime dependencies yet. The development dependencies are pytest, pytest-cov, import-linter, ruff, mypy and pre-commit (stack.md, ADR-0001, ADR-0017).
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
The `cva` package SHALL contain exactly the five layer packages of CVA-SPEC §8.2: `domain`, `application`, `ports`, `adapters` and `interfaces`. Each one is importable and has a `README.md` that states what the layer contains and which layers it may import (dependencies point inward only, §8.2). Feature modules (M1–M6, ingestion, platform) are packages inside each layer except `ports`, for example `cva/domain/benchmark/`, never directly under `cva`. `cva.ports` holds only the ports (PLT-003). Decided in CHG-JG-006, with the `ports` exception in CHG-JG-007; it follows from the ADR-0007 layout, where the five layers sit directly under `cva`. Apart from `__init__.py`, no Python module sits directly under `cva`, and `cva/__init__.py` holds only a docstring; entry points live in `interfaces` (§8.2). Decided in CHG-JG-008. The packages hold no business code yet.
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
- No methods or attributes yet. Each port gets its methods in the first change that uses it. SEC-46 (UTC timestamps through `Clock`) comes with F2.
### Scenario: normal case
- WHEN the tests import each of the 11 port modules
- THEN each module defines its port as a class that subclasses `typing.Protocol` directly and has a docstring
### Scenario: no implementation
- WHEN a test tries to instantiate a port, or lists its public members
- THEN instantiation raises `TypeError`, and the port has no public members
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
- `cva.interfaces.platform.wiring` is the only module that may import `cva.adapters`. It builds the simulated or production adapters from configuration at startup and passes them to the use cases (DP6). In this change it holds only a docstring.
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
The backend code in `backend/src` and `backend/tests` SHALL pass ruff lint and ruff format, with cyclomatic complexity at most 10 per function (ENG-3, ADR-0017, stack.md).
- ruff is a development dependency pinned to one exact version (`==`), because its lint results and formatting can change between versions. It is configured in `backend/pyproject.toml` with target version Python 3.12.
- Lint rules: `E`, `W` (pycodestyle), `F` (Pyflakes), `I` (import order), `B` (bugbear), `UP` (pyupgrade) and `C90` (mccabe) with `max-complexity = 10`. No other rules for now.
- No rule is ignored, globally or per file, and the code has no `# noqa` comments, including the per-file `# ruff: noqa` and `# flake8: noqa` forms. The code also has no formatter suppressions: `# fmt: off`, `# fmt: on`, `# fmt: skip`, `# yapf: disable` or `# yapf: enable`. ruff is configured only in `backend/pyproject.toml`: no `ruff.toml` or `.ruff.toml` in `backend/`, and no ruff configuration file under `backend/src` or `backend/tests`.
- Line length and the other format settings are ruff's defaults (line length 88); nothing in CVA-SPEC.md, the ADRs or the standards sets them.
- Security rules (`S`) are not used: security scanning of Python is Bandit (ADR-0017), added in a later change.
- **Checked by:** `uv run ruff check` and `uv run ruff format --check` in `backend/`, through a PLT-005 test. CI runs them from F1f-1a (PLT-009).
### Scenario: normal case
- WHEN `ruff check` and `ruff format --check` run in `backend/` on the current tree
- THEN both pass
### Scenario: complexity limit
- GIVEN a function with cyclomatic complexity 11 in `backend/src` or `backend/tests`
- WHEN `ruff check` runs
- THEN it reports `C901` and the PLT-005 test fails; a function with complexity 10 passes
### Scenario: rule set weakened
- GIVEN the ruff rule set, `max-complexity` or the target version in `backend/pyproject.toml` differs from the above, a rule is ignored, a `noqa` comment is added, a formatter suppression comment is added, or another ruff configuration file is added
- WHEN the tests run
- THEN the PLT-005 test fails

## PLT-006 Strict type checking
`cva.domain`, `cva.application` and `cva.ports` SHALL pass mypy in strict mode (ENG-1, ADR-0017, stack.md).
- mypy is a development dependency pinned to one exact version (`==`), because its results can change between versions.
- It is configured only in `backend/pyproject.toml` (`[tool.mypy]`): `strict = true`, `python_version = "3.12"`, `mypy_path = "src"` (so mypy reads `cva` from the source tree next to the configuration, not from the installed package) and the packages to check, so a plain `uv run mypy` in `backend/` with no arguments checks exactly `cva.domain`, `cva.application` and `cva.ports`. No `[[tool.mypy.overrides]]`.
- Nothing else is checked by mypy for now: not `cva.adapters`, `cva.interfaces` or `backend/tests`.
- No `mypy.ini` or `.mypy.ini` in `backend/`, and no `setup.cfg` there with a mypy section.
- The three layers have no `# type: ignore` comments, in any form (including with an error code such as `# type: ignore[arg-type]`).
- The three layers have no inline mypy configuration comments (`# mypy: ...`, for example `# mypy: ignore-errors`) and do not use `typing.no_type_check`, because each turns checking off for a file or function the same way `# type: ignore` does.
- `cva.domain` and `cva.application` contain no `.pyi` stub files, because a stub hides the `.py` file next to it from mypy.
- **Checked by:** `uv run mypy` in `backend/`, through a PLT-006 test. CI runs it from F1f-1a (PLT-009).
### Scenario: normal case
- WHEN `mypy` runs in `backend/` on the current tree
- THEN it reports no errors
### Scenario: type error in a strict layer
- GIVEN a module in `cva.domain`, `cva.application` or `cva.ports` with a type error or a function without type annotations
- WHEN `mypy` runs
- THEN it reports an error and the PLT-006 test fails
### Scenario: layers outside the strict set
- GIVEN an untyped function in `cva.adapters` or `cva.interfaces`
- WHEN `mypy` runs
- THEN it is not reported
### Scenario: checking weakened
- GIVEN the `[tool.mypy]` settings differ from the above, another mypy configuration file is added, a `# type: ignore`, a `# mypy:` comment or `typing.no_type_check` is added in a strict layer, or a `.pyi` stub is added to `domain` or `application`
- WHEN the tests run
- THEN the PLT-006 test fails

## PLT-007 Pre-commit hooks
Before every commit, the backend checks SHALL run and block the commit if any fails (ENG-11, ADR-0017, stack.md).
- pre-commit is a development dependency of the backend project, so its version is locked in `backend/uv.lock`.
- A repo-root `.pre-commit-config.yaml` has four local hooks (`language: system`, `pass_filenames: false`) that run the commands named in PLT-004, PLT-005 and PLT-006, through `uv run` in `backend/`, so they use the versions locked in `backend/uv.lock` and no separate copies:
  - `uv run --directory backend ruff check`
  - `uv run --directory backend ruff format --check`
  - `uv run --directory backend mypy`
  - `uv run --directory backend lint-imports`
- The hooks run these commands only. The PLT-004 outside-library import check and the configuration checks of PLT-005 and PLT-006 (for example no `noqa`, no `# type: ignore`) are pytest tests; they run in CI from F1f-1a (PLT-009), not before each commit.
- The hooks run on every commit, whichever files it changes (`always_run: true`). pre-commit sets aside unstaged changes to tracked files while the hooks run, but each command checks the whole of `backend/`, so files under `backend/` that were never added to git are checked too: a broken untracked file blocks an unrelated commit.
- The secret scan (gitleaks, SEC-28) is in the same file (PLT-008), and so is the workflow check (actionlint, PLT-009).
- **Install (once per clone):** from the repo root, `uv sync --directory backend` and then `uv run --directory backend pre-commit install`. `uv` must be on `PATH`. To run the hooks without committing: `uv run --directory backend pre-commit run --all-files`.
- Hooks can be skipped locally (`git commit --no-verify`); CI runs the same checks from F1f-1a (PLT-009), so a skipped hook is still caught before merge.
- **Checked by:** a PLT-007 test that installs the hooks in a temporary git repository holding a copy of `.pre-commit-config.yaml` and `backend/`, and commits there.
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
  3. restore and save a cache of that uv cache folder and `~/.cache/pre-commit` (the PLT-007/PLT-008/PLT-009 tests build gitleaks and actionlint there), keyed on `backend/uv.lock` and `.pre-commit-config.yaml`
  4. `uv sync --locked` (hash-locked install, SEC-60)
  5. `uv lock --check`
  6. `uv run ruff check` (PLT-005)
  7. `uv run ruff format --check` (PLT-005)
  8. `uv run mypy` (PLT-006)
  9. `uv run lint-imports` (PLT-004)
  10. `uv run pytest` (PLT-001; it measures coverage and fails below the PLT-011 80% gate; it also runs every pytest-based check, including PLT-004's outside-library check and the PLT-005/PLT-006 configuration checks)
  11. `uv run coverage report --include="src/cva/domain/*,src/cva/application/*" --fail-under=90` (PLT-011, the domain + application gate)
- This is the start of the §19 order (hash-locked install → lint, format, types, layer contracts → tests). gitleaks over the history is the `secrets` job (PLT-010, F1f-1b) and the coverage gates are steps 10 and 11 (PLT-011); Dependabot is PLT-012 (F1f-1f); the scanners (F1f-1c to F1f-1e) are added later.
- Every third-party action, in every job of every workflow in `.github/workflows/`, is pinned to a full 40-character commit SHA, with its release tag in a comment (ADR-0017): `actions/checkout` v7.0.1, `astral-sh/setup-uv` v10.4.2, `actions/cache` v6.1.0.
- The workflow's jobs are exactly `spec-check`, `backend` and `secrets` (PLT-010).
- The `spec-check` job stays and runs on pull requests only, because it compares the branch with its base. `CODE_PATHS` adds `config/`, `prompts/`, `deploy/`, `perf/` and `quality/` (ADR-0007 repository layout; `quality/` holds the ADR-0017 quality-report script), and its comment points to the ADR-0007 repository layout (it said CVA-SPEC.md §8.6, which does not exist). Its `actions/checkout` uses the same pinned SHA as the `backend` job.
- actionlint checks the workflow, through its official pre-commit hook in `.pre-commit-config.yaml`, set up exactly like gitleaks (PLT-008): repository `https://github.com/rhysd/actionlint`, hook `actionlint`, `rev` frozen to the commit of release v1.7.12 (`914e7df21a07ef503a81201c76d2b11c789d3fca`, tag in a comment) and `language_version: 1.25.0`, the Go version in that release's `go.mod`. pre-commit builds it once and caches it. The hook runs before every commit that changes a file in `.github/workflows/`. actionlint also runs shellcheck on `run:` scripts when shellcheck is installed; it is installed on GitHub's Ubuntu runners but may not be on a developer's machine.
- **Branch protection (ENG-9):** the repository owner marks `backend` and `spec-check` as required status checks on `main` in the GitHub settings; this setting is not in the repository.
- **Checked by:** PLT-009 tests: `uv run --directory backend pre-commit run actionlint --all-files` passes; the actionlint entry in `.pre-commit-config.yaml` matches the above; every `uses:` in every workflow file is pinned to a 40-character SHA with a tag comment; the workflow's top-level keys, triggers and permissions, the whole `backend` job and the keys of the `spec-check` job match the above, so for example `continue-on-error`, a step `if` or an extra `env` fails the test. Proof on GitHub: a throwaway pull request with a lint error fails the `backend` check and is closed without merging; recorded in the change record.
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
- **CI job `secrets` (F1f-1b-2):** in `.github/workflows/ci.yml`, on the same triggers as `backend` (every pull request and every push to `main`) and under the workflow's `permissions: contents: read`. Id and name both `secrets`, so it can be a required status check; on `ubuntu-latest`; no cache for the program, which is downloaded on every run. Its steps, in this order:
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
  - The URL, file name, version and command are the ones in the test helper (`backend/tests/gitleaks_release.py`), so CI and the tests run the same gitleaks the same way.
- **Proof on GitHub:** the `secrets` job of the pull request that adds it scans this repository's real history and must pass; there is no throwaway pull request with a secret, because the history tests already prove a secret is found.
- **Branch protection (ENG-9):** after merge, the repository owner adds `secrets` to the required status checks of the `main` ruleset; this setting is not in the repository.
- **Updating gitleaks:** replace the checksums file (new name, the new release's two lines) in the same change as PLT-008's `rev`, tag comment and `language_version`, and the version and file name in the test helper and the `secrets` job.
- **Checked by:** PLT-010 tests: the checksums file is exactly the two published lines and its version is PLT-008's tag; a file whose SHA-256 differs is refused before extraction; an archive whose program member has another path (for example `../gitleaks`) is not used and nothing is written outside the temporary folder; on a temporary git repository, with the downloaded gitleaks, a fake secret in an earlier commit that a later commit deletes is found (exit code 1, rule `github-pat`, the earlier commit's hash, `REDACTED`, and the secret's value absent from the output), and a clean history passes (exit code 0); with `GITLEAKS_CONFIG` set to a config that allowlists everything, the deleted secret is still found; the `secrets` job is exactly as above (triggers and permissions from the workflow, id, name, runner, the pinned checkout with `fetch-depth: 0`, one bash step with exactly those lines, built from the helper's URL, file name and command, so the checksum check comes before `tar` and `env -i` before `./gitleaks`), and the text `GITLEAKS_` appears nowhere in the job; actionlint passes on the workflow (PLT-009). The fake secret is built when the test runs, never written in a file in this repository.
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
Every `uv run pytest` in `backend/` without `--no-cov` SHALL measure the coverage of `backend/src/cva`, with branches, and fail when the total for all of `cva` is below 80%; the coverage of `cva.domain` and `cva.application` together SHALL then be checked by a separate command after it (the backend CI job's step 11), which SHALL fail below 90% (TST-1, ADR-0017, stack.md).
- **Tool:** pytest-cov (MIT), which runs coverage.py (Apache-2.0), as a development dependency with a lower bound (`>=`), as pytest is, locked in `backend/uv.lock`.
- **Configuration, only in `backend/pyproject.toml`** (no `.coveragerc`, `setup.cfg`, `tox.ini`, `pytest.ini`, `.pytest.ini`, `pytest.toml` or `.pytest.toml`; pytest reads each of these before `pyproject.toml`, even an empty one, which would drop the `addopts` below):
  - `[tool.pytest.ini_options]`: `addopts = ["--cov", "--cov-report=term-missing"]`, so a plain `uv run pytest`, and so the backend CI job's pytest step (PLT-009), measures coverage and prints the missed lines.
  - `[tool.coverage.run]`: `source_pkgs = ["cva"]` (the `cva` package from `src/`, not the tests; a module no test imports counts as 0%), `branch = true`.
  - `[tool.coverage.report]`: `fail_under = 80`, `precision = 2`. coverage.py compares the total rounded to `precision` decimals with `fail_under`; with its default of 0 decimals, 79.5% would round to 80 and pass.
- **No exclusion settings and no pragmas:** the coverage configuration has no `exclude_lines`, `exclude_also`, `omit`, `partial_branches` or any other setting beyond those above, and the code in `backend/src/cva` has no coverage exclusion pragmas (`# pragma: no cover`, `# pragma: no branch`, with or without the colon, in any spacing and in any case: stricter than coverage.py, which recognises each word only in lower or upper case), because each removes code from the count, as `# noqa` does for ruff (PLT-005). coverage.py's three built-in defaults apply: function bodies that are only `...`, `if TYPE_CHECKING:` blocks, and the never-taken branch of constant `while True:` / `if True:` conditions — none of them can hide code that runs.
- **Domain + application gate (F1f-1g-2):** after `uv run pytest`, in `backend/`: `uv run coverage report --include="src/cva/domain/*,src/cva/application/*" --fail-under=90`. It reads the data file the pytest run just wrote, so it counts lines and branches with the same settings and `precision = 2`, over the two layers together. coverage.py has only one `fail_under` setting, used by the 80% gate, so 90 and the two layers are written in this one command; the backend CI job runs it as its own step (PLT-009, step 11).
  - While the two layers hold no executable code, only their empty `__init__.py` files are measured: 0 statements, reported as 100.00%, so the gate passes. The first executable line in either layer counts at once.
  - If no file of either layer is measured (the packages were removed, against PLT-002), coverage.py prints "No data to report." and the step fails.
  - Locally, run the same command after `uv run pytest`; it reads `backend/.coverage`.
- `.coverage` (coverage.py's data file) is listed in `.gitignore`.
- **Running a few tests:** a run of only some tests also checks the 80% total and can fail; add `--no-cov` for such runs. The pre-commit hooks (PLT-007) do not run pytest.
- On 2026-12-21 the coverage of `cva` is 100% (22 statements, no branches).
- **Checked by:** PLT-011 tests: the configuration above is exactly in `backend/pyproject.toml` (its `[tool.coverage]` and `[tool.pytest]` tables hold nothing else, so any exclusion, omit or other setting fails) and in no other file (`.coveragerc`, `setup.cfg`, `tox.ini`, `pytest.ini`, `.pytest.ini`, `pytest.toml`, `.pytest.toml` in `backend/`); the pytest-cov requirement has a `>=` lower bound; each pragma form is detected in a temporary copy, and `backend/src/cva` has none (the test builds the pragma strings when it runs); on a temporary copy (the real `pyproject.toml` and `uv.lock`, with its own small `src/cva` and tests, run with no coverage variables from the outer run), `uv run pytest` fails when `cva` is below 80%, including at 79.59%, and when the lines are covered but the branches bring the total below 80%, and passes at exactly 80% and above; on the same copy, the domain + application command fails when the two layers together are below 90% (including at 89.80%, and when they are below 90% while all of `cva` is above 80% and `uv run pytest` passes), passes at exactly 90% (also when one layer is below 90% and the other brings the two together to 90%) and above, and passes while both layers hold only empty `__init__.py` files; code in a feature subpackage (`src/cva/domain/benchmark/`) below 90% fails and at or above passes, so the `*` pattern is shown to reach subfolders; with neither layer package present, it fails with "No data to report."; the command the tests run is the CI step's command, split into words; the backend job's step 11 is exactly that command (PLT-009 test).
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
### Scenario: gate weakened
- GIVEN the coverage configuration differs from the above (for example a lower `fail_under`, fewer decimals, branches off, a source other than `cva`, or coverage switched off in `addopts`), is set in another file, an exclusion pragma is added, or the domain + application step is missing or changed
- WHEN the tests run
- THEN a PLT-011 test fails

## PLT-012 Dependency updates (Dependabot)
Dependabot SHALL propose updates to the backend's Python dependencies and to the GitHub Actions in the workflows once a week, only for releases at least 7 days old (SEC-60, ADR-0017).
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
- **`uv`** reads `backend/pyproject.toml` and `backend/uv.lock`; **`github-actions`** with `/` reads `.github/workflows/`.
- **Cooldown:** a new release is proposed only 7 days after it is published, as protection against a bad release that is withdrawn soon after. It applies to version updates, not to security updates.
- **Labels:** the two labels replace Dependabot's default labels. `no-spec-change` makes the `spec-check` job skip (PLT-009), so a version bump needs no spec change; `backend` and `secrets` must still pass. Dependabot ignores a label that does not exist in the repository; both labels exist (`dependencies` was created on 21 Dec 2026 for this requirement).
- **Updated by hand, not by Dependabot:** the gitleaks and actionlint pre-commit hooks (`rev`, tag comment and `language_version` change together, PLT-008, PLT-009); the gitleaks checksums file, the test helper and the `secrets` job (PLT-010); the uv version in the `backend` job (`0.13.15`) and the `uv_build` bound. Dependabot's `pre-commit` ecosystem is not used, because it would change `rev` alone.
- **Action pins:** the PLT-009 test checks each action's exact commit SHA and tag, and PLT-009 lists them. A Dependabot pull request that moves an action therefore fails `backend` until a person adds the new SHA and tag to PLT-009 and its test in the same pull request; it is then a spec change, and `spec-check` passes on its own. That human check is intended: before the new SHA goes into PLT-009, a person checks the action's release (what changed, and that the SHA is the tag's commit).
- **Proof on GitHub:** after merge, Dependabot's first run appears under Insights → Dependency graph → Dependabot, with no configuration error.
- **Checked by:** PLT-012 tests: `.github/dependabot.yml` parses as YAML and equals the above exactly (any other key, ecosystem, directory, interval, cooldown or label fails), and there is no other `dependabot.*` file in `.github/`; the existing actionlint test still passes (actionlint does not read `dependabot.yml`).
### Scenario: weekly update
- GIVEN a new release of a backend dependency or an action, published at least 7 days ago
- WHEN Dependabot's weekly run finds it
- THEN it opens a pull request labelled `no-spec-change` and `dependencies`, and CI runs on it
### Scenario: configuration changed
- GIVEN `.github/dependabot.yml` differs from the above
- WHEN the tests run
- THEN a PLT-012 test fails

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
