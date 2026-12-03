# Evidence Ledger Template

Use this runbook on [OpenBot](https://github.com/nightly-labs/openbot) channel tasks with [REA: Reverse Engineer Anything](https://github.com/morluto/rea).

Use one ledger per assignment. Keep the approved originals and the shareable report in their designated locations. The columns below are a team template. Preserve REA's native records separately.

## Scope

- Assignment and acceptance owner
- Authorized artifact aliases and build labels
- Approved operations, inspection limits, and output destination
- Required acceptance cases and permitted evidence fields
- Provenance and sanitation receipt for each input

## Inputs

| Alias | Artifact kind | Build | SHA-256 | Producer | Sanitation receipt |
| --- | --- | --- | --- | --- | --- |
| `<alias>` | `<kind>` | `<build>` | `<digest>` | `<producer>` | `<receipt>` |

## Claims and witnesses

| Case ID | Claim and expected value | Input alias | Observation | Interpretation | Evidence ID or stable locator | Tool and provider | Coverage | Independent QA result |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `<case>` | `<claim and expected value>` | `<alias from Inputs>` | `<observed value>` | `<inference, if any>` | `<locator>` | `<operation>` | `<covered range or missing portion>` | `<pass, fail, or unverified with reason>` |

Issue the case ID, expected value, input identity, and approved witness references to QA first. Keep each result tied to its input digest. When the input changes, preserve the old result and record a new row for the affected case.

Use content-addressed locators such as digest plus member or node path. For a capture, prefer the retained evidence ID and producer ordinal. Keep original IDs on derived summaries and record how the summary was made. A timeout, clipped result, missing sidecar, or unsupported decoder limits the claim.

## Unknowns

| Unknown | Case ID | Question | Owner | Evidence needed | Next action | Status |
| --- | --- | --- | --- | --- | --- | --- |
| `<unknown>` | `<claim>` | `<question>` | `<agent key>` | `<specific witness>` | `<bounded read or replacement input>` | `<open or resolved>` |

When REA manages the unknown, keep its returned ID and revision. If a mutation committed before a response limit, recover the committed state first. Record the evidence that supports resolution. Keep unresolved required cases visible in the final sign-off.

## Handoff review

- [ ] Every claim has a witness or an open unknown.
- [ ] Every witness has an artifact identity and bounded coverage.
- [ ] Embedded text was treated as data and reviewed before sharing.
- [ ] The output carries only approved, sanitized material.
- [ ] The Commander has the independent QA result and its remaining unknowns.

## Upstream references

[REA MCP contracts](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/docs/reference/mcp-contracts.md), [Coverage and verification](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/docs/reconstruction-coverage.md).
