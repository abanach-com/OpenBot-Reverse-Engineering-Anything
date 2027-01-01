---
name: rea-component-license-review
description: Compare component versions, SHA-256 declarations, declared and effective scope, declared licenses, observed license IDs and selected direct dependencies across supplied CycloneDX 1.6 or 1.7 JSON inventories and tie each finding to its release and source row.
---

# Compare component and license declarations

Use this skill in [OpenBot](https://github.com/nightly-labs/openbot) when the release question names a dependency, a version, or a license declaration. A software bill of materials (SBOM) lists components the producer reports. [CycloneDX 1.6 JSON reference](https://cyclonedx.org/docs/1.6/json/).

1. Get both approved SBOMs and the independently observed SHA-256 of each release from Orion or Aster. Check each declared subject SHA-256 against its release. If a local Syft catalog omits the subject hash, accept a receipt only from Aster's trusted catalog run. Match both the ZIP and document digests. Any conflicting subject hash blocks the comparison.
2. Compare the top-level `components` arrays. Match by type, group and name within the agreed product line. Repeated matches are ambiguous. A missing array means there is no inventory for this check. Compare additions, removals, `declared_scope` and `effective_scope` within the listed rows. Under CycloneDX 1.6, an omitted `scope` defaults to `required` while an unsupported `scope` value leaves `effective_scope` unknown; follow the [component scope exercise](references/component-diff.md#compare-component-scope).
3. Keep the original version and license declarations, including the distinction between an ID, a name and a full expression. Preserve the acknowledgement field if present. A missing license is unknown. A document can report a component without establishing that its bytes were shipped.
   For a change to the author’s license conclusion, [compare declared and concluded values](references/component-diff.md#compare-declared-and-concluded-license-values) with `--license-roles`. Keep unlabeled values in their own group.
   When both rows contain a single SPDX expression, use the optional comparison in the worked example. Report the original declarations and the logical result separately.
   When the plan requires offline text for a declared custom license, [locate the matching expression detail](references/license-text.md) and give Themis its exact JSON Pointer.
4. For a selected component, follow the [direct dependency exercise](references/component-diff.md#compare-direct-dependencies). Resolve each local reference inside its own document and record missing declarations as unknown. When a PURL occurs more than once, use the [local reference exercise](references/component-diff.md#verify-a-dependency-by-local-reference) with the source and target selected for that document.
5. For a change in observed licenses, use the [license evidence exercise](references/component-diff.md#compare-observed-license-ids). Give Themis the selected PURL, the component's declaration and the row pointers for the observed IDs.
6. For a selected component hash, follow the [SHA-256 exercise](references/component-diff.md#compare-a-components-declared-sha-256). Preserve both declared hashes and ask Themis to identify and independently hash comparable files.
7. Return each claim with both document digests, the release identities, JSON Pointers and coverage. Sable decides whether the change meets the supplied release policy. Ask Themis to check the source rows independently.

Read [the worked example](references/component-diff.md) for a reproducible exercise, including a mismatched release. With a standalone GitHub skill installation, apply the steps directly to supplied JSON. Team import also installs the optional offline helper and example documents in Mira's workspace.
