# Prerecorded diagnostics and process comparisons

Example case. A self-authored previewer exited during a normal image-open fixture step. Check whether both supplied reports refer to the same build and classify only the recorded stop. Use the recorded observation to file a release regression.

Paths and uppercase ID placeholders below are illustrative. Substitute the exact supplied absolute REA-host path and the actual IDs returned by REA.

`inspect_apple_ips` arguments

```json
{
  "path": "/fixtures/previewer-sanitized.ips"
}
```

Apple crash parsing handles bug type 309. A stackshot or truncated record cannot establish a crash in this analysis. An optional `join_path` may reference the supplied Mach-O build for a static address join when image UUID and architecture match. Keep unsymbolicated frames and unavailable ranges open.

`compare_process_captures` arguments

```json
{
  "left": {
    "kind": "retained-evidence",
    "evidence_id": "BEFORE_PROCESS_EVIDENCE_ID"
  },
  "right": {
    "kind": "retained-evidence",
    "evidence_id": "AFTER_PROCESS_EVIDENCE_ID"
  }
}
```

Use the original retained process Evidence IDs. Compare compatible existing recordings with the same case, initial fixture state, platform and observation boundary. Limit interpretation to the reviewed exit/lifecycle evidence. Historical process IDs are scoped to their recordings. Different observer timing or a gap in either journal leaves timing and causality unknown. Ask for an existing sanitized recording when required source events are missing.

Sources. [inspect_apple_ips schema](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/src/contracts/native/binaryDiagnosticsToolContracts.ts#L341), [compare_process_captures schema](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/src/contracts/processComparisonContracts.ts), and [REA evidence workflows](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/.agents/skills/reverse-engineer-anything/references/evidence-workflows.md).

[OpenBot agent import documentation](https://github.com/nightly-labs/openbot/blob/main/docs/architecture/agents.md#agent-import).
