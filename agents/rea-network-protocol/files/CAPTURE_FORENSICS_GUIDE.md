# Capture Forensics Guide

Use this runbook on [OpenBot](https://github.com/nightly-labs/openbot) channel tasks with [REA: Reverse Engineer Anything](https://github.com/morluto/rea).

## Admit the input

Require a sanitized capture with fixture/build alias, exact digest, known format, and approved fields. Ask for the smallest relevant fixture slice. If any record exposes literal addresses, sensitive headers, or payloads outside the approved subset, stop working on that input and request a replacement.

## Select the offline read

| Input | Read | Report |
| --- | --- | --- |
| HAR, SAZ, or qlog from a synthetic fixture | `inspect_web_network_capture` and a supported bounded `inspect_analysis_view` | Capture format, record count, synthetic label, or category |
| Local OpenAPI document | `inspect_api_contract` | Declared methods and approved schema facts |
| Sanitized local PCAP | Supplied, preselected frame metadata or `inspect_pcap_capture` for the admitted synthetic file | Bounded frame count, ordinal, and protocol label |
| Supplied Protobuf descriptor facts | Use the supplied descriptor table and any already decoded approved capture projection | Message and field numbers and types, plus undecoded statuses |

Decode only the admitted synthetic subset. Record the artifact digest, retained parent or locator, selection boundary, and parser coverage. Leave partial pages and unknown fields visible. Work entirely from files and retained evidence. Keep recorded addresses and payload values out of the report.

## Example check

An offline fixture contract declares a successful list operation. Its selected traffic record has a matching method and a 2xx status class, and the supplied Protobuf descriptor declares field 1 as a string. Report each fact with its own locator. Missing coverage remains unverified.

## Upstream references

[Offline web captures](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/docs/guides/web/web-network-captures.md), [OpenAPI contracts](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/docs/api-contracts.md), [PCAP inspection](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/docs/guides/data/pcap-analysis.md).
