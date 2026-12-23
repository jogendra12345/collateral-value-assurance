---
name: change
description: Make any behaviour change spec-first - new feature, changed rule, or rename. Updates specs before code and keeps all docs in sync.
disable-model-invocation: true
argument-hint: <what should change>
---
Change: $ARGUMENTS

1. Read CLAUDE.md rules, the product requirements document named in CLAUDE.md (only the relevant sections), the related specs/<capability>/spec.md, related ADRs in docs/architecture/adr/, docs/standards/coding-standards.md, docs/standards/stack.md and docs/templates/change.md.
2. Get my initials by running `git config user.initials`. If it is empty, STOP and ask me to set it (`git config user.initials XX`). Create docs/changes/CHG-<initials>-<NNN>-<short-slug>.md from the template with Status: Proposed, where NNN is the next number after the highest existing CHG-<initials>- record (start at 001).
3. Update specs/<capability>/spec.md (create it from docs/templates/spec.md if it does not exist; update the product requirements document named in CLAUDE.md if a product rule changes). Add a line to the spec's Change log. If tables, views or functions change, add a small table diagram to the change record, following docs/standards/database.md. Show me the diff.
4. If the change needs a big or hard-to-reverse decision, say so and stop: I will run /adr first.
5. STOP until I reply "approved". Then set the change record to Status: Approved.
6. Write failing tests named with the requirement ID, then the code following the coding standards and stack.md, then run the tests until they pass.
7. Update any other affected docs (README, API, data model).
8. Ask the reviewer agent to compare the code and tests with the spec. Fix real gaps. Then run the tester agent and, after it, the code-reviewer agent (specs/workflow/spec.md); fix Important findings and run both again, at most two rounds. A hook checks this once the record is Done.
9. Fill in Tasks and Proof in the change record, set Status: Done, and add the feature's estimate ID (F-<initials>-<NNN> from docs/plan/estimates.csv). Show me: files changed, test command and its output.