# Catalog a shipped npm package

Use this [OpenBot](https://github.com/nightly-labs/openbot) workflow when a supplied ZIP contains installed npm packages and the reviewer wants their declared names, versions and licenses. The operator needs Python 3.10+ and two local executables. The release exercise was tested with [Syft 1.57.2](https://github.com/anchore/syft/releases/tag/v1.57.2) and [CycloneDX CLI 0.33.1](https://github.com/CycloneDX/cyclonedx-cli/releases/tag/v0.33.1). Obtain the executables from the maintainers and check their published digests. Both are optional.

From Aster's workspace, use one new output directory per approved input. If the executables are named differently or are outside PATH, pass their paths with `--syft` and `--cyclonedx`.

```sh
python imported/catalog_npm_release.py baseline.zip baseline-report
python imported/catalog_npm_release.py candidate.zip candidate-report
```

The helper takes a local snapshot of each ZIP and hashes those exact bytes. Syft reads npm package manifests through its JavaScript package cataloger. CycloneDX CLI validates the resulting JSON against version 1.6 of the format. Each output directory contains Syft's original `components.cdx.json` and a separate `receipt.json` with the ZIP and document digests. Reports can include file paths. Review them locally before sharing.

Give Mira both reports, the receipts from your run and the independently observed ZIP digests. From Mira's workspace, substitute those digests in this command.

```sh
python imported/compare_components.py baseline-report/components.cdx.json candidate-report/components.cdx.json --baseline-sha256 BASELINE_DIGEST --candidate-sha256 CANDIDATE_DIGEST --baseline-receipt baseline-report/receipt.json --candidate-receipt candidate-report/receipt.json
```

In the release test, two synthetic ZIPs each contained `node_modules/task05-renderer/package.json`. Mira reported a version change from 1.0.0 to 1.1.0 and a license change from MIT to Apache-2.0. File entries in Syft's output have their own rows. Count components of type `library` when reporting package changes.

The receipt records a local observation. It carries no publisher signature. For independent QA, Themis can rerun the catalog on the same input and compare the selected package fields. Each run can generate a different document serial number or timestamp. Read the resulting receipt with its own document. A valid schema establishes document structure. Package completeness and licensing decisions require separate evidence.
