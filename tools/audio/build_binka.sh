#!/bin/sh
# Build the local BINKA (UE Bink Audio 2) ctypes decoder shared library from the
# vendored vgmstream sources in tools/audio/binka. Output is ignored by git.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
out="$here/_build"
mkdir -p "$out"
CC=${CC:-cc}
"$CC" -O2 -shared -fPIC -o "$out/libbinka.so" \
    "$here/binka/binka_wrap.c" "$here/binka/binka_dec.c" "$here/binka/binka_transform.c" -lm
echo "built $out/libbinka.so"
