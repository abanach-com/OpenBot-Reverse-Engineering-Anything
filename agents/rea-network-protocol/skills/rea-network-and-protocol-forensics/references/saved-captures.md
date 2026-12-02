# Saved capture compatibility

Example case. Compare a synthetic fixture's recorded response status and content type with an explicitly supplied local contract. Inspect only saved captures. Record the source ordinal or pointer for each observation.

Paths and uppercase ID placeholders below are illustrative. Substitute the exact supplied absolute REA-host path and the actual IDs returned by REA.

`inspect_web_network_capture` arguments

```json
{
  "capture_path": "/fixtures/help-app-sanitized.har",
  "format": "har",
  "detail": "summary"
}
```

`inspect_analysis_view` arguments

```json
{
  "source": {
    "kind": "retained-evidence",
    "evidence_id": "PARENT_EVIDENCE_ID"
  },
  "view": {
    "kind": "capture",
    "detail": "preview",
    "offset": 0,
    "limit": 10
  }
}
```

`inspect_api_contract` arguments

```json
{
  "path": "/fixtures/help-app.openapi.json",
  "view": {
    "kind": "api-contract",
    "collection": "operations",
    "methods": [
      "GET"
    ],
    "limit": 10
  }
}
```

| Supplied input | Supported route and limitations |
| --- | --- |
| HAR 1.2 or SAZ | Use `format: "har"` or `"saz"`. HAR text may omit original wire bytes. Encrypted SAZ is unsupported. |
| mitmproxy | Use `format: "mitmproxy"` on Linux with caller-configured mitmdump 12.2.3. |
| aioquic qlog | Use `format: "qlog"` for supported aioquic 1.5.0 JSON qlog 0.3. Stream intervals and reported loss declarations do not establish original payload or actual packet loss. |
| pcap/pcapng | Use `inspect_pcap_capture` with `path`. Requires configured capinfos/tshark with Linux prlimit or Windows Job Objects. |
| Playwright trace | Use `inspect_playwright_trace` with `path` for supported v10 archives. Retain source stream and event ordinal, with cross-stream ordering unknown. |
| Local API contract | Use `inspect_api_contract` for supported OpenAPI JSON or GraphQL SDL. Keep unresolved references unresolved. |

Decode Protobuf only within a sanitized synthetic fixture and a supplied descriptor set when needed to review declared message shape. The producer's `protobuf.schema` uses `descriptor_set_path` and `message_type`; ambiguous framing or missing field coverage stays unknown. Keep credentials, raw payloads and endpoint details out of the team report. Never contact recorded addresses or resolve external references.

Sources. [inspect_web_network_capture schema](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/src/contracts/webNetworkCaptureToolContracts.ts#L16), [inspect_api_contract schema](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/src/contracts/apiContractToolContracts.ts#L17), [inspect_pcap_capture schema](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/src/contracts/pcap/pcapToolContracts.ts#L35), and [inspect_playwright_trace schema](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/src/contracts/playwrightTraceToolContracts.ts#L14).

[OpenBot agent import documentation](https://github.com/nightly-labs/openbot/blob/main/docs/architecture/agents.md#agent-import).
