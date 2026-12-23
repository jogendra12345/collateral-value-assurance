# Database standard
Rules for simple, sound tables in PostgreSQL (WF-005). Use them when designing, before writing a migration.
CVA-SPEC.md §9 and the ADRs (ADR-0003, ADR-0014) are the sources and win over this file. Change it only through /change.

Every rule here is **[Important]** in review (REVIEW.md).

## Tables
- Create only tables found in CVA-SPEC.md §9 or an accepted ADR (for example `audit_chain_head`, ADR-0014). Any other table needs a spec change first.
- Follow the §9 conventions: `id` (UUID), `created_at`, `updated_at`, `created_by`, `updated_by`, and `version` on every mutable business table.
- One table holds one kind of thing. Table and column names are singular and match §9.

## Reference data
- Each kind of reference data has one home, for example one `district` table that every other table links to. Never copy its name or label into another table.
- No shared lookup table that mixes unrelated kinds: the database could not stop a wrong link.
- A short fixed list from the spec (for example `valuation.status`) is a text column with a check constraint, not a table.

## Relationships
- Every link is a real foreign key with a chosen delete rule. The default is `RESTRICT`, because business records are never hard-deleted (§9).
- No circular links, and no links or columns "just in case".
- Use a many-to-many table only when the spec needs one.

## Integrity
- Money is `numeric(18,2)` in QAR and areas are `numeric(14,2)` in sqm with an explicit area basis. Never floating point (ADR-0003).
- Times are stored with a time zone, in UTC.
- Columns are `NOT NULL` unless the spec allows a missing value.
- Use unique and check constraints for rules the database can hold.
- Use JSONB only for fields §9 calls structured, never to avoid designing a column.
- Store each fact once, unless §9 says otherwise.

## Indexes
- Index foreign keys, and the columns that existing queries filter or sort on.
- Add no index for a query that does not exist yet.

## Views
- Add a view only for a read used in more than one place.
- Views are read-only and hold no valuation arithmetic.

## Functions and triggers
- Use them only to protect data, such as the append-only audit triggers (ADR-0014).
- Business rules and calculations stay in `domain/`.

## Approval
- A change to tables, views or functions starts with a small table diagram in the change record: tables, key columns and links.
- The diagram is approved together with the spec, before any migration is written.
