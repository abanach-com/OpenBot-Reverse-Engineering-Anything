# Release packaging, signing and hardening

Example case. A staged synthetic APK is expected to contain a v3 signing declaration and a staged executable is expected to declare NX. Record the observed signing scheme, certificate fingerprint and static hardening status without exposing raw metadata unrelated to the decision.

Paths and uppercase ID placeholders below are illustrative. Substitute the exact supplied absolute REA-host path and the actual IDs returned by REA.

`inspect_apk_signature` arguments

```json
{
  "path": "/fixtures/release/sample.apk",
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
    "kind": "apk-signature",
    "collection": "signers",
    "schemes": [
      "v3"
    ],
    "fields": [
      "scheme",
      "certificate_sha256",
      "min_sdk",
      "max_sdk"
    ],
    "offset": 0,
    "limit": 8
  }
}
```

`inspect_binary_hardening` arguments

```json
{
  "path": "/fixtures/release/sample.exe"
}
```

`audit_release_exposure` can list a file's parent for debug companions. Choose a staging directory whose entire relevant contents are approved for inspection. Summarize identifier, check status, source digest, release impact and mitigation. If a marker suggests sensitive content, report only its category and the affected sanitized occurrence, then request a redacted rebuild.

Use `inspect_pe_certificates` for structural PE signing metadata. For Mach-O signing metadata `inspect_signature` uses the selected slice and platform signing tools. Treat absent declarations, unsupported layouts and limited source as explicit results. Certificate metadata and matching package digest are insufficient to establish trusted signing. Keep fail-closed integrity behavior for release sign-off.

Sources. [audit_release_exposure schema](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/src/contracts/releaseExposureToolContracts.ts#L12), [inspect_apk_signature schema](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/src/contracts/apkSignature/apkSignatureToolContracts.ts#L14), [inspect_binary_hardening schema](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/src/contracts/native/binaryDiagnosticsToolContracts.ts#L192), [inspect_pe_certificates schema](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/src/contracts/native/binaryDiagnosticsToolContracts.ts#L454), and [inspect_signature schema](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/src/contracts/native/nativeToolContracts.ts#L24).

[OpenBot agent import documentation](https://github.com/nightly-labs/openbot/blob/main/docs/architecture/agents.md#agent-import).
