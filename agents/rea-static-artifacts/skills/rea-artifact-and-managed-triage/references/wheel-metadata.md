# Check a wheel's declared identity and Python requirement

Aster can inspect a supplied Python wheel for [OpenBot](https://github.com/nightly-labs/openbot) without installing it. Use this check when TASK-05 names a release file and a target Python version. Freeze the original filename as well as its SHA-256. Renaming a wheel changes a source of identity evidence while leaving its bytes unchanged.

The team ZIP installs `inspect_wheel.py` in Aster's `imported/` directory. When installing the skill alone, take the helper from `agents/rea-static-artifacts/files/` at the same team tag. Prepare a trusted Python environment with the optional PyPA `packaging` library. The tested version is 25.0. Keep the helper and its installed dependencies separate from the wheel under review. [PyPA packaging 25.0](https://github.com/pypa/packaging/tree/25.0).

## Public example

Obtain the wheel for `packaging` 25.0 and verify its published SHA-256. Store it as a data file on the review host. The following command runs offline from Aster's workspace and reads the file from the current directory. [PyPI release files and hashes](https://pypi.org/project/packaging/25.0/#files).

```sh
python -B imported/inspect_wheel.py packaging-25.0-py3-none-any.whl --python 3.12.0 --sha256 29572ef2b1f17581046b3a2227d5c611fb25ec70ca1ba8554b24b0e69331a484
```

Expect the member `packaging-25.0.dist-info/METADATA`, declared name `packaging`, version `25.0`, and `true` for both identity checks. The `Requires-Python` declaration is `>=3.8`. Repeat the command with `--python 3.7.0` on the same bytes. The result changes from `allowed` to `excluded`. The interpreter running the reader can differ from either target.

## Interpret the report

- `name_matches` compares the filename, top-level metadata directory and declared Name with PyPA name normalization. `version_matches` compares the same three version values using PEP 440 equality. For example, `Demo.Notes` and `demo_notes` name the same project, and versions `1.0` and `1.0.0` compare equal. [Name normalization](https://packaging.python.org/en/latest/specifications/name-normalization/) · [Wheel format](https://packaging.python.org/en/latest/specifications/binary-distribution-format/).
- `python_result` evaluates the declared specifier for a supplied final interpreter version such as `3.12.0`. A missing field gives `undeclared`. A parseable declaration applies to the member identified in the report. Resolve identity mismatches before assigning that result to the intended release. Platform tags, ABI, dependencies and actual runtime behavior need separate evidence. [Requires-Python](https://packaging.python.org/en/latest/specifications/core-metadata/#requires-python).
- Exit code 0 means the reader produced JSON. Read both identity flags and the interpreter verdict for the acceptance decision. Exit code 2 with no JSON means the input could not be verified. Examples include a digest mismatch, duplicate identity headers and ambiguous metadata members.

The reader hashes one in-memory snapshot of a regular local wheel up to 32 MiB. It opens only one top-level `.dist-info/METADATA` member, stored or deflated, up to 256 KiB. It reads no package modules and writes no extracted files. This is a declaration check. Wheel RECORD integrity and signer provenance have their own acceptance criteria.
