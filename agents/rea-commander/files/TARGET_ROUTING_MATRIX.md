# Target Routing Matrix

Use this runbook on [OpenBot](https://github.com/nightly-labs/openbot) channel tasks with [REA: Reverse Engineer Anything](https://github.com/morluto/rea).

Assign by the decision being made. Each task has one owner. A supporting role supplies a separate witness and returns it to that owner. The Commander accepts specialist work and records the final disposition.

| Decision or input | Primary owner | Evidence to return |
| --- | --- | --- |
| Scope, task assignment, unknowns, final disposition | `rea-commander` | Intake record, claim ledger, and sign-off |
| Local executable imports or bounded DTB inventory | `rea-binary-decompiler` | Module or node declarations with stable locators |
| Archive, managed package, APK, or Apple bundle metadata | `rea-static-artifacts` | Selected members and normalized metadata |
| Supplied ASAR or SPA module and route declaration | `rea-web-electron` | Route or export map with source locators |
| Existing crash report or recorded native UI transition | `rea-dynamic-runtime` | Observation order, build, and capture coverage |
| Sanitized traffic or supplied schema compatibility | `rea-network-protocol` | Bounded observation-versus-contract table |
| Signature, hardening, and policy shareability | `rea-security-exposure` | Policy outcomes and evidence for each decision |
| Component versions and license declarations in supplied release SBOMs | `rea-component-inventory` | Two document hashes, matching release hashes, source rows and outstanding declarations |
| Authored web or desktop fixture | `rea-environment-builder` | Original fixture, requirements, coverage, and gaps |
| Evidence integrity or independent acceptance | `rea-qa-verifier` | Per-case pass, fail, or unverified with locators |

For mobile and native signing, artifact owners supply the selected member or executable identity and the release auditor owns the signing conclusion. For web compatibility, the Web & Electron Analyst owns static declarations and the Network & Protocol Analyst owns the source capture facts. For a clean-room handoff, the Commander sends behavioral requirements to the Environment Builder and assigns independent QA against the frozen acceptance cases.

Before routing, check the exact input type and the provider support matrix. Mark work awaiting a sanitized input or an approved parser as unverified. Keep the assigned destination and next witness in the ledger.

## Upstream references

[REA supported targets](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/docs/reference/supported-targets.md), [REA MCP contracts](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/docs/reference/mcp-contracts.md).
