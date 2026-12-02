# OpenBot REA Division

A production OpenBot multi-agent team built specifically for [OpenBot](https://github.com/nightly-labs/openbot). Nine specialists use [REA: Reverse Engineer Anything](https://github.com/morluto/rea) to review release artifacts, compare sanitized recordings, and verify compatibility with original UI fixtures. The result is a release decision tied to evidence, with unsupported claims carried forward as open questions. [OpenBot agent import](https://github.com/nightly-labs/openbot/blob/main/docs/architecture/agents.md#agent-import).

## What you need

- An [OpenBot installation](https://github.com/nightly-labs/openbot/releases), access to the target server, and a configured model provider for each agent.
- A separate REA installation for REA-backed workflows. Install supported Node.js and npm on the machine that runs REA, then connect REA to the target OpenBot server. See [commands and providers](docs/COMMANDS_AND_PROVIDERS.md), [REA documentation](https://rea.tools/), and the [rea-agents npm package](https://www.npmjs.com/package/rea-agents).
- Optional static providers include Ghidra, IDA, Hopper, Kuna, objdump, JADX, JEB, Apktool and Wakaru. TShark and capinfos read saved packets, WABT inspects WebAssembly, sigrok-cli decodes recorded signals, and Docker supports AgentEnv runs. REA also integrates Cutter, Rizin, Frida, GDB and ADB. The team's runtime analyst uses prerecorded observations. [Commands and providers](docs/COMMANDS_AND_PROVIDERS.md).
- Python 3.10 or later to validate the source and build the ZIP locally.

## Install in OpenBot

### Import the team ZIP

1. Download `OpenBot-Reverse-Engineering-Anything.zip` from [team releases](https://github.com/abanach-com/OpenBot-Reverse-Engineering-Anything/releases) when available, or [build it locally](#build-the-zip). The archive contains [openbot-import.json](openbot-import.json) at its root.
2. Open **Server settings → Import** on the target server and choose the ZIP. Use the desktop app for a local host. For a joined host, the client and host need a compatible Agent Import capability. The pinned source documents joined-server import on desktop and web, and the v2 file route on mobile. If the Import screen is absent, use a supported client. [OpenBot agent import](https://github.com/nightly-labs/openbot/blob/49b88b1d7158360cf6e02edbf919bfaedc80d19e/docs/architecture/agents.md#agent-import), [joined-server import](https://github.com/nightly-labs/openbot/blob/49b88b1d7158360cf6e02edbf919bfaedc80d19e/docs/architecture/servers.md#agent-import-from-a-joined-server).
3. Review the preview. Select all nine agents and the team channel, then apply the import.
4. Check the names, imported workspace charters, skills, channel membership, and lead. Create the **Reverse Engineering (REA)** sidebar section and move the agents into it if you want the same sidebar arrangement as the bootstrap prompt. The supplied manifest has no schedules.

### Set up the team from a prompt

Paste the prompt in [BOOTSTRAP.md](BOOTSTRAP.md) into a setup agent on your target OpenBot server. It needs access to the published repository and the server operations required to set up the section, agents, workspace files, skills, and channel. Use the ZIP route for a local checkout or when those operations are unavailable.

### Add an individual skill from GitHub

Open the target agent's skills settings and choose the GitHub import option. Paste the skill's **GitHub folder** link from the catalog, review the preview, and install it. For the role's full workspace charter and its place on the team, use team ZIP import or the bootstrap prompt. [OpenBot GitHub skill source](https://github.com/nightly-labs/openbot/blob/49b88b1d7158360cf6e02edbf919bfaedc80d19e/src/main/github-skill-source.ts).

The release download, bootstrap GitHub source, and GitHub skill folder links depend on publication of the corresponding team repository content.

## Team roster

| Agent | Title | Responsibility | Deliverable | Skill |
| --- | --- | --- | --- | --- |
| [Orion — REA Commander](agents/rea-commander/files/AGENTS.md) | Lead Architect, Evidence & Unknown Ledger Orchestrator | Scope and coordinate investigations | Evidence ledger, open questions, and release disposition | [Skill](agents/rea-commander/skills/rea-investigation-orchestration/SKILL.md) |
| [Flint — REA Binary & Firmware Specialist](agents/rea-binary-decompiler/files/AGENTS.md) | Native Binary and Firmware Compatibility Analyst | Inventory native dependencies and firmware metadata | Compatibility inventory with source locators | [Skill](agents/rea-binary-decompiler/skills/rea-native-binary-decompilation/SKILL.md) |
| [Aster — REA Static & Package Analyst](agents/rea-static-artifacts/files/AGENTS.md) | Archive, Managed Code and Mobile Package Analyst | Inspect supplied package and managed metadata | Cross-platform metadata table or package diff | [Skill](agents/rea-static-artifacts/skills/rea-artifact-and-managed-triage/SKILL.md) |
| [Vega — REA Web & Electron Analyst](agents/rea-web-electron/files/AGENTS.md) | Packaged JavaScript and Electron Release Analyst | Inventory ASAR and JavaScript declarations and compare recorded UI outcomes | Versioned declaration and observation tables | [Skill](agents/rea-web-electron/skills/rea-web-and-electron-analysis/SKILL.md) |
| [Echo — REA Dynamic Runtime Analyst](agents/rea-dynamic-runtime/files/AGENTS.md) | Prerecorded Runtime and Crash Evidence Analyst | Review sanitized crash and process evidence | Build-matched diagnostic summary | [Skill](agents/rea-dynamic-runtime/skills/rea-dynamic-runtime-and-frida/SKILL.md) |
| [Delta — REA Network & Protocol Analyst](agents/rea-network-protocol/files/AGENTS.md) | Offline Capture and Protocol Compatibility Analyst | Review saved captures and local API contracts | Observed-versus-declared compatibility table | [Skill](agents/rea-network-protocol/skills/rea-network-and-protocol-forensics/SKILL.md) |
| [Sable — REA Security & Release Exposure Auditor](agents/rea-security-exposure/files/AGENTS.md) | Release Packaging, Signing and Hardening Auditor | Assess release packaging, signing records, and hardening | Version diff and release policy matrix | [Skill](agents/rea-security-exposure/skills/rea-security-and-exposure-audit/SKILL.md) |
| [Linden — REA AgentEnv & Reconstruction Engineer](agents/rea-environment-builder/files/AGENTS.md) | Self-Authored UI Fixture and Compatibility Engineer | Author original fixtures and check supported capture coverage | Local fixture package, state table, and reset cases | [Skill](agents/rea-environment-builder/skills/rea-agentenv-and-reconstruction/SKILL.md) |
| [Themis — REA QA & Evidence Verifier](agents/rea-qa-verifier/files/AGENTS.md) | Independent Evidence and Compatibility Reviewer | Check evidence and reproduce bounded fixture results | Independent per-claim verdict and outstanding gaps | [Skill](agents/rea-qa-verifier/skills/rea-evidence-qa-and-verification/SKILL.md) |

The **REA Division — Reverse Engineering Workspace** channel (`openbot-rea-division`) is led by **Orion — REA Commander** (`rea-commander`).

## Workflow

```mermaid
flowchart LR
    A["Supplied artifacts, sanitized recordings, or authored fixtures"] --> B["Commander sets scope and acceptance cases"]
    B --> C["Specialists inspect approved inputs"]
    C --> D["Evidence, coverage, and open questions"]
    D --> E{"QA independently checks claims"}
    E -->|Missing or contradictory evidence| B
    E -->|Reviewed findings and gaps| F["Commander records the release disposition"]
```

See [architecture](docs/ARCHITECTURE.md), [workflows](docs/WORKFLOWS.md), and the [REA capability map](docs/REA_CAPABILITY_MAP.md) for handoffs and coverage.

## Skills catalog

| Skill | Owner | Import |
| --- | --- | --- |
| `rea-investigation-orchestration` | REA Commander | [GitHub folder](https://github.com/abanach-com/OpenBot-Reverse-Engineering-Anything/tree/main/agents/rea-commander/skills/rea-investigation-orchestration) |
| `rea-native-binary-decompilation` | REA Binary & Firmware Specialist | [GitHub folder](https://github.com/abanach-com/OpenBot-Reverse-Engineering-Anything/tree/main/agents/rea-binary-decompiler/skills/rea-native-binary-decompilation) |
| `rea-artifact-and-managed-triage` | REA Static & Package Analyst | [GitHub folder](https://github.com/abanach-com/OpenBot-Reverse-Engineering-Anything/tree/main/agents/rea-static-artifacts/skills/rea-artifact-and-managed-triage) |
| `rea-web-and-electron-analysis` | REA Web & Electron Analyst | [GitHub folder](https://github.com/abanach-com/OpenBot-Reverse-Engineering-Anything/tree/main/agents/rea-web-electron/skills/rea-web-and-electron-analysis) |
| `rea-dynamic-runtime-and-frida` | REA Dynamic Runtime Analyst | [GitHub folder](https://github.com/abanach-com/OpenBot-Reverse-Engineering-Anything/tree/main/agents/rea-dynamic-runtime/skills/rea-dynamic-runtime-and-frida) |
| `rea-network-and-protocol-forensics` | REA Network & Protocol Analyst | [GitHub folder](https://github.com/abanach-com/OpenBot-Reverse-Engineering-Anything/tree/main/agents/rea-network-protocol/skills/rea-network-and-protocol-forensics) |
| `rea-security-and-exposure-audit` | REA Security & Release Exposure Auditor | [GitHub folder](https://github.com/abanach-com/OpenBot-Reverse-Engineering-Anything/tree/main/agents/rea-security-exposure/skills/rea-security-and-exposure-audit) |
| `rea-agentenv-and-reconstruction` | REA AgentEnv & Reconstruction Engineer | [GitHub folder](https://github.com/abanach-com/OpenBot-Reverse-Engineering-Anything/tree/main/agents/rea-environment-builder/skills/rea-agentenv-and-reconstruction) |
| `rea-evidence-qa-and-verification` | REA QA & Evidence Verifier | [GitHub folder](https://github.com/abanach-com/OpenBot-Reverse-Engineering-Anything/tree/main/agents/rea-qa-verifier/skills/rea-evidence-qa-and-verification) |

## Task templates

Open the [tasks directory](tasks/) and choose a template by its task number.

| Task | Use it to check | Expected result |
| --- | --- | --- |
| TASK-01 · Native and firmware | Supplied binary dependencies and firmware metadata | Dependency and metadata inventory |
| TASK-02 · Electron and SPA | Packaged JavaScript declarations and prerecorded UI outcomes | Versioned compatibility findings |
| TASK-03 · Android and Apple | Declared package metadata across builds or platforms | Cross-platform metadata table |
| TASK-04 · Offline protocol | A saved capture against a supplied API contract | Bounded observed-versus-declared comparison |
| TASK-05 · Release exposure | Packaging, signing records, and hardening across releases | Version diff and policy matrix |
| TASK-06 · AgentEnv fixtures | Finite states and actions in original web and desktop UI | Local fixture package and coverage record |
| TASK-07 · Clean-room verification | An original fixture against agreed visible requirements | Requirements-to-evidence mapping and independent verdicts |

For a first run, start with TASK-01 and a supplied synthetic binary. Fill in the scope, input identity, and expected result, then submit it in the team channel. Use the template's acceptance cases to check the handoff.

## Build the ZIP

Validate the source, build the import ZIP, and compare the finished archive with the source files.

```sh
python scripts/validate_team.py
python scripts/build_openbot_zip.py
python scripts/validate_team.py --archive dist/OpenBot-Reverse-Engineering-Anything.zip
```

The builder writes `dist/OpenBot-Reverse-Engineering-Anything.zip` with stable entry order and metadata. The ZIP carries the manifest, agent charters and skills, and reader documentation and tasks. A repeated build from the same input bytes yields the same archive.

[MIT license](LICENSE).
