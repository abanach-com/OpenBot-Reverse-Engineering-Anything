# Compare two GraphQL SDL releases

Delta uses this [OpenBot](https://github.com/nightly-labs/openbot) exercise to check whether a GraphQL SDL candidate preserves backward compatibility for existing clients and saved operations. REA's `graphql-sdl-field-bindings-v1` profile checks single-snapshot field bindings and omits version comparison, enum value compatibility, arguments, and whole-operation validation. [REA GraphQL coverage](https://github.com/morluto/rea/blob/8d5f5d2300107dc734a1444529598befb9f52bad/docs/api-contracts.md#graphql-coverage-and-limits).

## Set up the offline tools

Prepare Node.js 22.18.0 or later, Python 3.10+, and the five MIT/0BSD npm packages once with lifecycle scripts disabled. All subsequent schema diffs and operation validations run offline without network access. [@graphql-inspector/core release](https://github.com/graphql-hive/graphql-inspector/releases/tag/release-1797335422438) · [graphql-js v17.1.0](https://github.com/graphql/graphql-js/releases/tag/v17.1.0).

```sh
npm install --prefix ../notes-graphql-tools --ignore-scripts --no-audit --no-fund @graphql-inspector/core@9.1.0 graphql@17.1.0
```

## Run the Notes exercise

Open Delta's `imported/` directory, which contains `compare_graphql.py` and the six files under `notes-graphql/`. Record the SHA-256 digests of the schemas and `notes-graphql/list-archived-notes.graphql`, then run each comparison with the baseline first.

```sh
sha256sum notes-graphql/*.graphql
python3 -IB compare_graphql.py --tools-dir ../notes-graphql-tools --operations notes-graphql/list-archived-notes.graphql notes-graphql/baseline.graphql notes-graphql/baseline.graphql
python3 -IB compare_graphql.py --tools-dir ../notes-graphql-tools --operations notes-graphql/list-archived-notes.graphql notes-graphql/baseline.graphql notes-graphql/added.graphql
python3 -IB compare_graphql.py --tools-dir ../notes-graphql-tools --operations notes-graphql/list-archived-notes.graphql notes-graphql/baseline.graphql notes-graphql/breaking.graphql
python3 -IB compare_graphql.py --tools-dir ../notes-graphql-tools --operations notes-graphql/list-archived-notes.graphql notes-graphql/baseline.graphql notes-graphql/dangerous.graphql
python3 -IB compare_graphql.py --tools-dir ../notes-graphql-tools --operations notes-graphql/list-archived-notes.graphql notes-graphql/baseline.graphql notes-graphql/root-changed.graphql
```

| Candidate | Expected `overall_status` | `@graphql-inspector/core` | `graphql-js` diff | Saved query errors |
| --- | --- | --- | --- | --- |
| `baseline.graphql` | `compatible` | `0` changes | `0` breaking, `0` dangerous | `0` |
| `added.graphql` | `non-breaking` | `3` `NON_BREAKING` (`Note.summary`, `Query.note`, `Query.note.id`) | `0` breaking, `0` dangerous | `0` |
| `breaking.graphql` | `breaking` | `2` `BREAKING` (`ENUM_VALUE_REMOVED`, `FIELD_ARGUMENT_ADDED`) | `2` breaking (`VALUE_REMOVED_FROM_ENUM`, `REQUIRED_ARG_ADDED`) | `2` (`ARCHIVED` missing, `limit` required) |
| `dangerous.graphql` | `dangerous` | `1` `DANGEROUS` (`ENUM_VALUE_ADDED` on `NoteStatus.PINNED`) | `1` dangerous (`VALUE_ADDED_TO_ENUM`) | `0` (operation validation misses this) |
| `root-changed.graphql` | `breaking` | `1` `BREAKING` (`SCHEMA_QUERY_TYPE_CHANGED`), `3` `NON_BREAKING` | `0` breaking (`findBreakingChanges` misses root switch when `Query` remains) | `0` (when `NotesQuery` still declares `notes`) |

Preserve the tool versions, input order, SHA-256 digests, and change lists together. A schema or operation syntax error, digest mismatch, or missing tool directory exits with status `2` and emits no JSON verdict, leaving compatibility unverified.

## Notes on tool behavior

- Operation validation alone passes `dangerous.graphql` because `ListArchivedNotes` still parses and validates, even though adding `NoteStatus.PINNED` can break exhaustive client `switch` handlers.
- When both `Query` and `NotesQuery` exist in the candidate, `graphql.findBreakingChanges` reports `[]` for `schema { query: NotesQuery }` ([graphql-js #5160](https://github.com/graphql/graphql-js/issues/5160)), while `@graphql-inspector/core` reports `SCHEMA_QUERY_TYPE_CHANGED`.
- Before accepting input-object or default-value claims on external schemas, review open upstream rule caveats such as [graphql-inspector #3035](https://github.com/graphql-hive/graphql-inspector/issues/3035).

## Review a release pair

Freeze SHA-256 digests for the earlier SDL, candidate SDL, and approved saved operations document before running `compare_graphql.py` with `--baseline-sha256`, `--candidate-sha256`, and `--operations-sha256`. Supply self-contained local files and keep network access disabled. Give Themis the ordered paths and digests so they can repeat the baseline self-comparison and inspect each changed declaration directly before reading Delta's conclusion.
