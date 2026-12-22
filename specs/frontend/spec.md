# Frontend
Source: CVA-SPEC.md ENG-2, NFR-8, SEC-60, SEC-61, SEC-62 (§8.5, §19); FE-001 to FE-008
Related ADRs: ADR-0006 (frontend), ADR-0017 (test and security tooling)

## FE-001 Frontend project and start page
The repository SHALL hold a Next.js frontend in `frontend/` that builds and shows an empty start page (ENG-2, ADR-0006, stack.md).
- **Stack:** Next.js with the App Router, React, TypeScript in strict mode (FE-004), ESLint and Prettier (FE-005), Vitest with Testing Library (ADR-0017). Tailwind, shadcn/ui and Recharts (ADR-0006) are not added yet: nothing on an empty page uses them, and each comes with the first screen that needs it.
- **Layout:** `frontend/app/layout.tsx` (the root layout: `<html lang="en">`, page title "Collateral Value Assurance") and `frontend/app/page.tsx` (the start page: one `<h1>` with the text "Collateral Value Assurance", nothing else); tests in `frontend/tests/`; configuration files at the top of `frontend/`. No `src/` folder.
- **Commands** (npm scripts in `frontend/package.json`, run in `frontend/`), exactly: `lint` (FE-005), `format:check` (FE-005), `typecheck` (FE-004), `test` = `vitest run`, `build`, and `dev` and `start` for local work (`build`, `dev` and `start` run Next.js as FE-007 says). `package.json` has exactly the keys `name`, `version`, `private`, `type`, `engines`, `scripts`, `dependencies` and `devDependencies`.
- `.next/`, `next-env.d.ts` and `*.tsbuildinfo` are git-ignored (they are generated); `node_modules/` and `coverage/` already are.
- **Checked by:** FE-001 tests: the start page renders exactly one heading, "Collateral Value Assurance" (Vitest + Testing Library); the layout sets the title and `lang="en"`; the scripts and the `package.json` keys are exactly the above; `npm run build` succeeds in the `frontend` CI job (FE-008).
### Scenario: start page
- GIVEN the frontend is built
- WHEN the start page is rendered
- THEN it shows the heading "Collateral Value Assurance" and nothing else

## FE-002 Node.js and npm pinned
The frontend SHALL run on one exact Node.js version, and installs SHALL fail on any other (SEC-60, ADR-0006).
- **Version:** Node.js 26.15.0 (the Node 26 "Lithium" LTS line; released 7 Dec 2026, a security release; 26.15.1 of 17 Dec was under 7 days old), with its bundled npm 11.21.3. The version is in `frontend/.node-version` (one line, `26.15.0`) and in `frontend/package.json` `engines` (`"node": "26.15.0"`, `"npm": "11.21.3"`); `frontend/.npmrc` sets `engine-strict=true`, so `npm ci` stops on any other Node or npm version.
- **CI:** `actions/setup-node` reads `frontend/.node-version` (FE-008).
- **Developer machine (Windows):** the official Windows installer `node-v26.15.0-x64.msi` from `https://nodejs.org/dist/v26.15.0/`, checked against that folder's `SHASUMS256.txt` (`Get-FileHash` in PowerShell) before running it. It replaces the Node.js already installed. The README's setup steps say so.
- **Moving to a newer Node.js** is done by hand, like the uv version (PLT-012): `.node-version`, `engines` and this requirement change together, at least 7 days after the release, sooner for a security release (FE-003).
- **Checked by:** FE-002 tests: `.node-version` is exactly `26.15.0`; `engines` is exactly the two versions above; `.npmrc` holds `engine-strict=true`.

