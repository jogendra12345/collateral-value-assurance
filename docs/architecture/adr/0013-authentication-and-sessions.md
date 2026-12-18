# ADR-0013: Authentication and sessions
Status: Accepted        Date: 2026-12-18
## Context
CVA-SPEC.md lists authentication among the ADRs for this version (§8.5, ENG-13). docs/architecture/stack-defaults.md has no default for it.

The spec fixes the rules.

**Identity and passwords:**
- `IdentityProvider` port with `local` implemented and `oidc` as a documented stub, [P] (SEC-10).
- Passwords hashed with argon2id, minimum length 12, with a bundled offline common/breached-password list (SEC-11).
- TOTP MFA, mandatory for ADMIN and HEAD_VALUATION when enabled, is [P] with a documented design (SEC-12).
- Lockout or progressive delay after 5 failures, and rate limits per IP and per account (SEC-13). The `user` table has `password_hash`, `mfa_secret` (app-encrypted), `status`, `failed_logins`, `locked_until` and `last_login_at` (§9).

**Sessions:**
- Session cookie `HttpOnly`, `Secure`, `SameSite=Strict` (SEC-14).
- 256-bit token stored hashed; idle timeout 15 min and absolute 8 h; rotation; server-side revocation (SEC-14).
- Sessions live in the `session` table (`user_id`, `token_hash`, `created_at`, `last_seen_at`, `expires_at`, `ip`, `user_agent`), so any API replica serves any request (§8.4, §9).
- CSRF protection on state-changing requests (SEC-15).

**Authorisation:**
- Deny by default; every route declares its permissions as listed in §4.1, and the build fails otherwise (SEC-16).
- Role-based access with object-level checks; the user always comes from the session, never from request, URL or form values. Access is by role, not ownership (SEC-17, D-10).
- Nobody can change their own role (SEC-18).
- A role × endpoint matrix test against §4.1 (SEC-19, TST-9).

**Users:**
- Five roles (§4).
- Demo seed users only when `APP_ENV=demo`, with passwords generated at seed time, printed once and never committed (§4, SEC-88).
- Identity lifecycle is Later (§17.4).

**Related requirements:**
- Security events are audited (SEC-22).
- Logs never contain tokens or secrets (SEC-27).
- Mutations accept `Idempotency-Key`; errors follow RFC 9457 (§15).
- Same-origin only (SEC-53).

Earlier decisions:
- ADR-0002: FastAPI.
- ADR-0003: PostgreSQL.
- ADR-0004: Redis for rate-limit counters.
- ADR-0006: the API sets the session cookie; no authorisation in Next.js; no tokens in browser storage.
- ADR-0007: nginx global rate limits; single origin.

Project constraint (from the product owner, not CVA-SPEC.md): all components must be free to use. Bank SSO (OIDC) and MFA are [P]: documented design only.
## Options
1. **Our own small implementation behind the `IdentityProvider` port, with opaque server-side sessions.** argon2-cffi for hashing; random tokens stored as SHA-256 hashes in `session`; CSRF token checked on state-changing requests; lockout and Redis counters; route permission declarations checked at startup and in CI.
   - Pros:
     - Meets SEC-10 to SEC-19 exactly as written.
     - Small, reviewable security code (TST-9, TST-21).
     - No new container (NFR-7).
     - All MIT/BSD, free.
   - Cons: security code we write ourselves, needing thorough tests.
2. **fastapi-users with its database-session strategy.**
   - Pros: ready-made login, hashing, sessions and OAuth support.
   - Cons:
     - No idle + absolute timeouts, rotation or hashed token storage as SEC-14 requires, so most of it would be customised.
     - No roles or route-permission declarations (SEC-16 to SEC-19 still ours).
     - Maintainers have said it is in maintenance mode.
     - Its user model must fit the §9 `user` table.
3. **Keycloak in Compose, CVA as an OIDC client.**
   - Pros: real OIDC now; MFA, lockout and password policies built in.
   - Cons:
     - Builds a [P] item now (SEC-10 asks for `local` implemented and `oidc` as a stub).
     - Heavy JVM container (risk to NFR-7) and a large surface to patch (SEC-62).
     - CVA still needs its own sessions, CSRF and role checks.

A stateless JWT design was not considered further: it fails SEC-14's server-side revocation and the `session` table in §8.4.
## Decision
Option 1: our own small implementation. `local` is the only implemented `IdentityProvider` adapter. Sessions are opaque, server-side, and stored hashed in PostgreSQL. It is the only option that meets SEC-10 to SEC-19 exactly without building [P] items, it adds no new runtime, and every component is free.

Recorded rules.

**Identity (SEC-10):**
- The `IdentityProvider` port has a `local` adapter (username + password against the `user` table).
- `oidc` is a documented stub that fails with "not implemented" and points to its design document.
- The application layer depends only on the port.

**Passwords (SEC-11):**
- Hashed with argon2id using `argon2-cffi` (MIT). Parameters come from configuration (ENG-6); the default is the library's RFC 9106 recommended profile.
- Hashes are re-computed at login when parameters change.
- Minimum length 12.
- Every new password is checked offline against a bundled common-password list taken from SecLists (MIT). The list and its version are stored in the repository; no network check is ever made (NFR-8).

