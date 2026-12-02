# Native Provider Checklist

Use this runbook on [OpenBot](https://github.com/nightly-labs/openbot) channel tasks with [REA: Reverse Engineer Anything](https://github.com/morluto/rea).

- [ ] Record the selected artifact alias, SHA-256, format, architecture, expected ABI, and allowed fields. Keep analysis on the approved local copy.
- [ ] Use `inspect_pe_imports` for selected PE import declarations or `inspect_elf_dependencies` for ELF dependency declarations. Keep the format-specific locator and parsed coverage.
- [ ] For an explicitly supplied DTB, use `inspect_devicetree` against the approved node and property inventory. Keep paths and offsets. Keep boot arguments, unrelated property values, and raw regions out of the shared result.
- [ ] For a deeper benign native compatibility question, use an already configured and approved static provider only if the upstream support matrix documents the selected format. For Ghidra setup or timeout questions, consult the provider guide and record parser availability. Retain the completed metadata evidence if the deeper analysis cannot run within the assigned bounds.
- [ ] Stop at the agreed page, record, and size limits. Report truncated or unsupported sections and the missing witness. Never launch, emulate, flash, or modify the artifact.
- [ ] Return the input identity, operation, provider, declarations, and scope before asking for independent review.

## Example check

A self-authored PE fixture declares `KERNEL32.dll`. The PE import summary is the witness for the declaration. An explicitly supplied DTB records `compatible` as `example,display-board` at the agreed node. Report that value and its location as metadata.

## Upstream references

[PE imports](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/docs/pe-imports.md), [ELF dependencies](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/docs/elf-dependencies.md), [Devicetree inspection](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/docs/devicetree.md), [Ghidra provider](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/docs/providers/ghidra-provider.md), [REA limits and recovery](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/docs/reference/limits-and-recovery.md).