## FE-003 Dependencies pinned and locked
Every frontend dependency SHALL be pinned to an exact version and installed only from the hash-locked lock file, with no install scripts (SEC-60, SEC-62, ADR-0006).
- **Exact versions** in `frontend/package.json`: every version is exact (`x.y.z`, no range). The versions chosen on 22 Dec 2026, all MIT except TypeScript (Apache-2.0), each the newest release at least 7 days old that the others accept, are listed below for the record; Dependabot updates them (PLT-012) without a spec change, so this list is not kept in step and the test does not check it:
  - `dependencies`: `next` 16.5.1, `react` 19.3.1, `react-dom` 19.3.1.
  - `devDependencies`: `typescript` 6.0.3 (TypeScript 7 is outside the `<6.1.0` range that `typescript-eslint` and `eslint-config-next` accept), `eslint` 9.39.5 and `@eslint/js` 9.39.5 (ESLint 10 is outside the range of the React, import and jsx-a11y plugins that `eslint-config-next` uses), `eslint-config-next` 16.5.1, `typescript-eslint` 8.76.0, `eslint-config-prettier` 10.2.0, `prettier` 3.10.3, `vitest` 5.1.2, `@vitejs/plugin-react` 6.3.1, `jsdom` 31.3.0, `@testing-library/react` 16.3.3, `@testing-library/dom` 10.4.2, `@types/node` 26.6.12, `@types/react` 19.3.4, `@types/react-dom` 19.3.0.
  - `frontend/.npmrc` sets `save-exact=true`, so `npm install <name>` writes an exact version. Node.js and npm stay pinned exactly and are updated by hand (FE-002).
