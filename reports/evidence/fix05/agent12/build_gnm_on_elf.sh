#!/usr/bin/env bash
set -u
SRC=C:/dgps4-a12/work/fix05_p95_wt
B=C:/dgps4-a12/work/fix05_agent12/ps4_build_gnmon
BASH_B=/c/dgps4-a12/work/fix05_agent12/ps4_build_gnmon
TC=C:/dgps4-a12/work/openorbis/OpenOrbis/PS4Toolchain
OH=C:/dgps4-a12/work/fix05_agent12/openh264-652bdb7719f30b52b08e506645a7322ff1b2cc6f/codec/api/wels
LIB=C:/dgps4-a12/work/fix05_agent12/orbis/libdg_openh264.a
GNM=C:/dgps4-a12/work/fix05_agent12/gnm_build
LOG=/c/dgps4-a12/work/fix05_agent12/ps4_build_gnmon.log
rm -rf "$BASH_B"
mkdir -p "$BASH_B"
MSYS_NO_PATHCONV=1 MSYS2_ARG_CONV_EXCL='*' cmake -S "$SRC" -B "$B" -G Ninja \
  -DCMAKE_MAKE_PROGRAM=C:/ProgramData/chocolatey/bin/ninja.exe \
  "-DCMAKE_TOOLCHAIN_FILE=$SRC/cmake/toolchains/ps4.cmake" \
  "-DPS4_TOOLCHAIN=$TC" \
  -DCMAKE_BUILD_TYPE=Release \
  -DDG_BUILD_TESTS=OFF \
  -DDG_RENDER_PS4_GNM=ON \
  "-DDG_OPENGNM_INCLUDE_DIR=C:/dgps4-a12/work/fix05_agent12/psbc-work/opengnm/include" \
  "-DDG_OPENORBIS_INCLUDE_DIR=$TC/include" \
  "-DDG_OPENGNM_LIBRARY=$GNM/opengnm-ps4/libopengnm.a" \
  -DDG_VIDEO_ENABLE_OPENH264=ON \
  "-DDG_OPENH264_INCLUDE_DIR=$OH" \
  "-DDG_OPENH264_LIBRARY=$LIB" \
  -DDG_PS4_SHADER_DIR=/app0/assets/shaders \
  "-DPS4_CLANG=C:/Program Files/LLVM/bin/clang.exe" \
  "-DPS4_CLANGXX=C:/Program Files/LLVM/bin/clang++.exe" \
  "-DPS4_LD=C:/Program Files/LLVM/bin/ld.lld.exe" \
  "-DPS4_AR=C:/Program Files/LLVM/bin/llvm-ar.exe" \
  "-DPS4_RANLIB=C:/Program Files/LLVM/bin/llvm-ranlib.exe" \
  > "$LOG" 2>&1
echo "configure=$?"
cmake --build "$B" --target drunken_goddess --parallel 8 >> "$LOG" 2>&1
echo "build=$?"
tail -8 "$LOG"
ls -la "$BASH_B/bin/drunken_goddess" 2>&1
