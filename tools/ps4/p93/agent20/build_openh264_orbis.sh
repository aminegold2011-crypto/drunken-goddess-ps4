#!/usr/bin/env bash
set -euo pipefail
ROOT=/c/dgps4-a20/work/succ
OH="$ROOT/openh264"
mkdir -p "$OH"
TARBALL="$OH/openh264-2.6.0.tar.gz"
if [[ ! -f "$TARBALL" ]]; then
  curl.exe -L --fail --retry 3 -sS -o "$TARBALL" "https://github.com/cisco/openh264/archive/652bdb7719f30b52b08e506645a7322ff1b2cc6f.tar.gz"
fi
sha256sum "$TARBALL"
echo "expect 7a060916a9fcb63ba51d83a4f2388660c0b58797be547c4fa5c52e8d65660a85"
SRC="$OH/openh264-652bdb7719f30b52b08e506645a7322ff1b2cc6f"
if [[ ! -f "$SRC/codec/api/wels/codec_api.h" ]]; then
  tar.exe -xzf "$TARBALL" -C "$OH"
fi
ls "$SRC/codec/api/wels/codec_api.h"
cd /c/dgps4-a20/work/succ/tree
export MSYS_NO_PATHCONV=1
export MSYS2_ARG_CONV_EXCL='*'
python scripts/ps4/ci/build_openh264.py --variant orbis \
  --src "C:/dgps4-a20/work/succ/openh264/openh264-652bdb7719f30b52b08e506645a7322ff1b2cc6f" \
  --out-dir "C:/dgps4-a20/work/succ/openh264/orbis" \
  --toolchain "C:/dgps4-a20/work/p93/openorbis/OpenOrbis/PS4Toolchain" \
  --cxx "C:/Program Files/LLVM/bin/clang++.exe" \
  --ar "C:/Program Files/LLVM/bin/llvm-ar.exe" \
  --jobs 6
echo "=== result"
ls -la "$OH/orbis"
sha256sum "$OH/orbis/libdg_openh264.a" 2>/dev/null || true
cat "$OH/orbis/openh264-build-info.txt" 2>/dev/null || true
echo OH264_BUILD_DONE
