# Review rules
Reviews check code against docs/standards/coding-standards.md, docs/standards/stack.md
and the related spec.

## Important (must be fixed before merge)
- An entry point without a sign-in or permission check
- A user or tenant data query not limited as the project's access rule in stack.md requires
- Input not validated on the server side
- A secret, password or token in code or logs
- Money stored or calculated as a floating-point decimal
- A requirement ID with no test, or a test that cannot fail
- Code doing something the spec does not say
- A skipped, deleted or weakened test
- A violation of a rule in stack.md marked Important

## Nit (fix if easy)
- Unclear names, long functions, duplicated logic
- Hard-coded values that belong in the constants location
- Leftovers: commented-out code, debug output, unlinked TODOs

## Skip
- Formatting and style enforced by the formatter and linter
- Lock files and generated files