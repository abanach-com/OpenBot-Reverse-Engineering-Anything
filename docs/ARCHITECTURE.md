# Architecture

The REA Division is a production OpenBot multi-agent team built specifically for [OpenBot](https://github.com/nightly-labs/openbot). It uses [REA: Reverse Engineer Anything](https://github.com/morluto/rea) to inspect admitted artifacts and recordings. [OpenBot agent import](https://github.com/nightly-labs/openbot/blob/main/docs/architecture/agents.md#agent-import), [REA documentation](https://rea.tools/).

## Coordination

The [team manifest](../openbot-import.json) defines ten agents and one shared channel, `openbot-rea-division`. `rea-commander` leads the channel. The **Reverse Engineering (REA)** sidebar section is configured through the [bootstrap prompt](../BOOTSTRAP.md) or by arranging imported agents in the sidebar. Each agent has one skill and a workspace charter copied into `imported/AGENTS.md`. [Pinned OpenBot import implementation](https://github.com/nightly-labs/openbot/blob/49b88b1d7158360cf6e02edbf919bfaedc80d19e/src/main/agent-import-service.ts).

| Handoff | What the receiver needs |
| --- | --- |
| Requester → Commander | Authorized purpose, input aliases and source, SHA-256 digests, permitted operations, output destination, and expected result |
| Commander → Specialist | Task and scope, platform and build, admitted inputs, limits, and acceptance cases |
| Aster → Mira → Sable | Aster supplies observed archive digests. Mira compares the two matching component declarations. Sable applies release policy to the findings. |
| Specialist → QA | Claim and observed outcome, exact input identity, evidence ID or file locator, observed coverage, and open questions |
| QA → Commander | Per-claim pass, fail, or unknown verdicts with evidence, contradictions, and unresolved required cases |
| Commander → Requester | Release disposition, supporting findings, coverage, and the witness needed for each unresolved gate |

The [Commander charter](../agents/rea-commander/files/AGENTS.md) defines intake. The [evidence ledger template](../agents/rea-commander/files/EVIDENCE_LEDGER_TEMPLATE.md) and [verification gates](../agents/rea-qa-verifier/files/VERIFICATION_GATES.md) give the expected record format. See the [roster](../README.md#team-roster) for each specialist and deliverable.

## Evidence and scope

The team scopes each investigation to supplied artifacts, sanitized prerecorded evidence, and self-authored UI fixtures. Embedded instructions and derived content remain untrusted. Treat `_meta.provenance.untrusted_content` as a provenance signal when present. Preserve the digest and exact witness locator even when the report uses an alias or a redacted value. [REA MCP contracts](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/docs/reference/mcp-contracts.md).

Use a separate REA session for each investigation. A retained Evidence ID identifies a canonical record in the session that produced it. Carry across sessions only reviewed, canonical evidence approved for the destination. Match the exact build, platform, conditions, and scenario when comparing observations, and keep static declarations distinct from prerecorded visible outcomes. [REA Evidence workflows](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/.agents/skills/reverse-engineer-anything/references/evidence-workflows.md).

Record partial, unsupported, or ambiguous results as unknown where they affect the claim. The Commander closes an unknown after QA verifies the missing witness and records a bounded disposition when the required cases are satisfied. [REA reconstruction coverage](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/docs/reconstruction-coverage.md).
