# Package inventory and release metadata

Check whether a supplied pair of synthetic release packages includes the expected package manifest. For an eligible archive first select the supplied file with `open_binary` and confirm the binding with `binary_session`. Use a sanitized package staged for this review.

Paths and uppercase ID placeholders below are illustrative. Substitute the exact supplied absolute REA-host path and the actual IDs returned by REA.

`inspect_artifact` arguments

```json
{
  "detail": "summary"
}
```

`inspect_analysis_view` arguments

```json
{
  "source": {
    "kind": "retained-evidence",
    "evidence_id": "PARENT_EVIDENCE_ID"
  },
  "view": {
    "kind": "inventory",
    "collection": "occurrences",
    "logical_paths": [
      "package.json"
    ],
    "offset": 0,
    "limit": 10
  }
}
```

`compare_artifacts` arguments

```json
{
  "left": {
    "kind": "retained-evidence",
    "evidence_id": "LEFT_PARENT_ID"
  },
  "right": {
    "kind": "retained-evidence",
    "evidence_id": "RIGHT_PARENT_ID"
  }
}
```

Compare complete parents in the same REA session or separately retained, reviewed Evidence files. Report the exact logical paths and occurrence identities. The `.` occurrence is the outer container. A missing row on a restricted page cannot establish an absent file.

For .NET use `inspect_managed_artifact` with an explicit `path` for assembly identity, MVID and framework metadata. For APK, check the installed JADX provider and use `inspect_android_package` with `path` and summary delivery. Its declaration view supports targeted component or manifest rows, with partial declaration coverage reported separately. For a supplied Apple bundle use `open_bundle_resources` with `path`, then `inspect_plist`. Export approved review Evidence before closing the session. Avoid package execution, broad extraction and formats that would mount a host volume.

Sources. [inspect_artifact schema](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/src/contracts/artifactToolContracts.ts#L83), [compare_artifacts schema](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/src/contracts/artifactComparisonContracts.ts), [inspect_managed_artifact schema](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/src/contracts/managed/managedToolContracts.ts#L50), [inspect_android_package schema](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/src/contracts/android/androidToolContracts.ts#L65), [open_bundle_resources schema](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/src/contracts/native/nativeToolContracts.ts#L160), and [REA static artifact guidance](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/.agents/skills/reverse-engineer-anything/references/native-and-artifacts.md).

[OpenBot agent import documentation](https://github.com/nightly-labs/openbot/blob/main/docs/architecture/agents.md#agent-import).
