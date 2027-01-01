#!/usr/bin/env bash
# Agent-22 P95: build GNM-ON PS4 ELF from clean merged tree work/p95/wt_new @ 07703f4e
# (src/tests/CMakeLists/cmake/include byte-identical to first merge f576856d, which
# produced the recorded a1b86d9f ELF; the canonical rebuild inside out_merge_canon
# also produced a1b86d9f).
set -euo pipefail
export PATH="/c/Program Files/LLVM/bin:$PATH"
export MSYS_NO_PATHCONV=1
export MSYS2_ARG_CONV_EXCL='*'
ROOT="C:/dgps4-a22/work/p93"
SRC="C:/dgps4-a22/work/p95/wt_new"
OUT="C:/dgps4-a22/work/p95/elf_merge"
WORK="$OUT/work"
TC="$ROOT/openorbis/OpenOrbis/PS4Toolchain"
OG_INC="$ROOT/psbc-work/opengnm/include"
OG_LIB="$ROOT/opengnm-ps4/libopengnm.a"
rm -rf "$WORK"
mkdir -p "$OUT" "$WORK"
echo "SRC_HEAD=$(git -C "$SRC" rev-parse HEAD) STATUS=$(git -C "$SRC" status --porcelain | wc -l)"
cmake -S "$SRC" -B "$WORK/cmake-build" -G Ninja \
  -DCMAKE_TOOLCHAIN_FILE="$SRC/cmake/toolchains/ps4.cmake" \
  -DPS4_TOOLCHAIN="$TC" \
  -DCMAKE_BUILD_TYPE=Release \
  -DDG_BUILD_TESTS=OFF \
  -DDG_RENDER_PS4_GNM=ON \
  -DDG_OPENGNM_INCLUDE_DIR="$OG_INC" \
  -DDG_OPENORBIS_INCLUDE_DIR="$TC/include" \
  -DDG_OPENGNM_LIBRARY="$OG_LIB" \
  -DDG_PS4_SHADER_DIR=/app0/assets/shaders \
  -DPS4_CLANG="C:/Program Files/LLVM/bin/clang.exe" \
  -DPS4_CLANGXX="C:/Program Files/LLVM/bin/clang++.exe" \
  -DPS4_LD="C:/Program Files/LLVM/bin/ld.lld.exe" \
  -DPS4_AR="C:/Program Files/LLVM/bin/llvm-ar.exe" \
  -DPS4_RANLIB="C:/Program Files/LLVM/bin/llvm-ranlib.exe" \
  > "$OUT/cmake-configure.log" 2>&1
cmake --build "$WORK/cmake-build" --target drunken_goddess --parallel 4 > "$OUT/cmake-build.log" 2>&1
cp "$WORK/cmake-build/bin/drunken_goddess" "$OUT/drunken_goddess.elf"
sha256sum "$OUT/drunken_goddess.elf"
stat -c '%s' "$OUT/drunken_goddess.elf"
rm -rf "$WORK"
