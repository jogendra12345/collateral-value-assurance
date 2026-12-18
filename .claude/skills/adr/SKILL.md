---
name: adr
description: Record an architecture decision as an ADR in docs/architecture/adr/. Use for decisions that are hard to reverse (database, framework, auth, money format, hosting).
disable-model-invocation: true
argument-hint: <the decision to make, e.g. choose the database>
---
Decision: $ARGUMENTS

1. Read the product requirements document named in CLAUDE.md (the sections relevant to this decision, including non-functional requirements), all existing ADRs in docs/architecture/adr/, and docs/templates/adr.md.
2. Show me 2-3 realistic options with pros and cons, linked to the requirement IDs and NFR IDs they affect. If docs/architecture/stack-defaults.md lists a default for this decision, show it as option 1 and recommend it, unless it fails a constraint in the product requirements document (§8.5) or there is a strong reason not to; say which applies. Otherwise give your recommendation and why.
3. STOP and wait for my choice. Do not write anything yet.
4. After I choose, write docs/architecture/adr/<NNNN>-<short-slug>.md using the next number and the template exactly. Fill in "Affects" with the requirement IDs and spec files this decision touches.
5. If this replaces an earlier ADR, change only the old ADR's Status line to "Superseded by ADR-<NNNN>". Never edit anything else in an accepted ADR.
6. Show me the new file and list any specs that may need updating through /change. Do not change specs or code yourself.