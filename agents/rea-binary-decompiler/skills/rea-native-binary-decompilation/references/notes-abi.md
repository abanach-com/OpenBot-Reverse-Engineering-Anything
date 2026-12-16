# Notes C library ABI

Flint checks whether existing Linux x86-64 callers can still pass the first argument of `notes_lookup` as an `int`. All three builds export that name and use the same library name. The candidate changes the parameter to `double`. On the x86-64 System V ABI these types use different argument register classes. The body-only build provides a control with a changed implementation and the original signature. [x86-64 processor ABI](https://gitlab.com/x86-psABIs/x86-64-ABI/-/blob/master/x86-64-ABI/low-level-sys-info.tex).

## Build the three samples

Use a Linux x86-64 host with a C compiler, GNU Binutils, and Libabigail's `abidw` and `abidiff` prepared locally. Ubuntu 24.04 provides both ABI tools in `abigail-tools`. Start in Flint's `imported/notes-abi/` directory. The commands compile only the three supplied exercise sources into a fresh temporary directory. They never load the resulting libraries. Existing release libraries can go directly to inspection once their hashes and platform are confirmed.

```sh
export LC_ALL=C DEBUGINFOD_URLS=
work=$(mktemp -d) || exit 1
cp baseline.c body-only.c changed.c "$work/" && cd "$work" || exit 1
for build in baseline body-only changed; do
    cc -g -O0 -fPIC -shared -Wl,-soname,libnotes.so.1 "$build.c" -o "$build.so" || exit 1
done
strip --strip-debug -o stripped.so changed.so || exit 1
sha256sum baseline.so body-only.so changed.so stripped.so
cc --version
abidw --version
abidiff --version
```

## Read the evidence for one export

Check ELF class, byte order, machine, SONAME and the exact defined export for each input. Save a separate XML report for each. These commands keep debug lookups offline and omit build directory and source location details from the XML.

```sh
for build in baseline body-only changed stripped; do
    readelf -h "$build.so"
    readelf -d "$build.so" | grep SONAME
    readelf --dyn-syms --wide "$build.so" | grep -w notes_lookup
    abidw --no-corpus-path --no-comp-dir-path --no-show-locs "$build.so" > "$build.xml" || exit 1
done
```

In each XML, find the defined `elf-symbol` named `notes_lookup` and the `function-decl` whose `elf-symbol-id` matches it. In Libabigail 2.4 the declaration contains `parameter` and `return` elements. In 3.0 follow the declaration's `type-id` to the `function-type` containing them. Resolve both type references against the **same XML file**. Record the type names and widths. Themis can independently locate these records using the SONAME, symbol name and parameter position. [abidw manual](https://sourceware.org/libabigail/manual/abidw.html).

Compare baseline first and candidate second. Keep the report and exit code for each run. Libabigail uses a bit mask. The flags have values 1 (error), 2 (incorrect usage), 4 (ABI change) and 8 (incompatible change). A tool error leaves the comparison open. [abidiff exit codes](https://sourceware.org/libabigail/manual/abidiff.html#exit-code).

```sh
for build in body-only changed stripped; do
    status=0
    abidiff --no-default-suppression baseline.so "$build.so" > "$build.diff" || status=$?
    printf '%s exit=%d\n' "$build" "$status"
    cat "$build.diff"
done
```

| Candidate | Parameter 1 (baseline is 32-bit `int`) | Expected conclusion |
| --- | --- | --- |
| `body-only.so` | 32-bit `int`, return still 32-bit `int` | Same observed signature. Exit 0. Behavior is outside this check. |
| `changed.so` | 64-bit `double`, return still 32-bit `int` | Parameter 1 changed. Version 2.4 reported 4 and 3.0 reported 12 on this example. |
| `stripped.so` | Export present, no typed declaration | Signature unknown. Both versions returned 0 for this comparison in the absence of matching debug data. |

For a real release, preserve the two hashes, baseline order, platform, SONAME, selected symbol, each declaration and its resolved types, tool versions, exit code and diagnostic. Record any separately supplied matching debug file by hash. A missing declaration, unresolved type, or type data for a different export leaves the selected signature unverified. Keep the dynamic symbol observation as a separate finding. For Libabigail 3.0, `abidw --fail-no-debug-info` offers an additional whole-file check. Coverage of the individual declaration still requires reading the XML. [Libabigail 3.0 source](https://sourceware.org/git/?p=libabigail.git;a=commit;h=768011858b2f4742ca41cda5808ed88678f0eca6) · [OpenBot](https://github.com/nightly-labs/openbot).

## Rebuild the same source in two directories

Can another local build of this fixture reproduce the complete library while keeping the types of its public function? On Linux x86-64, use Bash, GCC and GNU Binutils. From Flint's workspace, run the packaged exercise with a new output directory. It uses the two reviewed sources beside the script, builds the libraries without loading them, and keeps the inputs, libraries and reports for Themis.

```sh
bash imported/notes-abi/rebuild-paths.sh notes-rebuild
cd notes-rebuild || exit 1
sha256sum -c SHA256SUMS
grep -h DW_AT_comp_dir left/plain.dwarf right/plain.dwarf left/mapped.dwarf right/mapped.dwarf
grep -h 'Build ID:' left/plain.notes right/plain.notes
```

All inputs to GCC have the relative name `notes.c`. Each build uses the same flags and output name. The mapped builds add `-ffile-prefix-map=PHYSICAL_DIRECTORY=/_/notes`, substituting their own physical directory. This makes the recorded compilation directory the same while preserving DWARF type information. The compiler, target, linker and reader versions are in `tools.txt`. [GCC 13.3 option](https://gcc.gnu.org/onlinedocs/gcc-13.3.0/gcc/Overall-Options.html#index-ffile-prefix-map) · [GCC 13.3 implementation](https://github.com/gcc-mirror/gcc/blob/b71f1de6e9cf7181a288c0f39f9b1ef6580cf5c8/gcc/file-prefix-map.cc).

| Pair | Expected on GCC 13.3, GNU Binutils 2.42, Linux x86-64 |
| --- | --- |
| `left/repeat.so` and `left/plain.so` | Repeating the build in place yields identical files. |
| `left/plain.so` and `right/plain.so` | The source and the extracted `.text` bytes agree. The ELF files differ. Each DWARF report names its own build directory. The GNU build IDs differ too. |
| `left/mapped.so` and `right/mapped.so` | Both directories read as `/_/notes`. The complete ELF files agree byte for byte. |
| `left/mapped.so` and `control/mapped.so` | The control builds `body-only.c` under the same filename. The source, `.text` and whole ELF bytes differ. Both declarations are still `int notes_lookup(int)`. |

Themis can use `cmp` on each original pair and on the corresponding `.text` files. For type evidence, run the following in the output directory, then resolve the parameter and return types in each XML as described above.

```sh
export DEBUGINFOD_URLS=
for dir in left right control; do
    abidw --no-corpus-path --no-comp-dir-path --no-show-locs "$dir/mapped.so" > "$dir/mapped.xml" || exit 1
done
abidiff --no-default-suppression left/mapped.so control/mapped.so
```

Give Sable the source and artifact hashes, the comparison outcomes and the scoped DWARF observations. Share directory aliases when reporting outside the build host. The `.text` comparison covers that section alone. Whole-file equality applies to the recorded toolchain, inputs and path variation. A different toolchain or an additional source of variation requires its own rebuild.

## Match a caller's required symbol version

An existing client can require a particular version of an exported function. Here all three libraries have the SONAME `libnotes.so.1`, both version nodes and the public C declaration `int notes_lookup(int)`. The question is whether each library supplies the version of that function recorded in the client. [GNU ld 2.42 version scripts and symbol aliases](https://sourceware.org/binutils/docs-2.42/ld.html#VERSION).

On Linux x86-64 with Bash, GCC and GNU Binutils, start in Flint's workspace. The script builds only the packaged sources in a new directory and records static reports without starting either client.

```sh
bash imported/notes-abi/build-versions.sh notes-versions
cd notes-versions || exit 1
sha256sum -c SHA256SUMS
readelf --version
grep -w UND old-client.dynsym | grep notes_lookup
cat old-client.versions old-client.dynamic
for release in baseline candidate control; do
    grep SONAME "$release/libnotes.so.1.dynamic"
    grep 'notes_.*@' "$release/libnotes.so.1.dynsym"
done
```

1. In the old client's dynamic symbol table, locate the undefined (`UND`) function `notes_lookup@NOTES_1.0`. Match its parenthesized version index to the entry under `File: libnotes.so.1` in the client's version needs. Confirm that library in its `NEEDED` entries. Repeat with the new client for `NOTES_2.0`.
2. In each provider, check the SONAME and the full name on each **defined** global function row. GNU readelf displays the default definition with `@@` and an additional, non-default definition with `@`. Either definition can supply a client requesting that exact version.
3. Record the client and provider hashes, reader version, requirement index, provider name and matching rows. For an absent pair, retain the complete dynamic table as evidence of coverage. A missing or unreadable version table leaves the match unverified.

| Library | Defined versions of `notes_lookup` | Old client requires 1.0 | New client requires 2.0 |
| --- | --- | --- | --- |
| Baseline | `@@NOTES_1.0` | Present | Absent |
| Candidate | `@@NOTES_2.0` | Absent | Present |
| Control | `@NOTES_1.0` and `@@NOTES_2.0` | Present | Present |

In the candidate, `notes_catalog_version@@NOTES_1.0` still explains why the old version node appears. Themis should cite the function associated with each version. These results cover the selected import and provider. Runtime evidence for another release requires a separate observation.
