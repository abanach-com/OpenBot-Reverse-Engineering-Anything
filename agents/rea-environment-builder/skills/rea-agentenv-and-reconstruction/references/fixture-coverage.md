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

Point `source` to the complete retained HAR or compatible browser-scenario Evidence from the self-authored fixture. Verify that the capture contains only synthetic data before export because the bundle copies the complete capture, including response bodies. Choose a new destination whose parent exists. Preview the export and inspect its coverage before writing the bundle.

## Export an original web fixture

For a wholly synthetic recording of your own Notes UI, build a local environment from the admitted HAR. The command reads the saved file offline. Use a new output directory. Review the exported file inventory and the supported reads and writes. Record the folder digest or per-file digests before QA runs a case. [REA AgentEnv quickstart](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/docs/agent-environments-quickstart.md).

```sh
rea environment-build ./notes-fixture.har ./notes-fixture-env --name notes-fixture --json
```

For example, a recording that contains only the initial list can witness its synthetic note. Saving a second note needs its own observed write and read-back. Record the Save case as unknown if the export withholds it. A package build and a successful AgentEnv smoke task establish different results. [Export format and coverage](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/docs/agent-environments.md).

For visual QA, use the existing self-verifying PNG artifacts from comparable fixture recordings with `compare_web_screenshots`. Supply complete `before` and `after` image artifacts, with bytes, media type, SHA-256 and encoded data intact. Keep pixel differences separate from assertion outcomes and unknown behavior.

## Synthetic Notes preflight

Save this example as `notes-fixture.har` in a scratch directory on the REA host. The request and response are hand-authored sample data for one fictional Notes list. The reserved `.invalid` hostname is part of the recording.

```json
{
  "log": {
    "version": "1.2",
    "creator": { "name": "Synthetic Notes fixture", "version": "1" },
    "entries": [
      {
        "startedDateTime": "2000-01-01T00:00:00.000Z",
        "time": 1,
        "request": {
          "method": "GET",
          "url": "https://notes.example.invalid/api/notes",
          "httpVersion": "HTTP/1.1",
          "cookies": [],
          "headers": [],
          "queryString": [],
          "headersSize": -1,
          "bodySize": 0
        },
        "response": {
          "status": 200,
          "statusText": "OK",
          "httpVersion": "HTTP/1.1",
          "cookies": [],
          "headers": [{ "name": "Content-Type", "value": "application/json" }],
          "content": {
            "size": 31,
            "mimeType": "application/json",
            "text": "[{\"id\":\"n1\",\"title\":\"Example\"}]"
          },
          "redirectURL": "",
          "headersSize": -1,
          "bodySize": 31
        },
        "cache": {},
        "timings": { "send": 0, "wait": 1, "receive": 0 }
      }
    ]
  }
}
```

Run the installed REA CLI from that directory. The preview reads the file offline and emits the build report without creating the bundle directory. [REA offline build and coverage report](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/docs/agent-environments-quickstart.md#2-or-build-from-a-saved-recording).

```sh
rea environment-build ./notes-fixture.har ./notes-fixture-env --name notes-fixture --dry-run --json
```

Expect `coverage.reads.state` to be `1` and both `coverage.writes.served` and `coverage.writes.withheld` to be empty. The capture contains one Notes list response with a note titled `Example` and contains no write attempts. Mark visible count, Save and reset as unverified until the original UI fixture supplies those observations. If the preview succeeds, run the export command above and check the emitted files against the report before handing the result to QA. Record the REA version, input digest, coverage and bundle-file check.

Sources. [export_environment_bundle schema](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/src/contracts/environmentToolContracts.ts#L11), [compare_web_screenshots schema](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/src/contracts/browserToolContracts.ts#L350), and [REA AgentEnv documentation](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/docs/agent-environments.md).

[OpenBot agent import documentation](https://github.com/nightly-labs/openbot/blob/main/docs/architecture/agents.md#agent-import).
