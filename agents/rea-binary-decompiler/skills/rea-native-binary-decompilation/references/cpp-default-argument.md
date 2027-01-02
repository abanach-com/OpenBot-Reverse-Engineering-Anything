# Can an existing C++ caller still omit the argument?

Flint uses this [OpenBot](https://github.com/nightly-labs/openbot) TASK-05 exercise when a release promises that existing source code will still compile. The Notes baseline declares `page_limit(int limit = 20)`. The candidate removes only ` = 20`. A C++ compiler uses the visible default at the call site when the trailing argument is omitted. The default is separate from the function type. [C++ working draft N4950, default arguments](https://github.com/cplusplus/draft/blob/4e4de1df8ee941255b653b61d0a62050b34cf8c9/source/declarations.tex#L3915-L3926) · [Function type](https://github.com/cplusplus/draft/blob/4e4de1df8ee941255b653b61d0a62050b34cf8c9/source/declarations.tex#L4179-L4189).

## Compile the same client twice

Start in Flint's `imported/notes-cpp/` with GCC's C++ compiler available locally. Record the compiler version, the input hashes and both return codes. The commands check the bundled source without linking or running it.

```sh
export LC_ALL=C
g++ --version
sha256sum baseline/notes.hpp candidate/notes.hpp client.cpp explicit-client.cpp
for header in baseline candidate; do
    for client in client.cpp explicit-client.cpp; do
        status=0
        g++ -std=c++17 -I "$header" -fsyntax-only "$client" || status=$?
        printf '%s %s exit=%d\n' "$header" "$client" "$status"
    done
done
```

| Call | Baseline | Candidate |
| --- | --- | --- |
| `notes::page_limit()` | Compiles | Too few arguments for the declaration in the candidate header |
| `notes::page_limit(20)` | Compiles | Compiles |

A missing compiler or header, a failed baseline or an unrelated diagnostic leaves compatibility unverified. When the expected results hold, report the omitted-argument call as a source break. Themis repeats the checks with the same compiler, sources and flags.

## Link the previously compiled object

On Linux with GNU Binutils and Libabigail, use the same source directory as above. The following commands build only the exercise sources in a fresh directory. The stable include path keeps debug path differences out of the byte comparison. Each link consumes the object compiled once with the baseline header.

```sh
(
    set -eu
    export LC_ALL=C DEBUGINFOD_URLS=
    work=$(mktemp -d)
    cp -R baseline candidate client.cpp notes.cpp "$work/"
    cd "$work"
    mkdir include
    g++ -std=c++17 -I baseline -c client.cpp -o original.o
    for version in baseline candidate; do
        cp "$version/notes.hpp" include/notes.hpp
        lib="$version/libnotes.so.1"
        g++ -std=c++17 -O0 -g -fPIC -shared -Wl,-soname,libnotes.so.1 -I include notes.cpp -o "$lib"
        nm -DC --defined-only "$lib"
        g++ original.o "$lib" -o "$version/client"
        readelf -d "$version/client"
    done
    sha256sum baseline/libnotes.so.1 candidate/libnotes.so.1
    cmp baseline/libnotes.so.1 candidate/libnotes.so.1
    abidiff --no-default-suppression baseline/libnotes.so.1 candidate/libnotes.so.1
)
```

With GCC 13.3 on Linux x86-64, both libraries contained the same bytes and exported `notes::page_limit(int)`. Both links succeeded and recorded `libnotes.so.1` under `NEEDED`. Record the results for the tested toolchain. Leave runtime behavior unverified.