**Login protection (SEC-13):**
- Each failed login increments `failed_logins` and applies a progressive delay. After 5 consecutive failures the account is locked until `locked_until`.
- Per-IP and per-account login rate limits use Redis counters (ADR-0004), on top of nginx's global limits (ADR-0007).
- Delay, lock duration and limits come from configuration. The failure count of 5 is from the spec.
- Login responses do not reveal whether the username exists.

**Sessions (SEC-14, §8.4):**
- The token is 32 random bytes from Python's `secrets` module, sent only in the session cookie (`HttpOnly`, `Secure`, `SameSite=Strict`, `Path=/`, no `Domain`).
- Only the token's SHA-256 hash is stored in `session.token_hash`. The token is never logged or stored in plain form (SEC-27).
- **Idle timeout:** 15 min, enforced from `last_seen_at`.
- **Absolute timeout:** 8 h, enforced from `expires_at`.
- **Rotation:** a new token is issued at every login (preventing session fixation) and at a configured interval during a session. The old row is deleted. The spec does not set the interval, so its default is a configuration value marked [ASSUMPTION — VERIFY].
- **Revocation:** logout, lockout and admin action delete the session row, so the next request is rejected.
- Sessions live only in PostgreSQL, so the API stays stateless.

**CSRF (SEC-15):**
- At login the API issues a separate random CSRF token in a non-`HttpOnly` cookie (`Secure`, `SameSite=Strict`) and stores its hash on the session.
- The frontend copies it into a request header on every state-changing request. The API compares it in constant time and also checks the `Origin` header against the configured origin (SEC-53).
- No new route is needed, and nothing is kept in browser storage (ADR-0006).

**Authorisation (SEC-16 to SEC-18, D-10):**
- Every route declares its required permission through one FastAPI dependency.
- At startup and in CI, a check fails if any route lacks a declaration, or if a declaration does not match the role → permission table (SEC-16).
- The role → permission table is one versioned configuration file that mirrors §4.1. Routes not in it are denied to everyone.
- The current user always comes from the session (SEC-17). Object-level checks confirm that the role may access the specific record; in this version access is by role, not ownership.
- No route can change a user's own role (SEC-18).
- `/healthz` and `/readyz` are unauthenticated and return no data. `/metrics` is reachable only on the internal network (§4.1).

**Matrix test (SEC-19, TST-9):** the matrix test is generated from the same role → permission table and runs every route × every role + anonymous against §4.1.

**Audit (SEC-22):**
- Login success and failure, lockout, logout and authorisation denials are written as `security` audit entries.
- Usernames are recorded; passwords and tokens never are (SEC-27).

**Demo users:**
- Seeded only when `APP_ENV=demo`.
- Passwords are generated at seed time, printed once and never committed (§4, SEC-88).
- All seeded passwords pass the SEC-11 checks.

**MFA (SEC-12, [P]):**
- A design document only: TOTP with `pyotp` (MIT); the secret stored in `user.mfa_secret`, encrypted via `KeyProvider` (SEC-25); mandatory for ADMIN and HEAD_VALUATION when enabled.
- Nothing is implemented in this version.

**OIDC (SEC-10, [P]):**
- A design document only: an `oidc` adapter using Authlib (BSD) with the authorisation-code flow + PKCE against the bank's IdP.
- Roles are mapped from IdP groups through configuration. CVA keeps its own server-side session after login.
- Nothing is implemented in this version.
## Consequences
- Easier:
  - Exact traceability from each SEC requirement to one piece of code and one test.
  - No extra service to run, patch or scan.
  - Revocation is immediate because sessions are server-side.
  - The permission table, startup check and matrix test share one source, so §4.1, code and tests cannot drift apart.
  - Moving to bank SSO later is a new adapter behind the same port.
- Harder:
  - This is security-critical code we own. It needs focused tests: timeouts, rotation, revocation, lockout and delay, CSRF (including missing and mismatched tokens, and wrong `Origin`), cookie flags, and no tokens in logs. It also needs an independent review (TST-21) and the DAST baseline (TST-18).
  - The rotation interval default and the lockout duration are not set by the spec. They are configuration values marked [ASSUMPTION — VERIFY] until confirmed.
  - The common-password list must be kept up to date by hand, since there is no online check.
  - Every session check reads PostgreSQL. This is acceptable at demo scale; caching is not added.
- Not claimed now: OIDC/SSO and MFA (§17.14 pilot-gate items) and identity lifecycle (§17.4, Later).
## Affects
§4, §4.1, §8.4, §9 (`user`, `session`), §15, §17.2, §17.3, §17.4, §17.14; SEC-10, SEC-11, SEC-12, SEC-13, SEC-14, SEC-15, SEC-16, SEC-17, SEC-18, SEC-19, SEC-22, SEC-25, SEC-27, SEC-53, SEC-62, SEC-88; D-10; ENG-6, ENG-13; TST-9, TST-18, TST-21; NFR-7, NFR-8. Related: ADR-0002, ADR-0003, ADR-0004, ADR-0006, ADR-0007. Specs: no module specs exist yet (specs/ is empty); the future platform/security spec (authentication, sessions, authorisation) and every module spec's route permissions follow these rules. Also docs/standards/stack.md (authentication entry and the access rule, D-10), config/defaults/ (role → permission table, timeouts, lockout settings) and two design documents to be written for OIDC and MFA.
