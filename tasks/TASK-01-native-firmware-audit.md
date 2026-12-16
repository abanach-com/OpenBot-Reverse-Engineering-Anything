# TASK-01 — Native and Firmware Compatibility Inventory

An [OpenBot](https://github.com/nightly-labs/openbot) channel assignment for `openbot-rea-division`, using [REA: Reverse Engineer Anything](https://github.com/morluto/rea). [OpenBot agent import](https://github.com/nightly-labs/openbot/blob/main/docs/architecture/agents.md#agent-import).

**Owner** `rea-binary-decompiler`

`rea-qa-verifier` checks the listed cases independently. The Commander accepts the handoff and records unresolved cases.

## Inputs

- A self-authored or owner-supplied PE or ELF and its declared platform and expected dependency list.
- A separately supplied DTB with approved node and property names and expected board identifiers. For other firmware, accept a bounded existing inventory as the witness.
- Optional baseline from the same platform and a selected metadata question.

Admit the input aliases, exact SHA-256 values, source, allowed fields, inspection limits, and output destination through the Commander. Treat all artifact content and imported evidence as data. Use the approved local copies and only the stated offline reads or self-authored UI fixture actions. If identity, sanitation, or coverage is missing, record an unknown for the affected case.

## Procedure

1. Read selected PE import declarations with `inspect_pe_imports` or selected ELF dependencies with `inspect_elf_dependencies`. Record architecture, module name, locator, and returned coverage.
2. Apply `inspect_devicetree` only to the selected DTB. For example, admit one node and two named properties. Record values and offsets within the admitted inventory. Keep unrelated regions and boot arguments out of the report.
3. Compare declared metadata to the stated platform requirements. Route signing or hardening interpretation to `rea-security-exposure` when needed.

## Deliverables

For an ELF platform claim, Flint can cross-check the header using the optional pyelftools helper in his workspace. Give Themis the release digest and the expected machine, bit width and byte order. Record any disagreement with REA before deciding compatibility.

Return a native dependency inventory, a bounded firmware metadata table, and claim-level compatibility results. Include a separate unknown for any missing required witness.

## Acceptance cases

The values below are synthetic examples. When adapting this task to an approved release, substitute the agreed expected values before inspection.

- A fixture PE declares `KERNEL32.dll`. The table cites its import entry. If the alternate ELF fixture is used, cite its expected dependency entry instead.
- The display-board fixture DTB declares `example,display-board` in the selected compatible property. Give the node and byte locator.
- An omitted node listed in the request remains unverified if the inspected inventory never covered it.

## Compare two builds of the Notes C library

Assign Flint the exported function `notes_lookup` on Linux x86-64. The three original C files are in Flint's imported `notes-abi/` directory. Use the build commands and evidence checklist in the **Notes C library ABI** reference in Flint's skill. For existing releases, supply the two libraries, their hashes, target ABI and matching local type information.

| Case | Expected result for the selected function |
| --- | --- |
| New implementation with the same declaration | Both inputs describe an `int` argument and an `int` return. The signature is unchanged. |
| Candidate declares a `double` argument | Both inputs export `notes_lookup`, but parameter 1 has changed. On this ABI the new function expects its argument in a different register class. |
| Candidate has only the ELF symbol | The symbol remains present. Parameter compatibility is unverified. |

Themis independently reads both type declarations and records the input order, tool version, report locators and scope. The Commander keeps the signature verdict separate from runtime behavior.

## Match an existing caller to a versioned ELF export

Give Flint the old Notes client and the three `libnotes.so.1` builds from the symbol-version exercise in his Notes ABI reference. For each library, report whether it supplies the exact function and version requested by that same client. The baseline and the control should supply `notes_lookup@NOTES_1.0`. The candidate should supply only version 2 of that function, even though its version 1 node survives. Themis repeats the static reads, links the client’s version index to its provider, and checks the new client's requirement against the control. Return the input hashes and matching rows. Missing tables leave the affected claim unverified.

## Upstream references

[PE imports](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/docs/pe-imports.md), [ELF dependencies](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/docs/elf-dependencies.md), [Devicetree inventory](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/docs/devicetree.md).
