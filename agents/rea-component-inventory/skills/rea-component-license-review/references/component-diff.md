# Compare the TASK-05 inventories

In [OpenBot](https://github.com/nightly-labs/openbot), ask Orion for the two archive digests printed by the TASK-05 generator. Aster can also read the SHA-256 from the identity of each archive in [REA](https://github.com/morluto/rea). The sample SBOMs declare a fictional renderer and formatter. Both refer to the tiny text packages used by the exercise.

From Mira's workspace, replace the two digest placeholders with the actual SHA-256 values.

```sh
python imported/compare_components.py imported/baseline.cdx.json imported/candidate.cdx.json --baseline-sha256 BASELINE_DIGEST --candidate-sha256 CANDIDATE_DIGEST
```

| Component | Baseline | Candidate | Expected finding |
| --- | --- | --- | --- |
| sample-renderer | 1.0, MIT | 1.1, Apache-2.0 | Version and license declaration changed. The relevant row is `/components/0` in both files. |
| sample-formatter | Absent from the list | 1.0, license omitted | Added declaration at candidate `/components/1`. Its license is unknown. |

Swap the two digest arguments without swapping the documents. The helper should reject the mismatched baseline before producing a comparison. With real input, preserve both release hashes and both document hashes. Ask the owner for a corrected SBOM when the binding fails.

The helper compares top-level component declarations. It leaves nested components, dependency relationships, document authenticity, package inclusion and license interpretation outside its coverage. Named licenses and SPDX expressions retain their original wording. [CycloneDX 1.6 schema](https://cyclonedx.org/docs/1.6/json/).
