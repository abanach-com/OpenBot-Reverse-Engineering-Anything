#!/usr/bin/env bash
# Build the original Notes fixtures for https://github.com/nightly-labs/openbot.
set -euo pipefail
unset CDPATH

if [[ $# != 1 ]]; then
    echo "Usage: bash rebuild-paths.sh NEW_DIRECTORY" >&2
    exit 2
fi
sources=$(cd -P -- "$(dirname -- "$0")" && pwd -P)
mkdir -- "$1"
cd -P -- "$(realpath -- "$1")"
export LC_ALL=C TZ=UTC DEBUGINFOD_URLS=

mkdir left right control
cp -- "$sources/baseline.c" left/notes.c
cp -- "$sources/baseline.c" right/notes.c
cp -- "$sources/body-only.c" control/notes.c
cmp left/notes.c right/notes.c

build() (
    cd -P -- "$1"
    local label=$2
    shift 2
    gcc -g -O0 -fPIC -shared -Wl,--build-id=sha1,-soname,libnotes.so.1 "$@" notes.c -o libnotes.so
    mv libnotes.so "$label.so"
    objcopy --only-section=.text -O binary "$label.so" "$label.text"
    readelf --wide --debug-dump=info "$label.so" > "$label.dwarf"
    readelf --notes "$label.so" > "$label.notes"
)

{
    gcc --version
    gcc -dumpmachine
    "$(gcc -print-prog-name=ld)" --version
    readelf --version
} > tools.txt

build left repeat
for dir in left right; do
    build "$dir" plain
    build "$dir" mapped "-ffile-prefix-map=$PWD/$dir=/_/notes"
done
build control mapped "-ffile-prefix-map=$PWD/control=/_/notes"

sha256sum -- */notes.c */*.so */*.text > SHA256SUMS

compare() {
    local status=0
    cmp -s -- "$2" "$3" || status=$?
    case $status in
        0) printf '%s: identical\n' "$1" ;;
        1) printf '%s: different\n' "$1" ;;
        *) echo "Could not compare $2 and $3" >&2; return "$status" ;;
    esac
}

compare 'Same directory, same source' left/repeat.so left/plain.so
compare 'Different directories, same source' left/plain.so right/plain.so
compare 'Mapped directories, same source' left/mapped.so right/mapped.so
compare 'Mapped directories, changed source' left/mapped.so control/mapped.so
