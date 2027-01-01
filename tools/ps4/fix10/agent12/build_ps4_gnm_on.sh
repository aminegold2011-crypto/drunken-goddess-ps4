#!/usr/bin/env bash
# agent-12 fix10 helper: Orbis (PS4) cross-build with GNM ON (canonical candidate config).
# Usage: build_ps4_gnm_on.sh <src-dir> <build-dir> <log-file>
set -u
SRC="$1"
B="$2"
LOG="$3"
BASH_B="/c${B#C:}"
# Agent-12 RDP defaults; override with PS4_TOOLCHAIN / OPEN_GNM_DIR elsewhere.
TC="${PS4_TOOLCHAIN:-C:/dgps4-a12/work/openorbis/OpenOrbis/PS4Toolchain}"
GNM="${OPEN_GNM_DIR:-C:/dgps4-a12/work/gnm_deps}"
rm -rf "$BASH_B"
mkdir -p "$BASH_B"
MSYS_NO_PATHCONV=1 MSYS2_ARG_CONV_EXCL='*' cmake -S "$SRC" -B "$B" -G Ninja \
  -DCMAKE_MAKE_PROGRAM=C:/ProgramData/chocolatey/bin/ninja.exe \
  "-DCMAKE_TOOLCHAIN_FILE=$SRC/cmake/toolchains/ps4.cmake" \
  "-DPS4_TOOLCHAIN=$TC" \
  -DCMAKE_BUILD_TYPE=Release \
  -DDG_BUILD_TESTS=OFF \
  -DDG_RENDER_PS4_GNM=ON \
  "-DDG_OPENGNM_INCLUDE_DIR=$GNM/psbc-work/opengnm/include" \
  "-DDG_OPENORBIS_INCLUDE_DIR=$TC/include" \
  "-DDG_OPENGNM_LIBRARY=$GNM/opengnm-ps4/libopengnm.a" \
  -DDG_PS4_SHADER_DIR=/app0/assets/shaders \
  "-DPS4_CLANG=C:/Program Files/LLVM/bin/clang.exe" \
  "-DPS4_CLANGXX=C:/Program Files/LLVM/bin/clang++.exe" \
  "-DPS4_LD=C:/Program Files/LLVM/bin/ld.lld.exe" \
  "-DPS4_AR=C:/Program Files/LLVM/bin/llvm-ar.exe" \
  "-DPS4_RANLIB=C:/Program Files/LLVM/bin/llvm-ranlib.exe" \
  > "$LOG" 2>&1
echo "configure=$?" >> "$LOG"
cmake --build "$B" --target drunken_goddess --parallel 8 >> "$LOG" 2>&1
echo "build=$?" >> "$LOG"
tail -3 "$LOG"
ls -la "$BASH_B/bin/drunken_goddess" 2>&1
