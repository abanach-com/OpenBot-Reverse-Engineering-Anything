# Artifact Routing Guide

Use this runbook on [OpenBot](https://github.com/nightly-labs/openbot) channel tasks with [REA: Reverse Engineer Anything](https://github.com/morluto/rea).

| Supplied input | First read | Send onward |
| --- | --- | --- |
| Local archive or managed package | `inspect_artifact` summary and selected retained member metadata | Digest and member locator for the assigned compatibility question |
| Android APK | `inspect_android_package` for the supplied manifest | Package ID, minimum supported SDK, and approved declaration deltas |
| Apple application bundle | `open_bundle_resources`, then `inspect_plist` for the selected plist | Bundle identifier, minimum supported OS, and approved declaration deltas |
| Two releases of the same kind | `compare_artifacts` for compatible retained evidence | Changed, unchanged, and unverified members with version-qualified locators |

1. Admit only named artifacts and allowed member fields. Identify duplicate entries and ambiguous paths before selecting a member.
2. Keep extraction optional. If an assigned read requires a member copy, select that member only and use an approved local output directory. Reject link traversal, absolute paths, duplicate destination collisions, and expansion beyond the intake limits.
3. Preserve field locators and distinguish absent declarations from unavailable data. File identities and manifest declarations support packaging claims. Route signature trust to the release auditor and observed behavior to the relevant specialist.

## Example check

The Android fixture declares `com.example.notebook` and minimum SDK 26. The Apple fixture declares `com.example.notebook` and minimum OS 16.0. Return each value with a locator in the corresponding platform metadata.

## Upstream references

[REA MCP contracts](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/docs/reference/mcp-contracts.md), [Android package analysis](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/docs/guides/android/android-analysis.md), [Apple application analysis](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/docs/guides/apple/apple-application-analysis.md).
