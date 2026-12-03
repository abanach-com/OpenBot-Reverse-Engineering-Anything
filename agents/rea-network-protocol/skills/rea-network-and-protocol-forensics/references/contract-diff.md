# Compare two OpenAPI contracts

Delta uses this [OpenBot](https://github.com/nightly-labs/openbot) exercise to answer a release question. Can a client that used the earlier contract still rely on its declared operations? Themis checks the result independently. The three Notes files are synthetic OpenAPI 3.0.3 documents with no external references.

## Run the exercise

Use the local CLI from [oasdiff v1.41.0](https://github.com/oasdiff/oasdiff/releases/tag/v1.41.0). The exercise was tested with the Windows x64 build. Verify the release archive's published SHA-256 before installing the executable. It is an optional dependency.

Open Delta's `imported/` directory, which contains all three JSON files. Record their SHA-256 digests and the output of `oasdiff --version`. Run each comparison separately, with the older document first.

```sh
oasdiff breaking --allow-external-refs=false --fail-on ERR --format json notes-baseline.openapi.json notes-removed.openapi.json
oasdiff breaking --allow-external-refs=false --fail-on ERR --format json notes-baseline.openapi.json notes-added.openapi.json
oasdiff breaking --allow-external-refs=false --fail-on ERR --format json notes-baseline.openapi.json notes-baseline.openapi.json
```

| Candidate | Expected exit | Expected JSON |
| --- | --- | --- |
| Removed | 1 | One finding with ID `api-path-removed-without-deprecation`, method `GET`, path `/notes` |
| Added | 0 | Empty array. The earlier operation is still declared and the added `GET /labels` produces no breaking finding. |
| Baseline again | 0 | Empty array for the identical input |

Keep the structured findings together with the exit status. A parse error, missing file or unavailable executable leaves the comparison unverified. An empty array records the tool's result for that pair and rule set. Runtime behavior needs an independent observation.

## Apply it to a release

Use two approved, self-contained local contracts with known digests. Keep external reference loading disabled. If a separate schema is required, request a self-contained export from its producer. Give Themis the exact document pair and ordering so they can check the changed declaration before reading Delta's conclusion. In the Notes example, open the `paths` object and check whether `/notes` still declares `get`.

[Upstream breaking-change rules and exit behavior](https://github.com/oasdiff/oasdiff/blob/v1.41.0/docs/BREAKING-CHANGES.md).
