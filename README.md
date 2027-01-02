# OpenBot REA Division

A production OpenBot multi-agent team built specifically for [OpenBot](https://github.com/nightly-labs/openbot). Ten agents use [REA: Reverse Engineer Anything](https://github.com/morluto/rea) to review release artifacts, compare sanitized recordings, and verify compatibility with original UI fixtures. The result is a release decision tied to evidence, with unsupported claims carried forward as open questions. [OpenBot agent import](https://github.com/nightly-labs/openbot/blob/main/docs/architecture/agents.md#agent-import).

## What you need

- An [OpenBot installation](https://github.com/nightly-labs/openbot/releases), access to the target server, and a configured model provider for each agent.
- A separate REA installation for REA-backed workflows. Install supported Node.js and npm on the machine that runs REA, then connect REA to the target OpenBot server. See [commands and providers](docs/COMMANDS_AND_PROVIDERS.md), [REA documentation](https://rea.tools/), and the [rea-agents npm package](https://www.npmjs.com/package/rea-agents).
- Choose optional providers for the task you plan to run. The first-run ZIP inventory uses REA's archive reader. For example, saved packet summaries can use TShark and capinfos, and WebAssembly interface checks can use WABT. [Commands and providers](docs/COMMANDS_AND_PROVIDERS.md).
- Python 3.10 or later to validate the source and build the ZIP locally.

## Install in OpenBot

### Import the team ZIP

1. If a release asset is available, download `OpenBot-Reverse-Engineering-Anything.zip` from [team releases](https://github.com/abanach-com/OpenBot-Reverse-Engineering-Anything/releases). You can also download the verified build artifact from a successful [validation run](https://github.com/abanach-com/OpenBot-Reverse-Engineering-Anything/actions/workflows/validate.yml) while signed in. Extract the artifact wrapper and select the import ZIP inside. To build it yourself, download the source for your chosen [version tag](https://github.com/abanach-com/OpenBot-Reverse-Engineering-Anything/tags) and [build the team ZIP](#build-the-zip). The generated import ZIP contains [openbot-import.json](openbot-import.json) at its root. From v1.24.0, verify the downloaded ZIP against its tag, commit and independently recorded repository ID before import. [Offline signature check](agents/rea-security-exposure/skills/rea-security-and-exposure-audit/references/offline-provenance.md#verify-this-teams-import-zip).
2. Open **Server settings → Import** on the target server and choose the ZIP. Use the desktop app for a local host. For a joined host, the client and host need a compatible Agent Import capability. The pinned source documents joined-server import on desktop and web, and the v2 file route on mobile. If the Import screen is absent, use a supported client. [OpenBot agent import](https://github.com/nightly-labs/openbot/blob/49b88b1d7158360cf6e02edbf919bfaedc80d19e/docs/architecture/agents.md#agent-import), [joined-server import](https://github.com/nightly-labs/openbot/blob/49b88b1d7158360cf6e02edbf919bfaedc80d19e/docs/architecture/servers.md#agent-import-from-a-joined-server).
3. Review the preview. Select all ten agents and the team channel, then apply the import.
4. Check the names, imported workspace charters, skills, channel membership, and lead. Create the **Reverse Engineering (REA)** sidebar section and move the agents into it if you want the same sidebar arrangement as the bootstrap prompt. The supplied manifest has no schedules.

**Updating a v1.0.x team.** In the ZIP preview select only Mira and deselect the channel. After import, add Mira to your existing REA Division channel. To use the updated exercise, copy the new TASK-05 template and `make_release_pair.py` from the ZIP’s Commander workspace into the matching locations under Orion’s `imported/` directory, merging any local edits first. The updated routing matrix lists Mira’s scope. Applying a full team import creates new agent profiles. [OpenBot import service](https://github.com/nightly-labs/openbot/blob/49b88b1d7158360cf6e02edbf919bfaedc80d19e/src/main/agent-import-service.ts).

**Updating a v1.1.0 team.** Reuse the ten profiles. In the new ZIP, compare the workspace files and skill folders for Flint, Aster, Mira and Themis with their installed copies. Merge the changes, including Flint’s ELF reader, Aster’s npm catalog helper and Mira’s updated comparison helper. Update Orion’s TASK-01 and TASK-05 templates. The [npm catalog walkthrough](agents/rea-static-artifacts/skills/rea-artifact-and-managed-triage/references/npm-catalog.md) lists the optional tools and shows the handoff.

**Updating a v1.2.0 team.** Merge the Delta and Themis skill folders from the new ZIP with their installed copies. Copy Delta's three `notes-*.openapi.json` files to Delta's `imported/` directory and the updated TASK-04 template to Orion's `imported/tasks/` directory. The [contract comparison exercise](agents/rea-network-protocol/skills/rea-network-and-protocol-forensics/references/contract-diff.md) includes a removed operation, an added operation and an identical-input control.

**Updating a v1.3.0 team.** Merge Sable's and Themis's new skill files with the installed skills, and update the TASK-05 template in Orion's `imported/tasks/`. The [offline provenance exercise](agents/rea-security-exposure/skills/rea-security-and-exposure-audit/references/offline-provenance.md) verifies a public release file against the expected signer workflow and source commit.

**Updating a v1.4.0 team.** Copy `notes.html` and `check_notes_ui.py` from Linden's workspace in the ZIP to Linden's `imported/` directory. Merge the Linden and Themis skill updates and Orion's TASK-06 template with the installed copies. The [Notes web interface check](agents/rea-environment-builder/skills/rea-agentenv-and-reconstruction/references/fixture-coverage.md#check-the-notes-web-interface) tests the visible Save confirmation and its status in the browser accessibility tree.

**Updating a v1.5.0 team.** Copy `inspect_wheel.py` to Aster's `imported/` directory and merge the updated Aster and Themis skills and Orion's TASK-05 template. The [wheel metadata exercise](agents/rea-static-artifacts/skills/rea-artifact-and-managed-triage/references/wheel-metadata.md) checks a package's declared identity and Python version requirement offline.

**Updating a v1.6.0 team.** Merge Mira's `compare_components.py`, the Mira and Themis skills and Orion's TASK-05 template from the import ZIP. The [SPDX exercise](agents/rea-component-inventory/skills/rea-component-license-review/references/component-diff.md#compare-spdx-expressions) shows how to distinguish a reordered license expression from a change of operator.

**Updating a v1.7.0 team.** Copy the `notes-proto/` folder from Delta's workspace in the ZIP to Delta's `imported/` directory. Merge the Delta and Themis skill updates and Orion's TASK-04 template. The [Protobuf field-number exercise](agents/rea-network-protocol/skills/rea-network-and-protocol-forensics/references/protobuf-diff.md) checks whether an existing field keeps its number across two releases.

**Updating a team with the Protobuf exercise.** Copy `compare_zip_member.py` to Sable's imported workspace, update Orion's `make_release_pair.py` and TASK-05, and merge the Sable and Themis skills. The [ZIP rebuild exercise](agents/rea-security-exposure/skills/rea-security-and-exposure-audit/references/zip-rebuilds.md) distinguishes a changed member from a change confined to the archive headers.

**Updating a team with the ZIP rebuild exercise.** Update Linden's `check_notes_ui.py`, merge the Linden and Themis skills, and update Orion's TASK-06 template. The [keyboard checks](agents/rea-environment-builder/skills/rea-agentenv-and-reconstruction/references/fixture-coverage.md#keyboard-checks) verify that someone can reach Save with Tab, activate it with Enter and reset the original Notes sample.

**Updating a team with the Notes keyboard checks.** Update Aster's `inspect_wheel.py`, merge the Aster and Themis skills, and update Orion's TASK-05 template. The [wheel RECORD check](agents/rea-static-artifacts/skills/rea-artifact-and-managed-triage/references/wheel-metadata.md#check-files-against-record) compares member names, byte counts and hashes with the wheel's own declarations.

**Updating a team with the wheel RECORD check.** Copy Mira's updated `compare_components.py` and both `notes-graph-*.cdx.json` fixtures to the imported workspace. Merge Mira's charter, the Mira and Themis skills, and Orion's TASK-05 template. The [direct dependency exercise](agents/rea-component-inventory/skills/rea-component-license-review/references/component-diff.md#compare-direct-dependencies) follows local references to compare what one component directly depends on.

**Updating a team with the CycloneDX dependency exercise.** Copy Flint's `notes-abi/` directory into his imported workspace. Merge the Flint and Themis skills and Orion's TASK-01 template. The [Notes C library exercise](agents/rea-binary-decompiler/skills/rea-native-binary-decompilation/references/notes-abi.md) checks whether an exported function kept its parameter type across two builds.

**Updating a team with the Notes C library exercise.** Add `rebuild-paths.sh` beside Flint's three imported C files. Update the Flint, Sable and Themis skills and Orion's TASK-05 template. The [build directory comparison](agents/rea-binary-decompiler/skills/rea-native-binary-decompilation/references/notes-abi.md#rebuild-the-same-source-in-two-directories) checks whether the same source produces identical library bytes while retaining the public function's type information.

**Updating from v1.14.0.** Copy Linden's `notes.html` and `check_notes_ui.py`, merge the Linden and Themis skills, and update Orion's TASK-06 template. The Notes fixture now checks where keyboard focus lands after closing the details dialog with Escape. [Dialog focus exercise](agents/rea-environment-builder/skills/rea-agentenv-and-reconstruction/references/fixture-coverage.md#dialog-focus-after-escape).

**Updating from v1.15.0.** Update Aster's `inspect_wheel.py`, merge the Aster and Themis skills, and update Orion's TASK-05 template. Aster can now check whether a release ships the Python source for a named console command. [Wheel command exercise](agents/rea-static-artifacts/skills/rea-artifact-and-managed-triage/references/wheel-metadata.md#locate-the-source-for-a-console-command).

**Updating from v1.16.0.** Update Mira's `compare_components.py`, both `notes-graph-*.cdx.json` fixtures, the Mira and Themis skills, and Orion's TASK-05 template. The [license evidence exercise](agents/rea-component-inventory/skills/rea-component-license-review/references/component-diff.md#compare-observed-license-ids) shows a new observation in a component whose MIT declaration stays the same.

**Updating from v1.17.0.** Copy the new `notes-proto/json-name/` directory beside Delta's existing Notes schemas. Merge the Delta and Themis skills and Orion's TASK-04 template. The exercise checks which fields survive when old and new readers exchange binary Protobuf or JSON. [Notes JSON name exercise](agents/rea-network-protocol/skills/rea-network-and-protocol-forensics/references/protobuf-diff.md#read-a-renamed-json-field).

**Updating from v1.18.0.** Update Orion's `make_release_pair.py` and TASK-05 template, and merge the Sable and Themis skills. The new exercise shows how sorting an explicit list of files can restore a byte-identical TAR. [GNU tar file-list exercise](agents/rea-security-exposure/skills/rea-security-and-exposure-audit/references/tar-order.md).

**Updating from v1.19.0.** Update Linden's `check_notes_ui.py`, merge the Linden and Themis skills, and update Orion's TASK-06 template. The [background Save exercise](agents/rea-environment-builder/skills/rea-agentenv-and-reconstruction/references/fixture-coverage.md#background-save-while-details-are-open) checks whether an open details dialog prevents accidental writes to the Notes list.

**Updating from v1.20.0.** Update Orion's `make_release_pair.py` and TASK-05 template, then merge the Aster and Themis skills. The [packed npm export exercise](agents/rea-static-artifacts/skills/rea-artifact-and-managed-triage/references/npm-exports.md) checks whether both TypeScript declarations reach consumers in the published tarball.

**Updating from v1.21.1.** Update Mira's `compare_components.py`, charter and skill, add `notes-scope-baseline.cdx.json` and `notes-scope-candidate.cdx.json` to Mira's imported workspace, merge the Sable and Themis skills, and update Orion's TASK-05 template. The [component scope exercise](agents/rea-component-inventory/skills/rea-component-license-review/references/component-diff.md#compare-component-scope) detects when an excluded dependency enters effective `required` runtime scope without changing version or license.

**Updating from v1.22.0.** Update Orion's `make_release_pair.py` and TASK-05 template, Aster's `inspect_wheel.py`, and the Aster and Themis skills. The [Python argument-order exercise](agents/rea-static-artifacts/skills/rea-artifact-and-managed-triage/references/wheel-metadata.md#check-positional-arguments-across-releases) shows how a previously valid positional call can silently change meaning after an update.

**Updating from v1.24.0.** Update Linden's `notes.html` and `check_notes_ui.py`, merge the Linden and Themis skills, and update Orion's TASK-06 template. The [dialog description exercise](agents/rea-environment-builder/skills/rea-agentenv-and-reconstruction/references/fixture-coverage.md#accessible-description-on-opening-note-details) checks that the visible explanation is also available as the dialog's accessible description.

**Updating from v1.29.0.** Add `notes-archive.html` beside Linden's `notes.html`, update `check_notes_ui.py`, merge the Linden and Themis skills and update Orion's TASK-06 template. The [archive exercise](agents/rea-environment-builder/skills/rea-agentenv-and-reconstruction/references/fixture-coverage.md#keyboard-focus-after-archiving-a-note) checks whether keyboard users can open the next note immediately after archiving its neighbor.

**Updating from v1.30.0.** Add `inspect_asar.py` to Vega's `imported/` directory, update Orion's `make_release_pair.py` and `TASK-02` template, and merge Vega's checklist, charter, and skill files along with Themis's skill updates. The [ASAR integrity exercise](agents/rea-web-electron/skills/rea-web-and-electron-analysis/references/web-electron.md#check-asar-entry-extent-and-block-integrity) checks packed entry bounds, byte accounting, and per-entry SHA-256 `integrity.hash` and `blocks` offline.

**Updating from v1.31.0.** Update Mira's `compare_components.py`, add `notes-local-edge.cdx.json` to her imported workspace, and merge Mira's charter and skill, Themis's skill and Orion's TASK-05 template. The [local reference exercise](agents/rea-component-inventory/skills/rea-component-license-review/references/component-diff.md#verify-a-dependency-by-local-reference) identifies the license on the specific dependency instance when package URLs repeat.

**Updating from v1.32.0.** Add `compare_graphql.py` and the `notes-graphql/` directory to Delta's imported workspace, and merge the Delta and Themis skill updates along with Orion's TASK-04 template. The [GraphQL SDL compatibility exercise](agents/rea-network-protocol/skills/rea-network-and-protocol-forensics/references/graphql-diff.md) checks backward-breaking schema diffs, dangerous enum additions, root query switches, and saved client operations offline.

**Updating from v1.33.0.** Add `verify_wheel_provenance.py` to Sable's imported workspace, and merge the Sable, Aster, and Themis skill updates along with Orion's TASK-05 template. The [PEP 740 wheel provenance exercise](agents/rea-security-exposure/skills/rea-security-and-exposure-audit/references/wheel-provenance.md) verifies Python wheel provenance offline against an explicit Sigstore `trusted_root.json` and pinned Fulcio certificate claims.

**Updating from v1.34.0.** Update Linden's `notes-archive.html` and `check_notes_ui.py` in `imported/`, merge the Linden and Themis skill updates, and update Orion's TASK-06 template. The [full-DOM accessibility audit](agents/rea-environment-builder/skills/rea-agentenv-and-reconstruction/references/fixture-coverage.md#full-dom-accessibility-audit-with-axe-core) enforces WCAG 2.2 `target-size` spacing on the archive buttons and runs offline `axe-core` checks across all UI fixture states.

**Updating from v1.35.0.** Copy `check_deb_variant.py` into Aster's imported workspace, merge the Aster, Sable and Themis skills, and update Orion's TASK-05 template. The [Debian package exercise](agents/rea-static-artifacts/skills/rea-artifact-and-managed-triage/references/debian-variant.md) checks whether the CPU variant declared in a local package agrees with its release plan.

**Updating from v1.36.0.** Update Mira’s `compare_components.py`, charter and skill, add both `notes-license-*.cdx.json` fixtures, and merge Themis’s skill and Orion’s TASK-05 template. The [license comparison exercise](agents/rea-component-inventory/skills/rea-component-license-review/references/component-diff.md#compare-declared-and-concluded-license-values) shows which statement changed when the package author and the SBOM producer report different licenses.

**Updating from v1.37.0.** Copy `check_mcp_call.py` and the `notes-mcp/` folder to Delta's imported workspace. Merge Delta's and Themis's skill updates and Orion's TASK-04 template. The [saved MCP call exercise](agents/rea-network-protocol/skills/rea-network-and-protocol-forensics/references/mcp-call.md) checks whether two tool catalogs accept the same client arguments.

**Updating from v1.38.0.** Update Orion's `make_release_pair.py` and TASK-05 template, and merge Sable's and Themis's skill updates. The [XZ encoder exercise](agents/rea-security-exposure/skills/rea-security-and-exposure-audit/references/xz-modes.md) shows how selecting an encoder mode can reproduce a compressed release when the underlying TAR already matches.

**Updating from v1.39.0.** Add `notes-reflow.html` beside Linden's other Notes fixtures, update `check_notes_ui.py`, and merge Linden's and Themis's skills and Orion's TASK-06 template. The [narrow viewport exercise](agents/rea-environment-builder/skills/rea-agentenv-and-reconstruction/references/fixture-coverage.md#open-a-long-titled-note-at-320-css-pixels) detects a clipped Open note button even when the accessibility audit passes.

**Updating from v1.40.0.** Add `check_nuget_readme.py` to Aster's imported workspace, update Orion's `make_release_pair.py` and TASK-05 template, and merge Aster's and Themis's skill updates. The [NuGet README exercise](agents/rea-static-artifacts/skills/rea-artifact-and-managed-triage/references/nuget-readme.md) checks whether the declared document is present under its full path in the shipped package.

**Updating from v1.41.0.** Copy Mira's updated `compare_components.py` and `notes-license-text.cdx.json` into her imported workspace. Merge the Mira and Themis skill updates and Orion's TASK-05 template. The [license text exercise](agents/rea-component-inventory/skills/rea-component-license-review/references/license-text.md) checks which custom license has text available offline.

**Updating from v1.42.0.** Copy Flint's `notes-cpp/` directory into his imported workspace. Merge the Flint and Themis skill updates and Orion's TASK-05 template. The [C++ header exercise](agents/rea-binary-decompiler/skills/rea-native-binary-decompilation/references/cpp-default-argument.md) checks whether an existing caller can still omit a function argument after a library update.

### Set up the team from a prompt

Paste the prompt in [BOOTSTRAP.md](BOOTSTRAP.md) into a setup agent on your target OpenBot server. It needs access to the published repository and the server operations required to set up the section, agents, workspace files, skills, and channel. Use the ZIP route for a local checkout or when those operations are unavailable.

### Add an individual skill from GitHub

Open the target agent's skills settings and choose the GitHub import option. Paste the skill's **GitHub folder** link from the catalog, review the preview, and install it. For the role's full workspace charter and its place on the team, use team ZIP import or the bootstrap prompt. [OpenBot GitHub skill source](https://github.com/nightly-labs/openbot/blob/49b88b1d7158360cf6e02edbf919bfaedc80d19e/src/main/github-skill-source.ts).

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
| [Mira — REA Component & License Analyst](agents/rea-component-inventory/files/AGENTS.md) | Software Bill of Materials Analyst | Compare declared components, versions and licenses across two releases | Digest-bound component changes and missing declarations | [Skill](agents/rea-component-inventory/skills/rea-component-license-review/SKILL.md) |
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
| `rea-component-license-review` | REA Component & License Analyst | [GitHub folder](https://github.com/abanach-com/OpenBot-Reverse-Engineering-Anything/tree/main/agents/rea-component-inventory/skills/rea-component-license-review) |
| `rea-agentenv-and-reconstruction` | REA AgentEnv & Reconstruction Engineer | [GitHub folder](https://github.com/abanach-com/OpenBot-Reverse-Engineering-Anything/tree/main/agents/rea-environment-builder/skills/rea-agentenv-and-reconstruction) |
| `rea-evidence-qa-and-verification` | REA QA & Evidence Verifier | [GitHub folder](https://github.com/abanach-com/OpenBot-Reverse-Engineering-Anything/tree/main/agents/rea-qa-verifier/skills/rea-evidence-qa-and-verification) |

## Task templates

After a team import, ask Orion for a task by number. Its seven templates are available locally in `imported/tasks/`. You can also browse the [source templates](tasks/) before installation.

| Task | Use it to check | Expected result |
| --- | --- | --- |
| TASK-01 · Native and firmware | Supplied binary dependencies and firmware metadata | Dependency and metadata inventory |
| TASK-02 · Electron and SPA | Packaged JavaScript declarations and prerecorded UI outcomes | Versioned compatibility findings |
| TASK-03 · Android and Apple | Declared package metadata across builds or platforms | Cross-platform metadata table |
| TASK-04 · Offline protocol | A saved capture against a supplied API contract | Bounded observed-versus-declared comparison |
| TASK-05 · Release exposure | Packaging, signing records, and hardening across releases | Version diff and policy matrix |
| TASK-06 · AgentEnv fixtures | Finite states and actions in original web and desktop UI | Local fixture package and coverage record |
| TASK-07 · Clean-room verification | An original fixture against agreed visible requirements | Requirements-to-evidence mapping and independent verdicts |

For a first run, [inspect this team's import ZIP](docs/WORKFLOWS.md#first-run-team-zip-inventory) with REA. To try a release review, generate two small example ZIPs and ask Orion to compare them. The walkthrough includes four expected file-level results and an independent QA check. [Try the TASK-05 package comparison](tasks/TASK-05-release-exposure-version-diff.md#try-the-package-comparison).

## Build the ZIP

Run all three commands from the directory containing `openbot-import.json`. The final command verifies the archive against the source.

```sh
python scripts/validate_team.py
python scripts/build_openbot_zip.py
python scripts/validate_team.py --archive dist/OpenBot-Reverse-Engineering-Anything.zip
```

The builder writes `dist/OpenBot-Reverse-Engineering-Anything.zip` with stable entry order and metadata. The ZIP carries the manifest, agent charters and skills, and reader documentation and tasks. A repeated build from the same input bytes yields the same archive. The Git attributes keep packaged text files on LF line endings across fresh checkouts.

[MIT license](LICENSE).
