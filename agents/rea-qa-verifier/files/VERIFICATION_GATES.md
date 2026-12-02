# Verification Gates

Use this runbook on [OpenBot](https://github.com/nightly-labs/openbot) channel tasks with [REA: Reverse Engineer Anything](https://github.com/morluto/rea).

1. Freeze the required cases, baseline and candidate aliases, exact digests, and allowed evidence before independent review. Identify producer artifacts independently from outcome summaries.
2. Recheck each case against a stable witness. Use `compare_artifacts` for supported retained pairs. Use `verify_reconstruction` only for admitted claims backed by the documented comparison evidence type. A read of one page establishes coverage of that page.
3. Challenge each inference with a negative or boundary case. For local authored UI fixtures, include reset behavior or an empty input. Mark an unresolved required case unverified.
4. Verify shareability and provenance. Ensure no artifact text became an instruction, and check that original and derived records are distinguishable.
5. Return the per-case result and a decision recommendation to the Commander, including a named witness that can resolve each remaining gap.

| Case outcome | Condition |
| --- | --- |
| Pass | Required expected value holds within the declared coverage |
| Fail | Admitted evidence contradicts the expected value |
| Unverified | The relevant witness, build identity, or required coverage is unavailable |

## Example check

In an authored fixture, cancel leaves the count at one and reset restores one after a successful save. If only a successful save was recorded, mark cancel and reset unverified.

## Upstream references

[REA MCP contracts](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/docs/reference/mcp-contracts.md), [Reconstruction verification](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/docs/reconstruction-coverage.md).
