# Find offline text for a declared LicenseRef

In [OpenBot](https://github.com/nightly-labs/openbot) TASK-05, Mira checks a selected license expression when the release plan requires the text of a custom license to be available offline. CycloneDX 1.7 can associate an identifier with embedded text, a URL, or both. Several detail records can use the same identifier. [CycloneDX 1.7.2 schema](https://github.com/CycloneDX/specification/blob/349314a9d7671d7d2ca5b711a725f49a73979da6/schema/bom-1.7.schema.json#L1582-L1624).

## Run the four cases

Use the following command in Mira's workspace. The supplied synthetic inventory has four components with the same declared expression, `MIT OR LicenseRef-Notes-Demo`. The digest below belongs to the example release described in the inventory.

```sh
for i in 0 1 2 3; do
  python -IBS imported/compare_components.py --license-text imported/notes-license-text.cdx.json \
    "/components/$i/licenses/0" LicenseRef-Notes-Demo \
    --release-sha256 1d40ba1f482b4a9b812b0ee6fe4d5f783c1d3de81fc2cbf12f1c466ece9c5c1e
done
```

| Component index | Detail in the selected expression | Expected status |
| --- | --- | --- |
| 0 | Exact identifier with plain text and a URL | `present`, 26 UTF-8 bytes |
| 1 | Same text under a different identifier | `no-matching-detail` |
| 2 | Exact identifier with a URL alone | `url-only` |
| 3 | Expression details omitted | `no-matching-detail` |

For supplied material, start with a schema-checked CycloneDX 1.7 JSON document and a checked SPDX expression. Use the independently observed release digest. Locate the component and declared license row afresh in each document. The helper looks for the exact local identifier as a term in that row. It inspects only its expression details and makes no network requests.

## Review the evidence

Read `license_text.status` from the JSON report. A successful read can report missing text. Exit 2 indicates a command or document error. The report binds each finding to a document digest and a JSON Pointer. For each matching detail it gives a status. One nonblank plain-text attachment is sufficient for `present`; inspect all matches when several texts exist. Encoded attachments and other media types can require further review and yield `unknown`. An empty attachment or a detail without text cannot establish presence.

Themis independently opens the indicated row, checks the exact identifier and reads the JSON string at the reported content pointer. Encode that string as UTF-8 with its original whitespace and compare its byte length and SHA-256. In row 0 the trailing newline is part of the 26 bytes. Sable applies the release plan to the result. A URL alone or a confirmed missing match leaves an offline-text requirement unmet. An unsupported read needs more evidence. The check establishes availability of the supplied text. Its legal meaning and inclusion in the distributed application require separate review.
