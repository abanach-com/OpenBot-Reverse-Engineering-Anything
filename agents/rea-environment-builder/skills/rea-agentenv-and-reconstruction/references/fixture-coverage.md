# Self-authored fixture and AgentEnv coverage

Example case `help-start`. A self-authored mock help page starts with its help panel closed. Press the fixture's help toggle and expect the status text to read “Help open.” Reopen a clean fixture state for each recorded comparison. Use comparable prerecorded step IDs and viewport settings.

Paths and uppercase ID placeholders below are illustrative. Substitute the exact supplied absolute REA-host path and the actual IDs returned by REA.

`inspect_web_network_capture` arguments

```json
{
  "capture_path": "/fixtures/help-start-synthetic.har",
  "format": "har",
  "detail": "summary"
}
```

`export_environment_bundle` arguments

```json
{
  "source": {
    "kind": "retained-evidence",
    "evidence_id": "HAR_PARENT_EVIDENCE_ID"
  },
  "output_directory": "/review/help-start-preview",
  "name": "help-start",
  "dry_run": true
}
```

Point `source` to the complete retained HAR or compatible sanitized browser-scenario Evidence from the self-authored fixture. Choose a new destination whose parent exists. Preview the export and inspect its coverage before writing the bundle. When a recording can carry real identifiers, bodies or headers, retain only the sanitized report.

## Export an original web fixture

For a wholly synthetic recording of your own Notes UI, build a local environment from the admitted HAR. The command reads the saved file offline. Use a new output directory. Review the exported file inventory and the supported reads and writes. Record the folder digest or per-file digests before QA runs a case. [REA AgentEnv quickstart](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/docs/agent-environments-quickstart.md).

```sh
rea environment-build ./notes-fixture.har ./notes-fixture-env --name notes-fixture --json
```

For example, a recording that contains only the initial list can witness its synthetic note. Saving a second note needs its own observed write and read-back. Record the Save case as unknown if the export withholds it. A package build and a successful AgentEnv smoke task establish different results. [Export format and coverage](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/docs/agent-environments.md).

For visual QA, use the existing self-verifying PNG artifacts from comparable fixture recordings with `compare_web_screenshots`. Supply complete `before` and `after` image artifacts, with bytes, media type, SHA-256 and encoded data intact. Keep pixel differences separate from assertion outcomes and unknown behavior.

Sources. [export_environment_bundle schema](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/src/contracts/environmentToolContracts.ts#L11), [compare_web_screenshots schema](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/src/contracts/browserToolContracts.ts#L350), and [REA AgentEnv documentation](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/docs/agent-environments.md).

[OpenBot agent import documentation](https://github.com/nightly-labs/openbot/blob/main/docs/architecture/agents.md#agent-import).
