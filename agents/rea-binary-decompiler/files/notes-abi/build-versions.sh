#!/usr/bin/env bash
# Build the original Notes symbol-version exercise for https://github.com/nightly-labs/openbot.
set -euo pipefail
unset CDPATH
export LC_ALL=C DEBUGINFOD_URLS=

if [[ $# != 1 ]]; then
    echo "Usage: bash build-versions.sh NEW_DIRECTORY" >&2
    exit 2
fi
sources=$(cd -P -- "$(dirname -- "$0")" && pwd -P)
mkdir -- "$1"
cd -- "$(realpath -- "$1")"
cp -- "$sources"/{versioned.c,version-client.c,notes.map} .

build_library() {
    local release=$1
    shift
    mkdir -- "$release"
    gcc -O0 -fPIC -shared -Wl,-soname,libnotes.so.1 -Wl,--version-script=notes.map \
        "$@" versioned.c -o "$release/libnotes.so.1"
}
build_library baseline -DOLD_ONLY
build_library candidate -DNEW_ONLY
build_library control
gcc version-client.c -Lbaseline -l:libnotes.so.1 -Wl,-z,now -o old-client
gcc version-client.c -Lcandidate -l:libnotes.so.1 -Wl,-z,now -o new-client

for elf in old-client new-client {baseline,candidate,control}/libnotes.so.1; do
    readelf --wide --dyn-syms "$elf" > "$elf.dynsym"
    readelf --wide --version-info "$elf" > "$elf.versions"
    readelf --wide --dynamic "$elf" > "$elf.dynamic"
done
sha256sum -- *.c notes.map old-client new-client */libnotes.so.1 > SHA256SUMS
