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
