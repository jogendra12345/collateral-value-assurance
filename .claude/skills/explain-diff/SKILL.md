---
name: explain-diff
description: Walk a tech reviewer through a code change in plain language, apply the 10 review checks against our standards, and record the review in the change record. Does not change code.
disable-model-invocation: true
argument-hint: <feature ID (F-xxx) or pull request number>
---
Target: $ARGUMENTS

Do not change any code or tests. Only the Review section of the change record may be written, and only in step 8.

1. Find the change: for a pull request number use its diff; for F-xxx find the change record with that estimate ID and diff its branch against main. List the files changed.
2. Decide if human review is required: read the feature's row in docs/plan/estimates.csv. Required if risk = yes or new = yes, or if the diff changes the database structure or adds a dependency. Otherwise say "optional (review 1 change in 5)". Say which rule applied.
3. Read the related specs/<capability>/spec.md, docs/standards/coding-standards.md, docs/standards/stack.md and REVIEW.md.
4. Walkthrough: file by file, explain in plain language what each changed part does, for someone who knows programming but not this language. Briefly explain any language- or framework-specific syntax.
5. Apply the 10 checks. For each give OK, LOOK HERE or QUESTION, with file:line and a one-line reason. Mark any REVIEW.md "Important" item clearly.
   1 Scope: only what the feature needs was changed
   2 Structure: logic sits where stack.md and the ADRs say
   3 Readability: clear names, short functions
   4 Duplication: no copied logic
   5 Error paths: failures are handled, not ignored
   6 Data access: every route checks role and record access per SPEC §4.1 / SEC-17; the user comes from the session
   7 Hard-coded values: limits, thresholds and URLs come from configuration (SPEC DP4)
   8 Leftovers: no commented-out code, debug output or unlinked TODOs
   9 New dependencies: each has a reason in the change record
   10 Test quality: the tests would fail if the feature broke
6. List 3 to 5 questions the reviewer should ask.
7. STOP. Answer the reviewer's questions. Do not fix anything.
8. When the reviewer says "approved" or "changes requested: ...", add a "## Review" section to the change record: reviewer name, date, verdict, issues. If changes are requested, remind them that fixes go through /change, or a no-spec-change pull request if the spec was already right.