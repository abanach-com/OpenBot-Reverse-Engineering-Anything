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

## Read a renamed JSON field

The `json-name` candidate changes one option on `notes.v1.Note.title`. Both versions declare a string at field 2. The baseline emits the key `title`. The candidate emits `caption` and also accepts the original Protobuf name `title`. The direction of a JSON exchange therefore matters. [ProtoJSON field names](https://protobuf.dev/programming-guides/json/#field-names-as-json-keys).

Start in the imported `notes-proto/` directory. Run each comparison individually and record its status and diagnostic. The subshell makes Buf resolve the inline configuration from the candidate module.

```sh
(cd json-name && buf breaking . --against ../baseline --disable-symlinks --error-format=json --config '{"version":"v2","breaking":{"use":["WIRE"]}}')
(cd json-name && buf breaking . --against ../baseline --disable-symlinks --error-format=json --config '{"version":"v2","breaking":{"use":["WIRE_JSON"]}}')
buf breaking json-name --against baseline --disable-symlinks --error-format=json
```

The binary rules (`WIRE`) return 0. Both `WIRE_JSON` and the packaged `FILE` rules return 100 with one `FIELD_SAME_JSON_NAME` for field 2. For a control, run the three comparisons with `baseline` as the candidate too. All three should return 0.

Use the same pinned Buf executable to write an original note with each schema. In a POSIX shell, these commands keep the generated messages in a fresh temporary directory. The note ID lets you see whether a reader kept the rest of the message when it dropped a field.

```sh
samples=$(mktemp -d)
for schema in baseline json-name; do
  printf '%s' 'id: "n1" title: "offline"' | buf convert "$schema" --disable-symlinks --type=notes.v1.Note --from='-#format=txtpb' --to="$samples/$schema.binpb"
  buf convert "$schema" --disable-symlinks --type=notes.v1.Note --from="$samples/$schema.binpb" --to="$samples/$schema.json"
done
cmp "$samples/baseline.binpb" "$samples/json-name.binpb"
for writer in baseline json-name; do
  for reader in baseline json-name; do
    for format in binpb json; do
      printf '%s -> %s (%s) ' "$writer" "$reader" "$format"
      buf convert "$reader" --disable-symlinks --type=notes.v1.Note --from="$samples/$writer.$format" --to='-#format=json'
      printf '\n'
    done
  done
done
```

The two binary files match. Every binary read recovers both values. For JSON, compare decoded field values with the table. Key order and whitespace can vary.

| JSON writer | Baseline reader | Candidate reader |
| --- | --- | --- |
| Baseline (`title`) | ID and title preserved | ID and title preserved, emitted as `caption` |
| Candidate (`caption`) | Only the ID survives | ID and title preserved |

Buf v1.76.0 returns 0 even for the JSON read that drops the title. Record the reader version, both directions, and which fields survive. A different client's handling of unknown fields needs its own observation.

## Review a release pair

Stage approved local schema files in two clean directories with the same module-relative layout. Use the reviewed fixture configuration for both copies and include its digest in the report. Resolve any imports from supplied local sources before comparison. Missing dependencies leave the result unverified. Record whether the question concerns FILE checks or a specific binary field. For a finding about a former number, Themis independently reads the baseline and candidate declarations and repeats the self-comparison. A claim about a deployed client also needs a build-matched observation.
