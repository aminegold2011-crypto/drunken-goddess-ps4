#!/usr/bin/env bash
# agent-19 p93: combined merged-tree PS4 ELF with OpenH264 decoder enabled on agent-45.
# source = 5ad3c14a + p16 post-closure delta b713d4ef (same patched src as build/),
# plus -DDG_VIDEO_ENABLE_OPENH264=ON (pinned Orbis libdg_openh264.a b6b52ad1, headers from a29).
set -euo pipefail
ROOT=/c/dgps4-a45/work/p93_a19_canon
SRC=C:/dgps4-a45/work/p93_a19_canon/src
TOOLS=C:/dgps4-a45/work/p93_agent45/tools
OH=C:/dgps4-a45/work/p93_a19_oh264
export MSYS_NO_PATHCONV=1
export MSYS2_ARG_CONV_EXCL='*'
bdir="C:/dgps4-a45/work/p93_a19_canon/build-oh264"
rm -rf "$bdir"
cmake -G Ninja -S "$SRC" -B "$bdir" \
  -DCMAKE_TOOLCHAIN_FILE="$SRC/cmake/toolchains/ps4.cmake" \
  -DPS4_TOOLCHAIN="$TOOLS/PS4Toolchain" \
  -DCMAKE_BUILD_TYPE=Release \
  -DDG_TARGET_PS4=ON -DDG_RENDER_PS4_GNM=ON \
  -DDG_OPENGNM_INCLUDE_DIR="$TOOLS/opengnm/include" \
  -DDG_OPENORBIS_INCLUDE_DIR="$TOOLS/PS4Toolchain/include" \
  -DDG_OPENGNM_LIBRARY="$TOOLS/libopengnm.a" \
  "-DDG_PS4_SHADER_DIR=/app0/assets/shaders" \
  "-DPS4_CLANG=C:/Program Files/LLVM/bin/clang.exe" \
  "-DPS4_CLANGXX=C:/Program Files/LLVM/bin/clang++.exe" \
  "-DPS4_LD=C:/Program Files/LLVM/bin/ld.lld.exe" \
  "-DPS4_AR=C:/Program Files/LLVM/bin/llvm-ar.exe" \
  "-DPS4_RANLIB=C:/Program Files/LLVM/bin/llvm-ranlib.exe" \
  -DDG_VIDEO_ENABLE_OPENH264=ON \
  -DDG_OPENH264_INCLUDE_DIR="$OH/wels" \
  -DDG_OPENH264_LIBRARY="$OH/libdg_openh264.a" \
  -DDG_BUILD_TESTS=OFF > "$ROOT/oh264_configure.log" 2>&1
grep -n "OPENH264\|DG_PS4_SHADER_DIR" "$bdir/CMakeCache.txt" > "$ROOT/oh264_cache.txt" || true
cmake --build "$bdir" --target drunken_goddess -j 6 > "$ROOT/oh264_build.log" 2>&1
out="$bdir/bin/drunken_goddess"
echo "A19_CANON_OH264 bytes=$(wc -c < "$out") sha=$(sha256sum "$out" | cut -d' ' -f1)" | tee "$ROOT/OH264_RESULT.txt"
cp "$out" "$ROOT/drunken_goddess_oh264.elf"
