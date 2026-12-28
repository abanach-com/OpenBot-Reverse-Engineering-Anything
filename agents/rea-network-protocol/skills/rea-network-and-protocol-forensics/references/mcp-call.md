# Check one saved MCP tool call across two releases

Delta can use this [OpenBot](https://github.com/nightly-labs/openbot) exercise when a release changes the arguments that an MCP tool accepts. Compare the same saved client request against the named tool in each catalog. All three inputs are local JSON files. The check reads declarations without invoking a tool or connecting to a server. [MCP tool contracts, 2025-11-25](https://github.com/modelcontextprotocol/modelcontextprotocol/blob/38c84e9f93ad191d9eb26d92b945d17bd0efcaf3/docs/specification/2025-11-25/server/tools.mdx).

## Run the Notes example

Prepare Python 3 and `jsonschema==4.26.0` in an approved environment before the offline session. The package can also be installed from a prepared local wheel directory with `python -m pip install --no-index --find-links WHEEL_DIRECTORY jsonschema==4.26.0`. Run the following in Delta's imported workspace. [Validator release](https://github.com/python-jsonschema/jsonschema/releases/tag/v4.26.0).

```sh
python check_mcp_call.py notes-mcp/baseline.json notes-mcp/candidate.json notes-mcp/call.json
```

The saved call names `notes_find` and supplies `query` and `format`. Both catalogs require `query`. The candidate also declares `"dependentRequired": {"format": ["locale"]}`. The command exits with **1** and reports `regression-for-call`, with the rejecting rule at `/result/tools/0/inputSchema/dependentRequired`. Only the candidate rejects the archived arguments. [Conditional property requirements](https://json-schema.org/draft/2020-12/json-schema-validation.html#section-6.5.4).

| Control | Expected result |
| --- | --- |
| Supply the baseline catalog in both positions and keep the original call | Both accept, exit 0 |
| Add `"locale": "en"` to `params.arguments` in a copy of the call | Both accept, exit 0 |
| Remove `format` from a fresh copy, leaving only `query` | Both accept, exit 0 |
| Use the candidate as baseline with the original call | Earlier acceptance is unverified, exit 2 |

## Review another release

Obtain the approved SHA-256 values for both complete, single-page catalog responses and the sanitized call. Check the hashes against the report before using the verdict. The required evidence is a unique matching tool name in each catalog and an explicit `params.arguments` object. The three JSON-RPC IDs belong to separate exchanges. They can differ. The report gives the selected schema pointers and omits the argument values.

The exercise supports flat object schemas with string properties, `required`, `dependentRequired`, and boolean `additionalProperties`. It accepts an explicit JSON Schema 2020-12 dialect or the MCP default, plus title and description annotations. Each file may contain up to 1 MiB of UTF-8 JSON. Other schema features, including references, leave the comparison unverified. A missing file, ambiguous tool, incomplete page or invalid schema also yields exit **2**. A validator setup failure leaves the case unverified.

Themis independently reads the original request and both declarations, repeats the baseline control and checks the rule pointer. One passing call establishes acceptance only for those saved arguments. Any claim about deployed behavior needs separate evidence.
