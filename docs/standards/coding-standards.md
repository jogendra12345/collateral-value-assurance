# Coding standards (universal)
Applies to every project and stack. Stack-specific rules: docs/standards/stack.md.
Sources: OWASP Top 10 and Cheat Sheets (owasp.org), our ADRs.
Last reviewed: 2026-12-17. Review every 3-6 months; change only through /change.

## 1. Structure
- Follow the folder layout and boundaries in stack.md and the ADRs.
- UI never talks to the database directly; it goes through a business-logic layer.
- If code needs to break an ADR, stop and propose a new ADR.

## 2. Size and naming
- Functions about 40 lines at most; files about 300 lines. Split when larger.
- Names say what something is or does. One function does one thing.
- Use the strictest type or compile checks that stack.md lists.

## 3. Security and data access
- Every entry point (page, route, API, job) checks the user is signed in and allowed.
- Every query for user or tenant data is limited by the identity from the session,
  never from request, URL or form values.
- Validate all input on the server side, even if the client already checked it.
- No secrets in code; read them from environment or a secret store. Commit only an example file.
- Server-only values never reach the client.
- Passwords are hashed with the well-known library named in stack.md; never stored or logged in plain text.

## 4. Errors and logging
- Never swallow an error silently. Handle it or let it reach a shared error handler.
- Messages shown to users reveal no internal details.
- Logs contain no passwords, tokens or personal data.

## 5. Data and fixed values
- Money is stored as whole minor units (cents, paise), never as floating-point decimals.
- Dates and times follow the time-zone rule in the PRD; store in one agreed zone.
- No magic numbers or strings: limits, defaults and URLs live in one named constants location.

## 6. Tests
- Every spec scenario has a test named with its requirement ID.
- Every requirement has at least one error or edge-case test.
- A test must fail if the behaviour it checks is broken.
- Never skip, delete or weaken a test to make a build pass.

## 7. Dependencies
- No new package without a reason in the change record.
- Prefer well-known, actively maintained packages. Never add one for a few lines of code.

## 8. Clean code
- No commented-out code, debug output or TODOs without a linked issue.
- Formatting and lint rules are enforced by the tools in stack.md; don't argue them in review.