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

The default check reads a single snapshot of a regular local wheel up to 32 MiB. It opens one top-level `.dist-info/METADATA` file, stored or deflated, up to 256 KiB.

## Compare filename and WHEEL compatibility tags

A release filename can advertise a different interpreter, ABI or platform from the `Tag:` fields inside the wheel. Aster can compare those declarations using the same wheel snapshot and original filename. For the public control above, both sources declare `py3-none-any`. [PyPA wheel format](https://packaging.python.org/en/latest/specifications/binary-distribution-format/#file-contents) · [Compressed tag sets](https://packaging.python.org/en/latest/specifications/platform-compatibility-tags/#compressed-tag-sets).

```sh
python -IB imported/inspect_wheel.py packaging-25.0-py3-none-any.whl --python 3.12 --sha256 29572ef2b1f17581046b3a2227d5c611fb25ec70ca1ba8554b24b0e69331a484 --check-tags
```

Themis can independently expand the last three filename fields by taking each combination of their dot-separated values. For example, `py310.py311-none-any` declares two tags. Compare the resulting set with every expanded `Tag:` header in the top-level `WHEEL` beside `METADATA`. Order and duplicate declarations do not change the set.

- **Match.** `tags.filename_tags` and `tags.wheel_tags` agree.
- **Mismatch.** Keep the wheel digest, `tags.member`, `tags.filename_only` and `tags.wheel_only`. Report a metadata warning. Whether the release runs on a particular platform requires a separate test.
- **Unverified.** A missing member, missing tags, unsupported wheel format or unusable tag can leave the comparison undecided. Read the reason in the JSON report. Ambiguous members, malformed headers or unreadable data give exit code 2.

To repeat the packaged test after building the team ZIP, run the command below. Its synthetic wheel has matching tags in reverse order. Removing one declaration and recalculating the complete `RECORD` leaves file integrity at `match`, while the tag check reports `py311-none-any` only in the filename.

```sh
python -B scripts/test_wheel_metadata.py WheelMetadataTests.test_filename_and_wheel_tags_with_consistent_record
```

## Check files against RECORD

When the agreed scope includes the package contents, Aster can compare the regular files in that same snapshot with the CSV rows in its metadata directory's `RECORD`. Use the original release filename and the agreed whole-wheel digest. The following example uses the public sample above. [Wheel format](https://github.com/python/packaging.python.org/blob/5a968d27591a17eee361fcdab707d6532ee69276/source/specifications/binary-distribution-format.rst#the-dist-info-directory).

```sh
python -B imported/inspect_wheel.py packaging-25.0-py3-none-any.whl --python 3.12.0 --sha256 29572ef2b1f17581046b3a2227d5c611fb25ec70ca1ba8554b24b0e69331a484 --check-record
```

Expect `record.status` to be `match`, with 22 files checked and no excluded signatures. Each ordinary file must have a row, and every row must refer to an archive file. The checker compares the number of uncompressed bytes and their digest. The self-row ends in two empty fields. The checker skips explicit directories and reports any deprecated `RECORD.jws` or `RECORD.p7s` signature files excluded from hashing.

| Synthetic change | Expected result |
| --- | --- |
| Replace the six bytes `alpha\n` with `omega\n` and retain the original row | `hash-mismatch` on that file |
| Remove the row and keep the file | `missing-row` |
| Remove the file and keep its row | `missing-file` |
| Change only the file's declared length | `size-mismatch` |
| Put a zero in the size field of the self-row | `invalid-self-row` |
| Recompute the file's row after changing its contents | `match` against the new declaration |

A mismatch reports the first discrepancy and its path. Exit code 0 means the JSON is ready to read, including a possible mismatch. Unsupported or ambiguous input produces exit code 2 with no verdict. This check supports stored or deflated regular files with declared sizes and SHA-256, SHA-384 or SHA-512 digests in unpadded URL-safe Base64. It accepts at most 2,048 archive entries and CSV rows, a 256 KiB RECORD, 8 MiB per file and 32 MiB total uncompressed. The checker reads member bytes in memory and writes no extracted files.

For an independent check, Themis compares the wheel's regular-file list with the CSV paths in both directions. For a disputed row, read its member from the same wheel, count its bytes, hash them using the named algorithm and encode the digest with URL-safe Base64 with trailing padding removed. Preserve the wheel digest, member path, declared value and measured value. A match establishes consistency with a declaration inside the wheel. Publisher identity requires independent provenance evidence: hand off the frozen wheel filename, SHA-256, and any `.provenance` file to `rea-security-exposure` for offline PEP 740 verification, because a modified copy with a recalculated `RECORD` still passes `--check-record`.

## Locate the source for a console command

Use `--console-script NAME` when a release promises a named command with Python source in the wheel. Freeze the exact command name and the release requirement before checking. Entry point names are case-sensitive. Read the selected wheel as data with the same trusted interpreter used for the identity check. [PyPA entry points](https://github.com/python/packaging.python.org/blob/585cc8c019b905dc50e03a331ad45a0b1e6d3bac/source/specifications/entry-points.rst).

For a public control, obtain the wheel for pip 25.0.1 and compare its SHA-256 with the published digest. From Aster's workspace run the following command offline. [PyPI release file metadata](https://pypi.org/pypi/pip/25.0.1/json).

```sh
python -IB imported/inspect_wheel.py pip-25.0.1-py3-none-any.whl --python 3.12.0 --sha256 c46efd13b6aa8279f33f2864459c8ce587ea6a1a59ee20de055868d8f7688f7f --check-record --console-script pip
```

Expect `record.status` to be `match` with 437 checked files. In `pip-25.0.1.dist-info/entry_points.txt` the `pip` command declares `pip._internal.cli.main:main`. The console report gives `source-present` and the member `pip/_internal/cli/main.py`. Themis can independently read the named section and look up that member in the ZIP directory.

The reader checks the named module as a `.py` file or a package's `__init__.py`, at the wheel root and in the matching `.data/purelib/` and `.data/platlib/` directories. [Wheel installation layout](https://packaging.python.org/en/latest/specifications/binary-distribution-format/).

| Console result | Interpretation |
| --- | --- |
| `source-present` | One source path matches. Loading the module, resolving the callable and executing the command are outside this check. |
| `no-source-member` | The command is declared and no matching source path was found. This fails a requirement to ship that Python source. A native, generated or dependency-provided target leaves runtime availability unverified. |
| `undeclared` | The metadata directory has no entry point file, or the exact command is absent from its `console_scripts` group. |

Read the JSON verdicts even when the process exits successfully. An ambiguous source match, unreadable declaration file or unsupported target syntax exits with code 2 and leaves the check unverified. For the packaged regression test, compare the two synthetic Notes wheels in `scripts/test_wheel_metadata.py`. After omission of the command's source and regeneration of `RECORD`, the file integrity check still succeeds and the console check reports `no-source-member`.

## Check positional arguments across releases

A caller can receive a different result after a parameter moves, even if the call succeeds and both wheels pass their metadata and RECORD checks. Ask which public function and existing call the release promises to support. Keep the two wheel digests, exact source member and definition line with the comparison. [Python call semantics](https://docs.python.org/3/reference/expressions.html#calls) · [Griffe parameter-move case](https://github.com/mkdocstrings/griffe/issues/247).

For the Notes exercise, Orion runs `python -IB imported/make_release_pair.py --wheel-api notes-api` in the Commander's workspace. Give Aster the three wheels and their printed digests. From Aster's workspace, inspect the baseline with the command below. Repeat with the original filenames and printed digests for versions 1.1 and 2.0.

```sh
python -IB imported/inspect_wheel.py notes_api-1.0-py3-none-any.whl --python 3.12 --sha256 f000772ae1ff969f7518fb8282e1c1ea75ef0c3590759b991b42ba7af75645d2 --check-record --parameters notes_api.py notes_window
```

The `parameters` object records the names in declaration order. To trace a positional argument, count across `positional_only` followed by `positional_or_keyword`. A parameter in `keyword_only` receives a value only when named. All three fixture wheels should pass RECORD. Each Notes call below returns the pair `(limit, offset)`.

| Notes wheel | Second positional parameter | `notes_window("draft", 2)` | `notes_window("draft", limit=2)` | `notes_window("draft")` |
| --- | --- | --- | --- | --- |
| 1.0 baseline | `limit` | `(2, 0)` | `(2, 0)` | `(10, 0)` |
| 1.1 adds keyword-only `offset` | `limit` | `(2, 0)` | `(2, 0)` | `(10, 0)` |
| 2.0 inserts `offset` before `limit` | `offset` | `(10, 2)` | `(2, 0)` | `(10, 0)` |

Themis can reproduce all nine calls from a source checkout after building the team ZIP. The test generates its own three Notes wheels and launches a fresh interpreter for each one.

```sh
python -B scripts/test_wheel_metadata.py WheelMetadataTests.test_packaged_notes_argument_order_and_consumer
```

For a supplied release, the helper reads one explicit `.py` member of at most 64 KiB with the review interpreter's syntax parser. It records a single undecorated top-level definition. A missing, ambiguous or unsupported definition gives exit code 2. The report describes the source declaration only. Re-exports, later assignments, dynamic dispatch, defaults and runtime behavior require separate evidence. Keep supplied wheels as data and mark a consumer outcome unverified until there is an independent witness for that call.
