# Native and firmware inventory

## Check a documented function in an owned fixture

For a self-authored display utility, compare the documented `format_label` function across a debug and a release build. Use each build's symbol information to identify the function before opening the static provider. With the artifact open, request `analyze_function` with `detail: "summary"`. Pass its complete parent Evidence ID to `inspect_analysis_view` with the native pseudocode selector. Record the build digest, symbol or address, compiler profile and page coverage. An inlined or stripped function may lack an independent body. [Native investigation](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/docs/guides/native/native-investigation.md).

```json
{
  "source": {"kind": "retained-evidence", "evidence_id": "PARENT_EVIDENCE_ID"},
  "view": {"kind": "native", "facet": "pseudocode", "offset": 0, "limit": 256}
}
```

For a release diff, `compare_functions` takes the complete observations or their parent references. Use the fixture's original tests to check the public output. Inferred pseudocode alone cannot establish source identity or behavioral equivalence. [Function matching](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/docs/native-function-matching.md).

Compare release dependencies for a self-authored command-line fixture. Identify the ELF build by SHA-256 and architecture, then retain the ordered dependency rows. Report `DT_NEEDED` as stored metadata and leave the deployed loader resolution open.

Paths and uppercase ID placeholders below are illustrative. Substitute the exact supplied absolute REA-host path and the actual IDs returned by REA.

`inspect_elf_dependencies` arguments

```json
{
  "path": "/fixtures/release/sample-cli",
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
    "kind": "elf-dependencies",
    "collection": "needed",
    "offset": 0,
    "limit": 10
  }
}
```

| Input | Read-only route | Coverage limit |
| --- | --- | --- |
| PE32/PE32+ | `inspect_pe_imports` with `path` | Declared DLL/function inventory has no runtime binding proof. |
| Mach-O | Open the supplied artifact with `open_binary`, then use `inspect_macho` with `detail: "summary"`. | Match the loaded slice. Add its container offset to slice-relative file offsets when reporting a container-relative location. |
| Flattened device tree | `inspect_devicetree` with `path` and `detail: "summary"` | FDT v16/v17 declaration inventory leaves overlays and runtime device state open. |
| Firmware signature inventory | `inspect_firmware_regions` with `path` on a configured Linux REA host | Caller-supplied Binwalk 3.1.x plus host limits apply. Report candidate offsets, reported lengths and confidence. |

For a configured static provider, `binary_session` reports the selected binding, readiness, scope and Ghidra checkpoint mode. Begin with the direct readers above where possible. If a static Ghidra session has a reported startup timeout, follow the error's bounds and setting guidance for `ghidra.startup_timeout_ms`. Preserve retained Evidence separately from native checkpoints. Close only the analysis session you opened and leave a reported cleanup blocker visible.

Sources. [inspect_elf_dependencies schema](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/src/contracts/native/binaryDiagnosticsToolContracts.ts#L383), [inspect_devicetree schema](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/src/contracts/native/binaryDiagnosticsToolContracts.ts#L136), [inspect_firmware_regions schema](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/src/contracts/firmware/firmwareToolContracts.ts#L16), [binary_session schema](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/src/contracts/sessionToolContracts.ts#L121), and [REA Ghidra provider](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/docs/providers/ghidra-provider.md).

[OpenBot agent import documentation](https://github.com/nightly-labs/openbot/blob/main/docs/architecture/agents.md#agent-import).

## Independent ELF header check

For a known example, use the [upstream pyelftools sample](https://github.com/eliben/pyelftools/blob/52ce435186022bd6b32012a998931fe86c985ec8/examples/sample_exe64.elf). The tested artifact has SHA-256 `ed962e720936a34f50c4a1ecbcd57c1eaea59917c99bd01abb2c2ece0369d3d1`. REA and pyelftools 0.33 both identified a 64-bit, little-endian x86-64 executable. On relocatable object files the header reader can still report the platform, while REA’s dynamic dependency reader requires a loadable image.
