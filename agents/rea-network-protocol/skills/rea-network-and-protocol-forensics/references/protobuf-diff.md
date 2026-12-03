# Compare Protobuf field numbers across releases

Delta can use this [OpenBot](https://github.com/nightly-labs/openbot) exercise to check whether a release still declares a field under its earlier number. Binary Protobuf messages identify fields by number. Moving a field from 2 to 4 changes which key a reader recognizes, even when both schemas compile. [Protocol Buffers field numbers](https://protobuf.dev/programming-guides/proto3/#assigning).

## Compare the Notes schemas

Use a locally installed Buf CLI from [v1.76.0](https://github.com/bufbuild/buf/releases/tag/v1.76.0). Verify its published checksum during setup. From Delta's `imported/notes-proto/` directory, record the output of `buf --version` and the SHA-256 of each input's `notes.proto` and `buf.yaml`. Each directory is a self-contained module. Its configuration selects the FILE checks, which cover source declarations as well as binary field numbering. These examples need no registry, plugins, or capture.

Run each command separately and record its exit status. The candidate is the first argument. The baseline follows `--against`.

```sh
buf breaking baseline --against baseline --disable-symlinks --error-format=json
buf breaking added --against baseline --disable-symlinks --error-format=json
buf breaking renumbered --against baseline --disable-symlinks --error-format=json
```

| Candidate | Expected exit | What to check |
| --- | --- | --- |
| Baseline again | 0 | No diagnostic. Both inputs declare `notes.v1.Note.title` as field 2. |
| Added | 0 | No diagnostic. The new `body` field uses number 3. |
| Renumbered | 100 | One `FIELD_NO_DELETE` diagnostic. It identifies the former field 2, named `title`, on `Note`. The candidate declares `title` as field 4. |

Buf emits a JSON object per diagnostic. Preserve the rule ID, file, message name and field number. A syntax error can also return 100 with type `COMPILE`. If compilation fails, the comparison has no compatibility verdict. [Buf breaking rules](https://buf.build/docs/breaking/rules/#field_no_delete).

## Review a release pair

Stage approved local schema files in two clean directories with the same module-relative layout. Use the reviewed fixture configuration for both copies and include its digest in the report. Resolve any imports from supplied local sources before comparison. Missing dependencies leave the result unverified. Record whether the question concerns FILE checks or a specific binary field. For a finding about a former number, Themis independently reads the baseline and candidate declarations and repeats the self-comparison. A claim about a deployed client also needs a build-matched observation.
