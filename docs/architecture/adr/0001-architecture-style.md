# ADR-0001: Architecture style
Status: Accepted        Date: 2026-12-18
## Context
CVA-SPEC.md §8.5 requires the architecture style to be decided by ADR. The choice must meet §8.1–8.2 (hexagonal layers, dependencies point inward only, pure domain), and the layer contracts must be checkable in CI (ENG-7). It must also support the runtime components in §8.3 (stateless `api`, separate `worker` and single `scheduler`) and the decisions in §8.4 (long-running work through the `JobQueue` port, fast snapshot/reset). It serves these design principles: DP3 (deterministic maths in domain code), DP5 (deployable inside the bank), DP6 (every external dependency behind a port, simulated ↔ production by configuration) and DP9 (deterministic, offline demo). Relevant NFRs: NFR-1, NFR-4 and NFR-7 (performance and install/reset on one demo laptop), and NFR-10 (graceful shutdown, job resumption). Features A (M1–M3) and B (M4–M6) are built in parallel by two developers and share contracts (§12.10).
## Options
1. **Modular monolith with hexagonal layers (ports and adapters), separate `api` and `worker` processes, layer contracts checked with import-linter** (stack default).
   - Pros: matches §8.1 exactly. import-linter enforces ENG-7, and the pure-domain rule that DP3 needs, in CI. Features A and B can be developed in parallel in one repo, joined by the §12.10 contracts. Runs on one laptop. No network hops between modules, which helps NFR-1/4; a single DB + object-store snapshot helps NFR-7. Ports allow simulated → `prod_*` by configuration (DP6, §10.5). Modules can be extracted into services later.
   - Cons: modules share one database, so only the import contracts keep module boundaries. `api` and `worker` share one image and dependency set, so the API image carries the PDF/OCR libraries: a larger image to scan. import-linter assumes a Python backend.
2. **Microservices, one per feature or module, each hexagonal internally.**
   - Pros: boundaries enforced at runtime; independent scaling per service.
   - Cons: contradicts §8.1, so it fails the §8.5 constraint. The §12.10 contracts would become network APIs. Keeping one append-only hash-chained audit log (SEC-20, DP8) would need distributed coordination. Many more containers on one laptop puts NFR-7 at risk. More internal traffic while internal TLS is only [P] (SEC-39). Much more to build.
3. **Layered (n-tier) monolith without ports.**
   - Pros: simplest to start; least indirection.
   - Cons: no port seam, so simulated and production adapters cannot be swapped by configuration (fails DP6, §10.5). The domain would depend on persistence (fails §8.2). Maths mixes with I/O (weakens DP3). Fails the §8.5 constraint.
## Decision
Option 1. CVA is one codebase, a modular monolith with hexagonal layers, as in §8.2: interfaces → application → domain, with ports and adapters. Dependencies point inward only. `domain` has no I/O and no framework imports. Modules M1–M6, ingestion and the platform layer are separate packages with set boundaries; cross-feature use goes only through the §12.10 shared contracts. The codebase runs as separate `api`, `worker` and `scheduler` processes (§8.3). Every external system is reached through a port that has `simulated_*` and `prod_*` adapters. CI checks the layer direction and module isolation with import-linter contracts (ENG-7). It is the only option that meets every §8.5 constraint.
## Consequences
- Easier: one build, one image, one database, one snapshot/reset (NFR-7). Fast in-process calls between modules (NFR-1, NFR-4). A single audit chain (SEC-20, DP8). Domain maths can be property-tested without I/O (DP3). Simulated ↔ production is a configuration change (DP6).
- Harder: module boundaries rely on the import-linter contracts and on code review, because there is no runtime isolation. The contracts must be written with the skeleton and kept up to date as modules are added. Sharing one database needs care to keep table ownership per module clear.
- `api` and `worker` share a dependency set unless the build later splits the images. This affects image size and image scanning (§17.10).
- Depends on the backend-language ADR choosing Python for import-linter. Another language needs an equivalent CI contract checker, and this ADR would then be superseded.
- Extracting a module into a service later is possible through its ports, but is not planned in this version.
## Affects
§8.1, §8.2, §8.3, §8.4; ENG-7, ENG-13; DP3, DP5, DP6, DP9; NFR-1, NFR-4, NFR-7, NFR-10; SEC-20, SEC-39, SEC-81. Specs: no module specs exist yet (specs/ is empty); every future specs/<module>/spec.md (M1–M6, ingestion, platform) must follow this layering. Also docs/standards/stack.md (architecture style entry).
