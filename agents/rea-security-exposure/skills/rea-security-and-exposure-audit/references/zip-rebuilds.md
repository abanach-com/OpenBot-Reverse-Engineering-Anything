# Explain a ZIP rebuild mismatch

Sable uses this [OpenBot](https://github.com/nightly-labs/openbot) exercise when two runs of a build produce different ZIPs. First record the source and build instructions, the declared build environment, and the SHA-256 of both outputs. A byte difference fails a requirement to reproduce this ZIP exactly. An explanation helps the maintainer choose a fix. [Definition of reproducible builds](https://reproducible-builds.org/docs/definition/).

## Run the controls

In Orion's imported workspace, run `python make_release_pair.py --rebuilds task05-rebuilds` with a new destination. Give Sable the six ZIPs and Orion's printed digests. In a review directory containing that folder and Sable's imported `compare_zip_member.py`, run the following command. Substitute each candidate from the table for `date.zip`.

```sh
python compare_zip_member.py task05-rebuilds/baseline.zip task05-rebuilds/date.zip --member config.json
```

| Candidate | Whole ZIP bytes | Uncompressed member SHA-256 | Expected evidence |
| --- | --- | --- | --- |
| `repeat.zip` | Equal | Equal | Independent write with identical settings. Zero differing offsets. |
| `date.zip` | Different | Equal | The day changes from January 1 to January 2, 2020. Exactly two bytes differ. |
| `content.zip` | Different | Different | The 15-byte member changes from revision 1 to 2 with the same date. |
| `both.zip` | Different | Different | The date and the payload both change. |
| `deflated.zip` | Different | Equal | The compression method changes from stored (0) to deflate (8). |

The reader uses standard Python. It reads two local ZIPs, each up to 8 MiB, and one uniquely named regular file in each. The selected file must be stored or deflated, unencrypted, and at most 8 MiB uncompressed. Compare its reported archive hashes against the intake record. Exit 0 means the comparison ran, including when the bytes differ. Exit 2 leaves the comparison unverified. No archive member needs to be written to disk.

## Verify the date-only explanation

For the single-entry date control, `zip_byte_differences` has count 2 and zero-based decimal offsets 12 and 70 (hexadecimal `0C` and `46`). Themis can use a locally installed [zipdetails v4.009](https://github.com/pmqs/zipdetails/releases/tag/v4.009) to inspect both copies.

```sh
zipdetails --utc --redact task05-rebuilds/baseline.zip
zipdetails --utc --redact task05-rebuilds/date.zip
```

In this fixture the four-byte modification time/date fields begin at hex `0A` in the local header and hex `44` in the central header. Each changed byte falls in the date part of one field. The independent reports show the same one-day shift, and the two offsets cover the complete raw difference. These positions depend on the layout of this fixture.

In a release review, have Themis independently compute the container hashes and hash the decompressed bytes of each approved member with a second reader. Confirm matching names, entry counts and coverage. The helper reports at most the first 16 offsets for equal-length ZIPs and omits the offset comparison for unequal lengths. An equal hash for one selected file establishes only that file's content match. Leave unexamined members and unexplained bytes open. Record each build's environment before drawing a conclusion about reproducibility across environments.
