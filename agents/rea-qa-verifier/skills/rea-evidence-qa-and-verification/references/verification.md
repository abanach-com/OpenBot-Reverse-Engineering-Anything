# Evidence comparison and claim gates

Example claim. The two versions of a synthetic WASM fixture export the same typed renderer interface. Use static comparison, then check any separately declared visual behavior against comparable prerecorded fixture evidence.

Paths and uppercase ID placeholders below are illustrative. Substitute the exact supplied absolute REA-host path and the actual IDs returned by REA.

`inspect_wasm_artifact` arguments

```json
{
  "path": "/fixtures/renderer-v1.wasm",
  "detail": "summary"
}
```

`compare_wasm_interfaces` arguments

```json
{
  "left": {
    "kind": "retained-evidence",
    "evidence_id": "BEFORE_WASM_PARENT_ID"
  },
  "right": {
    "kind": "retained-evidence",
    "evidence_id": "AFTER_WASM_PARENT_ID"
  },
  "scope": "exports"
}
```

The WASM inspector requires caller-configured WABT 1.0.42. Retain both artifact digests and each exact export name, kind and signature. Ambiguous names, missing typed facets and incomplete producer coverage leave the claim unknown. The comparison's representation limit does not restore facts missing from producer Evidence.

For managed versions use `compare_managed_members` on complete authenticated records from `inspect_managed_members`. Qualify matching with declaring type, signature and available CIL structure. Treat tokens as build-local. For other retained families use a producer-compatible comparator and keep artifact changes separate from sample behavior changes.

Use `verify_reconstruction` with a caller-reviewed finite typed specification and canonical Evidence closure. Select the matching typed verifier from the connected schema or pinned upstream source. For each claim report its expected outcome, pass/fail/unknown result, evidence authority, observation boundary and unresolved items. A canonical bundle verifies identity and closure, while coverage depends on the supplied authorities, comparable facts and modalities. Never inflate an artifact comparison into a behavioral or global equivalence claim.

Sources. [inspect_wasm_artifact schema](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/src/contracts/wasm/wasmToolContracts.ts#L22), [compare_wasm_interfaces schema](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/src/contracts/wasm/wasmComparisonContracts.ts#L59), [compare_managed_members schema](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/src/contracts/managed/managedWorkflowToolContracts.ts), [verify_reconstruction schema](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/src/contracts/sessionToolContracts.ts#L207), and [REA evidence workflow guidance](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/.agents/skills/reverse-engineer-anything/references/evidence-workflows.md).

[OpenBot agent import documentation](https://github.com/nightly-labs/openbot/blob/main/docs/architecture/agents.md#agent-import).
