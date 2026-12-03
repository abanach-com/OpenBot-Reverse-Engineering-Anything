# Workflows

[OpenBot](https://github.com/nightly-labs/openbot) · [REA: Reverse Engineer Anything](https://github.com/morluto/rea) · [REA documentation](https://rea.tools/)

## First-run team ZIP inventory

Use the team's own import ZIP to check the REA connection and the handoff with a known input. From the repository directory, run the following command with an installed REA launcher. If you downloaded the import asset, use its local path. [REA CLI guide](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/docs/getting-started/cli.md).

```sh
rea inspect-artifact "./dist/OpenBot-Reverse-Engineering-Anything.zip" --json
```

In the OpenBot team channel, give the Commander the archive's REA-host path and SHA-256. Ask for a read-only inventory that confirms `openbot-import.json` is at the archive root and returns its entry path with an Evidence ID. The Commander can route the check to the Static & Package Analyst and ask QA to confirm the same archive and entry path. If REA or the witness is unavailable, record that case as unknown. This check covers archive inventory. Use OpenBot's import preview to check team setup. [Package inventory skill reference](../agents/rea-static-artifacts/skills/rea-artifact-and-managed-triage/references/package-inventory.md).

## Choose a task

Choose a template in [tasks/](../tasks/). Each template defines the inputs, the expected output, and synthetic acceptance cases. Supply the actual approval scope and expected result before inspection.

| Task | Route and upstream method | Review gate |
| --- | --- | --- |
| TASK-01 · Native and firmware inventory | Binary & Firmware Specialist reviews supplied PE, ELF, Mach-O, and explicit firmware metadata. [PE imports](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/docs/pe-imports.md), [ELF dependencies](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/docs/elf-dependencies.md), [Devicetree](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/docs/devicetree.md). | Every required dependency or metadata row has a build-specific locator or an unknown. |
| TASK-02 · Electron and SPA inventory | Web & Electron Analyst reviews packaged JavaScript and ASAR declarations. Dynamic Runtime Analyst can review matching sanitized prerecorded diagnostics. [JavaScript application workflow](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/docs/guides/javascript/javascript-application-workflows.md). | A declared route and an observed visible outcome each have their own witness. |
| TASK-03 · Mobile metadata | Static & Package Analyst reviews supplied Android or Apple package metadata. [Android analysis](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/docs/guides/android/android-analysis.md), [Apple application analysis](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/docs/guides/apple/apple-application-analysis.md). | Required fields have package-specific key locators and dispositions. |
| TASK-04 · Offline protocol compatibility | Network & Protocol Analyst reviews sanitized saved captures and a supplied local contract. [Web network captures](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/docs/guides/web/web-network-captures.md), [PCAP analysis](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/docs/guides/data/pcap-analysis.md). | Each observed result cites an admitted record. Capture gaps stay open. |
| TASK-05 · Release exposure and version diff | Aster compares archive entries. Mira compares declared components and licenses in supplied CycloneDX documents. Sable checks the applicable release rules. [Release exposure audit](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/docs/release-exposure.md). | Signing record presence, signature trust, and hardening receive separate verdicts. |
| TASK-06 · Original AgentEnv fixtures | AgentEnv & Reconstruction Engineer writes original local web or desktop fixture assets and checks coverage from compatible saved evidence. [REA AgentEnvs](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/docs/agent-environments.md). | The state table and reset are repeatable with synthetic input. Record the bundle format that was actually checked. |
| TASK-07 · Clean-room verification | AgentEnv & Reconstruction Engineer implements approved visible requirements in an original fixture. Security reviews the handoff and QA checks supported claims independently. [REA reconstruction coverage](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/docs/reconstruction-coverage.md). | Each required transition has its own check against frozen evidence or remains unknown. |

## Run a scoped task

1. Give the Commander a template, declared release expectation, SHA-256 for each input, and authorization scope. Supply sanitized copies where recordings are involved.
2. The specialist chooses the smallest applicable inventory or saved-evidence reader. Use summary delivery where supported and retrieve only the retained rows needed for the claim. [REA Evidence workflows](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/.agents/skills/reverse-engineer-anything/references/evidence-workflows.md).
3. QA independently checks exact input identity and the admitted witness behind each result. For fixtures, exercise finite states on the local, self-authored UI with synthetic data. Missing coverage remains an unknown. [REA reconstruction coverage](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/docs/reconstruction-coverage.md).
4. The Commander returns the findings, coverage, remaining gates, and decision. The templates describe acceptance criteria to run with supplied inputs.
