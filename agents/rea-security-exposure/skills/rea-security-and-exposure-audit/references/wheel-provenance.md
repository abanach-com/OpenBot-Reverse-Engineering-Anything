# Verify Python wheel provenance with PEP 740 offline

Use this [OpenBot](https://github.com/nightly-labs/openbot) check when TASK-05 requires publisher origin proof for a Python `.whl` alongside Aster's `inspect_wheel.py` inspection. Internal `RECORD` hashes establish consistency within the ZIP only. A modified wheel with a recalculated `RECORD` passes `--check-record` and still fails PEP 740 provenance verification.

The team ZIP installs `verify_wheel_provenance.py` in Sable's `imported/` directory. Prepare a trusted Python environment with `pypi-attestations==0.0.32` and `sigstore==4.6.0` (Apache-2.0) kept separate from the candidate wheel. Because `gh attestation verify` does not read PEP 740 `.provenance` files, Sable runs this helper against an explicit, reviewer-frozen Sigstore `trusted_root.json` file. [PEP 740](https://peps.python.org/pep-0740/) · [pypi-attestations v0.0.32](https://github.com/pypi/pypi-attestations/tree/v0.0.32) · [sigstore-python v4.6.0](https://github.com/sigstore/sigstore-python/tree/v4.6.0)

## Why explicit trusted roots and Fulcio OID checks are required

1. `pypi_attestations.Attestation.verify(..., offline=True)` reads the Sigstore library's built-in root instead of accepting an explicit `--trusted-root` file frozen by the reviewer. `verify_wheel_provenance.py` loads `TrustedRoot.from_file` from the pinned `--trusted-root` path only.
2. `GitHubPublisher` accepts an `environment` field, yet `_GitHubTrustedPublisherPolicy` ignores it because Fulcio certificates do not encode GitHub environment names and the `publisher` object inside PyPI's `.provenance` JSON is unsigned metadata. It also omits Fulcio X.509 checks for numeric repository ID (`1.3.6.1.4.1.57264.1.15`), source commit digest (`.13`), source ref (`.14`), and runner environment (`.11`). `verify_wheel_provenance.py` checks those certificate extensions explicitly against the frozen release policy. [Fulcio OID reference](https://github.com/sigstore/fulcio/blob/v1.10.2/docs/oid-info.md)

## Prepare the public examples

Stage the public PyPI wheels, their PEP 740 provenance documents, and a frozen Sigstore production trusted root in an empty directory `pep740-fixtures` on a connected machine. Record the trusted-root retrieval date and SHA-256 values before moving the directory offline. [pip 25.0.1 metadata](https://pypi.org/pypi/pip/25.0.1/json) · [packaging 26.4 metadata](https://pypi.org/pypi/packaging/26.4/json)

```sh
mkdir -p pep740-fixtures && cd pep740-fixtures
curl --fail --location --silent --show-error -o pip-25.0.1-py3-none-any.whl \
  https://files.pythonhosted.org/packages/c9/bc/b7db44f5f39f9d0494071bddae6880eb645970366d0a200022a1a93d57f5/pip-25.0.1-py3-none-any.whl
curl --fail --location --silent --show-error -H "Accept: application/vnd.pypi.integrity.v1+json" \
  -o pip-25.0.1-py3-none-any.whl.provenance.json \
  https://pypi.org/integrity/pip/25.0.1/pip-25.0.1-py3-none-any.whl/provenance
curl --fail --location --silent --show-error -o packaging-26.4-py3-none-any.whl \
  https://files.pythonhosted.org/packages/ba/7b/5504f91c9c2733f693d7759e50ede5d27119d4da7e5836c46d3b5ff81d56/packaging-26.4-py3-none-any.whl
curl --fail --location --silent --show-error -H "Accept: application/vnd.pypi.integrity.v1+json" \
  -o packaging-26.4-py3-none-any.whl.provenance.json \
  https://pypi.org/integrity/packaging/26.4/packaging-26.4-py3-none-any.whl/provenance
python3 -c 'from pathlib import Path; from sigstore.models import ClientTrustConfig; Path("trusted_root.json").write_text(ClientTrustConfig.production(offline=False).trusted_root._inner.to_json(), encoding="utf-8")'
```

Use these SHA-256 digests when pinning the four public inputs:

- `pip-25.0.1-py3-none-any.whl`: `c46efd13b6aa8279f33f2864459c8ce587ea6a1a59ee20de055868d8f7688f7f`
- `pip-25.0.1-py3-none-any.whl.provenance.json`: `edb42b23b4961b75200dc345ea295fdc26890ff7945d158d40fb97a553e4bedf`
- `packaging-26.4-py3-none-any.whl`: `81383611a09c1bc0b08b76e0fd5829d7c6824c65b27a6aee339da133f4233ea2`
- `packaging-26.4-py3-none-any.whl.provenance.json`: `763dd3ea51fdff6f7cff936b9c1093a433ea52d698e36a665a844b716c2cabf6`

## Run the offline verification controls

From Sable's imported workspace, run the `pip` 25.0.1 and `packaging` 26.4 controls offline against the frozen `trusted_root.json`:

```sh
python3 -IB imported/verify_wheel_provenance.py pep740-fixtures/pip-25.0.1-py3-none-any.whl \
  --provenance pep740-fixtures/pip-25.0.1-py3-none-any.whl.provenance.json \
  --trusted-root pep740-fixtures/trusted_root.json \
  --repo pypa/pip --workflow release.yml --repo-id 1446467 \
  --source-ref refs/tags/25.0.1 --source-digest bc7c88cb3de9c9af769c51517833ea48bbe70d9a \
  --wheel-sha256 c46efd13b6aa8279f33f2864459c8ce587ea6a1a59ee20de055868d8f7688f7f \
  --provenance-sha256 edb42b23b4961b75200dc345ea295fdc26890ff7945d158d40fb97a553e4bedf

python3 -IB imported/verify_wheel_provenance.py pep740-fixtures/packaging-26.4-py3-none-any.whl \
  --provenance pep740-fixtures/packaging-26.4-py3-none-any.whl.provenance.json \
  --trusted-root pep740-fixtures/trusted_root.json \
  --repo pypa/packaging --workflow publish.yml --repo-id 19837758 \
  --source-ref refs/heads/main --source-digest 8fb1b46edad14e6fa2f0af581d65d7567f70e3b0 \
  --wheel-sha256 81383611a09c1bc0b08b76e0fd5829d7c6824c65b27a6aee339da133f4233ea2 \
  --provenance-sha256 763dd3ea51fdff6f7cff936b9c1093a433ea52d698e36a665a844b716c2cabf6
```

Note that `packaging` 26.4 was published from `workflow_dispatch` on `refs/heads/main`; requiring `--source-ref refs/tags/26.4` reports a `mismatch` even though the cryptographic signature and repository ID match.

| Offline control | Expected result |
| --- | --- |
| `pip` 25.0.1 with matching policy and `trusted_root.json` | `status: "verified"`, `predicate_type: "https://docs.pypi.org/attestations/publish/v1"`, all Fulcio claims match |
| `packaging` 26.4 with `refs/heads/main` vs `refs/tags/26.4` | `verified` for `refs/heads/main`; `mismatch` (`source_ref mismatch`) when requiring `refs/tags/26.4` |
| Disposable `pip` copy modified and re-hashed in `RECORD` | `inspect_wheel.py --check-record` passes (`437` files, `match`), while `verify_wheel_provenance.py` reports `mismatch` (`subject sha256 mismatch`) |
| Unmodified `pip` copy renamed to `evil_pip-25.0.1-py3-none-any.whl` | `mismatch` (`subject name mismatch`) |
| Wrong `--repo pypa/other` or `--workflow other.yml` | `mismatch` from X.509 Trusted Publisher policy |
| Wrong `--repo-id 9999999` on valid `pypa/pip` provenance | `mismatch` (`repo_id mismatch: 1446467 != 9999999`) |
| Different `TrustedRoot` file (such as Sigstore staging root) | `mismatch` (trust chain rejected against the pinned root) |
| Missing `.provenance` file (without `--provenance-sha256`) | `unverified` (`missing provenance`) |
| SHA-256 pin mismatch, malformed JSON, or missing Python packages | Exit code `2` with no JSON on stdout (`Unverified:` on stderr) |

Themis independently recomputes the wheel, provenance, and trusted-root digests, checks the same positive and negative controls, and keeps the unsigned `unsigned_bundle_publisher.environment` field non-authoritative in the release decision.
