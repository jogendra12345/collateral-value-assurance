# ADR-0006: Frontend
Status: Accepted        Date: 2026-12-18
## Context
CVA-SPEC.md §8.5 requires the frontend to be decided by ADR. The frontend must provide:
- a server-rendered page-image viewer with highlights (FR-9-1); the browser never renders untrusted PDFs (SEC-83)
- charts: the S5 benchmark distribution and the S6 scorecard scatter (§13.2)
- WCAG 2.1 AA on S3–S6 and S10 (§13.1)
- RTL-ready primitives (§13.1)

Other requirements that shape the choice:
- **The `web` component:** holds no secrets; the browser calls `/api/v1` through `proxy` on a single origin (§8.3, SEC-53).
- **Typing:** strict typing, linter and formatter, with no unjustified escape from the type system (ENG-2).
- **CSP:** strict nonce-based CSP with `frame-ancestors 'none'`, `Referrer-Policy: no-referrer`, `Permissions-Policy` and `nosniff` (SEC-52).
- **Sessions and CSRF:** session cookie `HttpOnly`, `Secure`, `SameSite=Strict` (SEC-14); CSRF protection (SEC-15).
- **Authorisation:** deny-by-default, enforced in the API (SEC-16, SEC-17).
- **Processing stages:** the UI polls the job for processing stages (§13.3).
- **Display:** times shown in Asia/Qatar; severity = colour + icon + text; usable at 1440×900 (§13.1).
- **Images and dependencies:** hash-pinned lock files (SEC-60); build fails on critical/high findings (SEC-62); minimal non-root, read-only images (SEC-64).
- **Egress:** no egress except the LLM allow-list (NFR-8).
- **Tests:** E2E demo storyline (TST-19); accessibility and DAST (TST-18) in CI.

Earlier decisions: hexagonal modular monolith with a separate `web` component (ADR-0001); FastAPI generating OpenAPI (ADR-0002).

Project constraint (from the product owner, not CVA-SPEC.md): all demo technology must be free to use (open source or free tier).
## Options
1. **Next.js (App Router), TypeScript strict, Tailwind, shadcn/ui, Recharts** (stack default).
   - Pros:
     - Native per-request nonce CSP via server rendering and middleware (SEC-52).
     - Radix-based shadcn/ui components are accessible (WCAG); Tailwind logical properties are RTL-ready.
     - Strict TypeScript, ESLint and Prettier (ENG-2); API types generated from OpenAPI.
     - Recharts covers the S5 and S6 charts.
     - The viewer is a plain image with highlight overlays, no PDF.js (SEC-83).
     - Large ecosystem with good Playwright and axe-core support.
     - All MIT, free.
   - Cons:
     - A Node server adds attack surface; Next.js had serious CVEs in 2025 (a middleware authorisation bypass and a critical React Server Components remote-code-execution flaw).
     - Telemetry must be disabled (NFR-8).
     - Recharts needs extra accessibility work.
     - App Router is more complex than needed.
2. **React SPA with Vite, TypeScript strict, TanStack Router and Query, Tailwind, shadcn/ui, Recharts; static files served by `proxy`.**
   - Pros: no Node server in production; same UI kit, accessibility and RTL; simple polling with TanStack Query; all MIT.
   - Cons:
     - A per-response nonce CSP needs the proxy to inject nonces into static files. The usual alternative (`script-src 'self'`) does not literally meet SEC-52's "nonce-based" wording.
     - Client-side rendering only.
3. **Server-rendered templates in FastAPI (Jinja2 + HTMX), server-side SVG charts.**
   - Pros: one language; nonce CSP is easy; very small frontend attack surface; no JS chart library.
   - Cons:
     - Interactive parts (scatter drill-down, finding-to-highlight navigation, tabs, polling) are harder.
     - ENG-2 strict typing barely applies.
     - UI moves into the backend image and the `web` component of §8.3 disappears.
     - Accessibility work is manual.
## Decision
Option 1: Next.js with the App Router, TypeScript in strict mode, Tailwind CSS, shadcn/ui (Radix primitives) and Recharts. It meets every CVA-SPEC.md §8.5 frontend constraint, it is the only option that meets SEC-52's nonce-based CSP without workarounds, and all components are free (MIT). It is the default in docs/architecture/stack-defaults.md, and no constraint gave a reason to depart from it.

Recorded rules:
- **Thin server:** the Next.js server holds no secrets and has no database, queue or object-store access. All data comes from `/api/v1` through `proxy` on the same origin (§8.3, SEC-53).
- **No authorisation in Next.js:** authorisation is never done in Next.js middleware or server components. The API enforces it for every request (SEC-16, SEC-17). The UI may hide controls by role for usability only.
- **Sessions:** the session cookie is set by the API only (SEC-14). The frontend sends the CSRF token on state-changing requests (SEC-15) and never stores tokens in `localStorage` or `sessionStorage`.
- **CSP:** a per-request nonce, with no `unsafe-inline` or `unsafe-eval` for scripts, plus the other SEC-52 headers. Rendered dynamic text is escaped by React; `dangerouslySetInnerHTML` is not used.
- **Viewer:** shows server-rendered page images from the API with highlight boxes overlaid. No PDF is ever loaded in the browser (SEC-83, FR-9-1).
- **Accessibility:** WCAG 2.1 AA. Every chart has a text or table alternative and ARIA labels. Severity is shown as colour + icon + text. Layouts use logical properties so they are RTL-ready (§13.1).
- **Typing and lint:** TypeScript `strict`; ESLint and Prettier; API types generated from the backend OpenAPI document (ENG-2).
- **No egress:** Next.js telemetry is disabled, and no fonts, scripts or images load from external CDNs (NFR-8).
- **Supply chain:** dependencies are pinned with a hash-locked lock file (SEC-60). Next.js and React security releases are applied promptly under the SEC-62 build gate. The image is minimal, non-root and read-only (SEC-64).
## Consequences
- Easier:
  - Accessible UI primitives and RTL support out of the box.
  - Native nonce CSP.
  - Typed API client from OpenAPI.
  - Strong E2E and accessibility tooling (TST-19).
  - One UI codebase for all screens S1–S10.
- Harder:
  - A second runtime (Node) to patch and scan. Next.js has a recent record of critical vulnerabilities, so security releases must be tracked actively.
  - Developers must follow the thin-server and no-middleware-authorisation rules; review checks them (ENG-12).
  - Recharts charts need extra accessibility work.
  - App Router conventions (server vs client components) add learning cost.
- Highlight overlays need quote positions on the page image. This depends on the PDF text extraction ADR providing text coordinates per page, and on M1 storing them.
## Affects
§8.3, §8.5, §13.1, §13.2, §13.3; FR-9-1; SEC-14, SEC-15, SEC-16, SEC-17, SEC-52, SEC-53, SEC-60, SEC-62, SEC-64, SEC-83; ENG-2, ENG-12; NFR-8; TST-18, TST-19. Related: ADR-0001, ADR-0002. Specs: no module specs exist yet (specs/ is empty); future specs that define screens (S1 login, S3 inbox, S4 review workspace with the §12.9 viewer, S5 benchmark, S6 scorecard, S10 audit log) follow these frontend rules. Also docs/standards/stack.md (frontend entry) and docs/standards/coding-standards.md (frontend lint and type settings).
