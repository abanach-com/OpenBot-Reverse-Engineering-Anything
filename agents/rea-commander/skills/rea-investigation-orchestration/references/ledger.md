# Evidence bundle and residual questions

For an example release comparison, the Windows build declaration is present and the matching Linux build was not supplied. Record an independent open Linux coverage question. Select the intended session scope before registering it, because the active target digest or null determines Unknown scope.

Paths and uppercase ID placeholders below are illustrative. Substitute the exact supplied absolute REA-host path and the actual IDs returned by REA.

`record_unknown` arguments

```json
{
  "domain": "release-compatibility",
  "question": "Which minimum runtime version does the supplied Linux release declare?",
  "severity": "medium",
  "required_authority": "shipped-artifact",
  "required_confidence": "observed",
  "required_environment": null,
  "recommended_probes": [
    {
      "operation": "inspect_elf_dependencies",
      "rationale": "Read runtime dependency metadata from the matching supplied Linux release."
    }
  ],
  "relationships": []
}
```

`export_evidence_bundle` arguments

```json
{
  "path": "/review/fixture-release-r2.evidence.json"
}
```

`compare_bundles` arguments

```json
{
  "left_bundle_path": "/review/fixture-release-r1.evidence.json",
  "right_bundle_path": "/review/fixture-release-r2.evidence.json"
}
```

Use a fresh destination in an approved local review directory. Export writes the entire session, so export only from an investigation containing sanitized, shareable inputs. `import_evidence_bundle` takes `path`, checks canonical IDs and merges records atomically. An Unknown embedded as text in an Evidence record stays text. Bundle membership changes describe evidence changes. When comparable measurements exist, `record_pairs` specifies one-to-one pairs of actual left and right IDs.

For `update_unknown`, retain the immutable question and scope, submit the current revision plus the full mutable state, and cite Evidence supporting the disposition. `verify_unknown_resolution` takes `unknown_id` and checks the revision chain against the required authority, confidence and environment. A withdrawn or out-of-scope item supplies no proof. Use `correlate_static_and_runtime` only with explicit reviewed mappings between compatible existing comparisons. Record correlations as cochange.

Sources. [record_unknown schema](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/src/contracts/sessionToolContracts.ts#L219), [update_unknown schema](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/src/contracts/sessionToolContracts.ts#L225), [compare_bundles schema](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/src/contracts/sessionToolContracts.ts#L183), [correlate_static_and_runtime schema](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/src/contracts/sessionToolContracts.ts#L201), and [REA evidence workflows](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/.agents/skills/reverse-engineer-anything/references/evidence-workflows.md).

[OpenBot agent import documentation](https://github.com/nightly-labs/openbot/blob/main/docs/architecture/agents.md#agent-import).
