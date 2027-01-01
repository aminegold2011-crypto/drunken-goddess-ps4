#!/usr/bin/env bash
# Build GNM-ON PS4 runtime ELF from an extracted repo tree (local candidate for p92/p93).
# Usage: build_final_candidate.sh <src_dir> <out_dir> <work_dir>
set -euo pipefail
SRC_WIN="$1"; OUT_WIN="$2"; WORK_WIN="$3"
export PATH="/c/Program Files/LLVM/bin:$PATH"
TOOLCHAIN="C:/dgps4-a51/live_release/tools/openorbis/OpenOrbis/PS4Toolchain"
OPENORBIS_INC="$TOOLCHAIN/include"
OPENGNM_INC="C:/dgps4-a51/v21/tools/psbc-work/opengnm/include"
OPENGNM_LIB="C:/dgps4-a51/v21/rt_baseline_work/opengnm-ps4/libopengnm.a"
SRC_N="$(cygpath -m "$SRC_WIN" 2>/dev/null || echo "$SRC_WIN")"
OUT_N="$(cygpath -m "$OUT_WIN" 2>/dev/null || echo "$OUT_WIN")"
WORK_N="$(cygpath -m "$WORK_WIN" 2>/dev/null || echo "$WORK_WIN")"
rm -rf "$OUT_WIN" "$WORK_WIN"
mkdir -p "$OUT_WIN" "$WORK_WIN/cmake-build"
rm -rf "$WORK_WIN/cmake-build"
cmake -S "$SRC_N" -B "$WORK_N/cmake-build" -G Ninja \
  -DCMAKE_TOOLCHAIN_FILE="$SRC_N/cmake/toolchains/ps4.cmake" \
  -DPS4_TOOLCHAIN="$TOOLCHAIN" \
  -DCMAKE_BUILD_TYPE=Release \
  -DDG_BUILD_TESTS=OFF \
  -DDG_RENDER_PS4_GNM=ON \
  -DDG_OPENGNM_INCLUDE_DIR="$OPENGNM_INC" \
  -DDG_OPENORBIS_INCLUDE_DIR="$OPENORBIS_INC" \
  -DDG_OPENGNM_LIBRARY="$OPENGNM_LIB" \
  -DDG_PS4_SHADER_DIR=/app0/assets/shaders \
  -DPS4_CLANG="C:/Program Files/LLVM/bin/clang.exe" \
  -DPS4_CLANGXX="C:/Program Files/LLVM/bin/clang++.exe" \
  -DPS4_LD="C:/Program Files/LLVM/bin/ld.lld.exe" \
  -DPS4_AR="C:/Program Files/LLVM/bin/llvm-ar.exe" \
  -DPS4_RANLIB="C:/Program Files/LLVM/bin/llvm-ranlib.exe" \
  2>&1 | tee "$OUT_WIN/cmake-configure.log"
cmake --build "$WORK_N/cmake-build" --target drunken_goddess --parallel 4 2>&1 | tee "$OUT_WIN/cmake-build.log"
cp "$WORK_WIN/cmake-build/bin/drunken_goddess" "$OUT_WIN/drunken_goddess.elf"
ls -l "$OUT_WIN/drunken_goddess.elf"
sha256sum "$OUT_WIN/drunken_goddess.elf"
