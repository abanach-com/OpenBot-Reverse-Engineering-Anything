# Verify build provenance offline

Use this [OpenBot](https://github.com/nightly-labs/openbot) check when the release policy names a GitHub repository and a workflow that may sign for it. Sable checks the signed statement against the supplied file. Themis repeats the check with the same policy.

## Agree on the inputs

Before opening the attestation, record the expected repository, signer workflow, required source commit or ref, and predicate type. Obtain that policy from the release owner or an independently approved release record. For a reusable workflow, identify the workflow that actually signs. Keep the approved artifact, its attestation bundle, and independently obtained trusted roots as three separate inputs. Record their SHA-256 values, the origin and retrieval date of the roots, and the verifier version.

## Verify this team's import ZIP

Starting with v1.24.0, each team release includes the import ZIP, its checksum and a detached Sigstore bundle named `OpenBot-Reverse-Engineering-Anything.zip.sigstore.json`. The tag workflow signs the ZIP from the completed validation job. This lets a recipient check the downloaded bytes before importing any agents.

1. Agree on the release tag and its full Git commit through the reviewer's trusted release record. Set `RELEASE_TAG` and `RELEASE_COMMIT` to those values. For an annotated tag, use the commit the tag points to.
2. Stage the ZIP and its matching bundle from that release in the offline directory. Prepare `trusted-root.jsonl` independently using `gh attestation trusted-root` on a trusted connected machine. Use a GitHub CLI that supports the flags below.
3. Run this command in Bash in the offline directory. Keep the JSON result with the approved policy.

```sh
zip=OpenBot-Reverse-Engineering-Anything.zip
repo=abanach-com/OpenBot-Reverse-Engineering-Anything
gh attestation verify "$zip" --bundle "$zip.sigstore.json" \
  --repo "$repo" --signer-workflow "$repo/.github/workflows/validate.yml" \
  --source-ref "refs/tags/${RELEASE_TAG:?set the approved tag}" \
  --source-digest "${RELEASE_COMMIT:?set the approved full commit}" \
  --predicate-type https://slsa.dev/provenance/v1 --deny-self-hosted-runners --custom-trusted-root trusted-root.jsonl --format json
```

Sable records the matching subject SHA-256, signer, tag and commit from the verified result. Themis repeats the original check, then changes one input at a time for three controls. Change one byte in a **copy** of the ZIP, supply the preceding release tag with the original ZIP, and supply the preceding commit with the original tag and ZIP. Each control must fail its matching requirement. If the bundle or trusted roots are missing, record **origin unverified**, even if the published checksum matches. [GitHub CLI verification options](https://cli.github.com/manual/gh_attestation_verify).

## Prepare the public example

This exercise uses the Linux x64 archive from the [GitHub CLI v2.106.0 release](https://github.com/cli/cli/releases/tag/v2.106.0) as data. Leave it unopened. Use an installed GitHub CLI as the verifier. Stage the three inputs in an empty directory on a connected machine.

```sh
gh release download v2.106.0 --repo cli/cli --pattern gh_2.106.0_linux_amd64.tar.gz
gh attestation download gh_2.106.0_linux_amd64.tar.gz --repo cli/cli
gh attestation trusted-root > trusted-root.jsonl
```

Use a shell that preserves native output bytes for redirection, such as Bash or PowerShell 7.4+. Rename the digest-named JSONL bundle from the download step to `attestations.jsonl`. Transfer all three files to the offline review directory. In production, obtain the roots through the reviewer's trusted channel. Record the trust snapshot date so an offline result can be interpreted later. [GitHub offline verification guide](https://docs.github.com/en/actions/how-tos/secure-your-work/use-artifact-attestations/verify-attestations-offline).

## Check the artifact

The archive's expected SHA-256 is `a476449fa9625413c54a3734eded62e9e480e49f421ff08e7f3b3879c059a033`. The release tag points to commit `529111a21612ff1e29dc45e567a157df24e0e243`. The example policy requires that commit and the repository's deployment workflow. [Tagged workflow](https://github.com/cli/cli/blob/529111a21612ff1e29dc45e567a157df24e0e243/.github/workflows/deployment.yml).

```sh
gh attestation verify gh_2.106.0_linux_amd64.tar.gz --bundle attestations.jsonl --custom-trusted-root trusted-root.jsonl --repo cli/cli --signer-workflow cli/cli/.github/workflows/deployment.yml --source-digest 529111a21612ff1e29dc45e567a157df24e0e243 --predicate-type https://slsa.dev/provenance/v1 --format json
```

On success, find the archive's digest under `verificationResult.statement.subject`. One statement can cover several artifacts. Record the matching subject and predicate type. In `verificationResult.signature.certificate`, record `buildSignerURI`, `sourceRepositoryDigest` and `sourceRepositoryRef`. Interpret the repository identity as of signing. Comparing independent builds requires its own evidence.

| Case | Expected result with the public example |
| --- | --- |
| Original file and approved policy | Exit 0, with a matching subject and a verified SLSA provenance statement. The certificate records `refs/heads/trunk`. |
| One byte changed in a disposable copy | Verification rejects the copy against the original bundle. Preserve the original for the other checks. |
| Original file, signer workflow changed to `cli/cli/.github/workflows/other.yml` | Verification rejects the signer policy. |
| Original file, additionally require `--source-ref refs/tags/v2.106.0` | Verification rejects the ref policy. A release tag and the ref used to run a workflow can differ at the same commit. |
| Bundle, independently trusted roots or verifier unavailable | Report **unverified** and identify the missing prerequisite. |

For a release decision, a verified subject and identity satisfying every required policy field can pass. A demonstrated mismatch fails the corresponding requirement. A generic verification error alone leaves the cause unknown. Missing evidence leaves the requirement unverified. Keep the approved policy unchanged during the decision. Share the scoped verdict and evidence locator with Orion.
