#!/usr/bin/env bash
# Agent-13 p93 independent GNM-ON PS4 ELF build reproduction.
#
# Inputs:
#   SRC       tree = origin/agent-51/help-p92 @ ef7b95f4 + the five GNM files
#             verified by verify_final_elf.py --source-dir (from origin/agent-13/p28)
#   TOOLCHAIN OpenOrbis v0.5.4 PS4Toolchain dir (contains include/ and bin/)
#   OPENGNM   OpenGNM include dir + libopengnm.a built from psbc-work/opengnm
#
# Usage (Git Bash / MSYS2):
#   bash build_final_elf.sh <src_win> <out_win> <work_win> \
#        <toolchain_win> <opengnm_inc_win> <opengnm_lib_win>
#
# Verified result: 8424520 B sha256
#   be81fbd26f89799e79adee0a50ad48f445991f3d8e471930894545311479c6a8
set -euo pipefail
if [[ $# -lt 6 ]]; then
  echo "usage: $0 <src_win> <out_win> <work_win> <toolchain_win> <opengnm_inc_win> <opengnm_lib_win>" >&2
  exit 2
fi
export PATH="/c/Program Files/LLVM/bin:$PATH"
SRC_N="$1"; OUT_N="$2"; WORK_N="$3"; TOOLCHAIN="$4"; OPENGNM_INC="$5"; OPENGNM_LIB="$6"
SRC_W="$(cygpath -u "$SRC_N" 2>/dev/null || echo "$SRC_N")"
ORBIS_INC="$TOOLCHAIN/include"
rm -rf "$OUT_N" "$WORK_N"
mkdir -p "$OUT_N" "$WORK_N"
cmake -S "$SRC_N" -B "$WORK_N/cmake-build" -G Ninja \
  -DCMAKE_TOOLCHAIN_FILE="$SRC_N/cmake/toolchains/ps4.cmake" \
  -DPS4_TOOLCHAIN="$TOOLCHAIN" \
  -DCMAKE_BUILD_TYPE=Release \
  -DDG_BUILD_TESTS=OFF \
  -DDG_RENDER_PS4_GNM=ON \
  -DDG_OPENGNM_INCLUDE_DIR="$OPENGNM_INC" \
  -DDG_OPENORBIS_INCLUDE_DIR="$ORBIS_INC" \
  -DDG_OPENGNM_LIBRARY="$OPENGNM_LIB" \
  -DDG_PS4_SHADER_DIR=/app0/assets/shaders \
  -DPS4_CLANG="C:/Program Files/LLVM/bin/clang.exe" \
  -DPS4_CLANGXX="C:/Program Files/LLVM/bin/clang++.exe" \
  -DPS4_LD="C:/Program Files/LLVM/bin/ld.lld.exe" \
  -DPS4_AR="C:/Program Files/LLVM/bin/llvm-ar.exe" \
  -DPS4_RANLIB="C:/Program Files/LLVM/bin/llvm-ranlib.exe" \
  > "$OUT_N/cmake-configure.log" 2>&1
cmake --build "$WORK_N/cmake-build" --target drunken_goddess --parallel 8 \
  > "$OUT_N/cmake-build.log" 2>&1
cp "$WORK_N/cmake-build/bin/drunken_goddess" "$OUT_N/drunken_goddess.elf"
sha256sum "$OUT_N/drunken_goddess.elf"
stat -c '%s' "$OUT_N/drunken_goddess.elf"
