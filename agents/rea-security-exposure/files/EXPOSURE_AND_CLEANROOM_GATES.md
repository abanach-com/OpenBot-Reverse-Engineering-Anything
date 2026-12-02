# Exposure and Clean-Room Gates

Use this runbook on [OpenBot](https://github.com/nightly-labs/openbot) channel tasks with [REA: Reverse Engineer Anything](https://github.com/morluto/rea).

## Release evidence

- [ ] The baseline and candidate are the approved versions, with exact digests.
- [ ] The applicable signing and hardening rules are explicit. Each row says pass, fail, unverified, or not applicable and includes a locator.
- [ ] A certificate table or embedded signing record is reported as present or absent within parser coverage. Trust remains unverified unless separately supported by approved verification evidence.
- [ ] Static fuses, hardening settings, or package metadata use the selected artifact witness. Missing or omitted probes stay visible.
- [ ] The report shares no raw exposed values. For suspected sensitive input, return its alias and issue category and request an approved sanitized replacement.

## Clean-room handoff

- [ ] The builder receives observable behavioral requirements, fixture acceptance cases, and only the approved sanitized evidence.
- [ ] The builder's inputs exclude disassembly, bundled source, proprietary assets, and raw captures from the target.
- [ ] Assets, presentation, synthetic data, and state fixtures are independently authored. Where behavior is unclear, record the unknown and test the agreed visible outcome.
- [ ] Independent QA checks the handoff contents and each acceptance case. The Commander records the final decision.

## Example check

The candidate PE contains a readable certificate table and declares the required hardening flag. If the task also requires trust verification, leave that gate unverified until the approved verifier evidence is supplied.

## Upstream references

[Release exposure evidence](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/docs/release-exposure.md), [PE certificate table](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/docs/pe-certificates.md), [Binary hardening](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/docs/binary-hardening.md), [Reconstruction coverage](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/docs/reconstruction-coverage.md).