- **Lock file:** `frontend/package-lock.json` (lockfile version 3), committed. Every package in it has an `integrity` hash (`sha512-`) and is resolved from `https://registry.npmjs.org/`. Installs use `npm ci` only, which installs exactly the lock file and fails if it does not match `package.json`.
- **Cooldown:** a release is used only once it is at least 7 days old, as for the backend (PLT-012). When `package.json` is changed by hand, the lock file is regenerated with `npm install --before=<UTC time 7 days ago>`, so every package in the tree, not only the ones named, is at least 7 days old. Dependabot applies the same 7 days to its npm pull requests (PLT-012).
- **Security releases come in fast:** the cooldown is for version updates only. Dependabot security updates (switched on by the owner, PLT-012) are opened as soon as an advisory is published; GitHub's documentation: "The `cooldown` option is only available for *version* updates, not *security* updates." OSV-Scanner (PLT-015) fails every pull request once an advisory names the pinned `next` or `react`, so it cannot be missed. A security release may be taken before it is 7 days old, in a reviewed pull request whose change record names the advisory; that is the only exception to the cooldown.
- **No install scripts:** `frontend/.npmrc` sets `ignore-scripts=true`. On 22 Dec 2026 the locked tree (506 packages) has one package with an install script, `fsevents` (an optional macOS-only file watcher, not installed on Windows or Linux); nothing needs one. Native parts (Next.js's compiler, the image library) come as prebuilt optional packages that need no script.
- `frontend/.npmrc` holds exactly: `engine-strict=true`, `ignore-scripts=true`, `save-exact=true`, `fund=false`, `audit=false` (vulnerability scanning is OSV-Scanner's job, PLT-015).
- **Checked by:** FE-003 tests: every version in `package.json` is exact (`x.y.z`, no range); a range (for example `^16.5.1`, `~16.5.1`, `16.x`, `latest`) is rejected; `.npmrc` is exactly the five lines; the lock file is version 3, its root entry matches `package.json`, and every package has a `sha512-` integrity and a `https://registry.npmjs.org/` URL; the `frontend` job installs with `npm ci` and no workflow runs `npm install` (FE-008).

## FE-004 Strict TypeScript
The frontend code SHALL be type-checked in TypeScript strict mode, and the check SHALL fail on any type error (ENG-2).
- `frontend/tsconfig.json` `compilerOptions`: `strict: true`, `noUncheckedIndexedAccess: true`, `noImplicitOverride: true`, `noFallthroughCasesInSwitch: true`, `allowJs: false`, `noEmit: true`, `skipLibCheck: true` (library declaration files are not re-checked; our own code always is), `target: "ES2022"`, `lib: ["dom", "dom.iterable", "esnext"]`, `module: "esnext"`, `moduleResolution: "bundler"`, `resolveJsonModule: true`, `isolatedModules: true`, `esModuleInterop: true`, `jsx: "react-jsx"`, `incremental: true`, `plugins: [{ "name": "next" }]`, and nothing else. `include` is exactly `next-env.d.ts`, `**/*.ts`, `**/*.tsx`, `.next/types/**/*.ts`, `.next/dev/types/**/*.ts` (the last three are Next.js's generated types) and `exclude` exactly `node_modules`, so the app, the tests and the configuration files are all checked.
- `npm run typecheck` runs `next typegen` (Next.js's generated route and image types) and then `tsc --noEmit`.
- **Checked by:** FE-004 tests: `compilerOptions`, `include` and `exclude` are exactly the above; the `typecheck` script is exactly the above; compiled in memory with those options, a function parameter without a type and an unchecked array index are each reported as errors.
### Scenario: type error
- GIVEN frontend code with a type error
- WHEN `npm run typecheck` runs
- THEN it fails

## FE-005 Lint and format
The frontend code SHALL pass ESLint with no warnings and Prettier's format check (ENG-2).
- **ESLint** is configured only in `frontend/eslint.config.mjs` (flat config): Next.js's `core-web-vitals` and `typescript` configs, `typescript-eslint`'s `strictTypeChecked` config with type information from the project, the FE-006 and FE-007 rules, and `eslint-config-prettier` last (it switches off style rules that Prettier owns). Ignored: `.next/`, `next-env.d.ts`, `coverage/`. `npm run lint` is `eslint --max-warnings 0 .`: any warning fails.
- **Prettier** is configured only in `frontend/.prettierrc.json` (`{}`, Prettier's defaults) and `frontend/.prettierignore` (`.next/`, `coverage/`, `next-env.d.ts`, `package-lock.json`). `npm run format:check` is `prettier --check .`.
- No other ESLint or Prettier configuration file exists in `frontend/` (`.eslintrc*`, `prettier.config.*`, a `prettier` or `eslintConfig` key in `package.json`).
- **Checked by:** FE-005 tests: the configuration files are the only ones and `package.json` has no `prettier` or `eslintConfig` key (FE-001); `.prettierrc.json` and `.prettierignore` are exactly the above; ESLint ignores none of the frontend's own `.ts`, `.tsx` and `.mjs` files and Prettier none of its own files except `package-lock.json`; the `lint` and `format:check` scripts are exactly the above; the ESLint configuration reports a probe with an unused variable and a floating promise (type-aware rule) as errors.

## FE-006 No escape hatches
The frontend code SHALL contain no way to switch off a check locally (ENG-2; the same rule as PLT-005, PLT-006 and PLT-011 for the backend).
- **ESLint directives:** inline configuration is off (`linterOptions.noInlineConfig: true`), so an `eslint-disable` comment has no effect; ESLint reports it as a warning, which fails `npm run lint` through `--max-warnings 0`; and no file has one.
- **TypeScript directives:** `@typescript-eslint/ban-ts-comment` forbids `@ts-ignore`, `@ts-expect-error` and `@ts-nocheck`, with no description allowance; and no file has one.
- **Explicit `any`:** `@typescript-eslint/no-explicit-any` is an error.
- **Prettier:** no file has a `prettier-ignore` comment (Prettier cannot switch these off, so a test checks the text).
- **`dangerouslySetInnerHTML`:** `react/no-danger` is an error (ADR-0006: rendered text is always escaped by React).
- "No file" means every file in `frontend/` outside `node_modules/`, `.next/` and `coverage/`, other than the generated, git-ignored `next-env.d.ts` and `*.tsbuildinfo`. The tests build these marker strings when they run, so no test file holds one.
- **Checked by:** FE-006 tests: ESLint (in the test process, on text given to it; nothing is written to the tree) reports a probe for each case: an `eslint-disable` comment hiding a violation, each of the three TypeScript directives, an explicit `any`, and `dangerouslySetInnerHTML`; a text scan finds each marker in a probe string and none in the tree.
### Scenario: check switched off
- GIVEN frontend code with an `eslint-disable`, `@ts-ignore`, `@ts-expect-error`, `@ts-nocheck` or `prettier-ignore` comment, an explicit `any` or `dangerouslySetInnerHTML`
- WHEN the lint step or the tests run
- THEN they fail

## FE-007 ADR-0006 rules that apply to an empty page
The frontend SHALL send no telemetry, load nothing from other hosts and hold no secrets (NFR-8, ADR-0006).
- **Telemetry off:** every npm script that runs Next.js runs it as `node --env-file=telemetry.env node_modules/next/dist/bin/next <command>`, and `frontend/telemetry.env` holds exactly `NEXT_TELEMETRY_DISABLED=1`, so telemetry is off on every machine without a per-machine setting. The `frontend` CI job also sets `NEXT_TELEMETRY_DISABLED: "1"` (FE-008).
- **Nothing from other hosts:** no `next/font/google`, `@next/font/google` or their subpaths (they download fonts from Google at build time; ESLint `no-restricted-imports`); `next.config.ts` has no `images.remotePatterns`, `images.domains` or `assetPrefix`; the rendered start page has no `src` or `href` that points to another host.
- **No secrets:** the frontend code does not read environment values: ESLint forbids `process.env` and `globalThis.process.env` (`no-restricted-syntax`) and importing `process` or `node:process` (`no-restricted-imports`); `next.config.ts` has no `env` key; `frontend/` has no `.env` file (the only `*.env` file is `telemetry.env`, which holds the setting above). gitleaks already scans the whole repository (PLT-008, PLT-010).
- **Checked by:** FE-007 tests: every `next` script goes through `telemetry.env`, which holds exactly that line; ESLint reports, in probes, imports of `next/font/google`, `@next/font/google` and `node:process`, and reads of `process.env` and `globalThis.process.env`; `next.config.ts` has none of the keys above; the start page's markup (root layout and page rendered to HTML) has no `src` or `href` starting with `http:`, `https:` or `//`; no `.env*` file exists in `frontend/`.

## FE-008 Frontend checks in CI
On every pull request and every push to `main`, CI SHALL run the frontend checks, and the run SHALL fail if any check fails (§19, ENG-7, ENG-9, ADR-0017).
- Job `frontend` (id and name `frontend`, so it can be a required status check) in `.github/workflows/ci.yml`, on `ubuntu-latest`, `timeout-minutes: 30`, under the workflow's `permissions: contents: read`, steps running in `frontend/`, with job environment `NEXT_TELEMETRY_DISABLED: "1"`. Its named steps, in this order:
  1. check out the repository (`actions/checkout`, pinned as in PLT-009)
  2. install Node.js with `actions/setup-node` v7.2.0, pinned to commit `8fccf151e3ba8038c300f83b40c8fd1e94f9c5ce` (tag in a comment), `node-version-file: frontend/.node-version`, `cache: npm`, `cache-dependency-path: frontend/package-lock.json`
  3. `npm ci`
  4. `npm run lint`
  5. `npm run format:check`
  6. `npm run typecheck`
  7. `npm test`
  8. `npm run build`
- The repository owner adds `frontend` to the required status checks of ruleset "main" (PLT-009).
- **Checked by:** FE-008 tests (pytest, with the PLT-009 workflow tests): the `frontend` job is exactly the above; actionlint passes.
### Scenario: failing frontend check
- GIVEN a pull request with a lint, format or type error, a failing test or a broken build in `frontend/`
- WHEN CI runs
- THEN the `frontend` job fails, and with the required check set the pull request cannot be merged

## Change log
- CHG-JG-021 2026-12-22: new spec: FE-001 to FE-008, the frontend skeleton (F1d)
