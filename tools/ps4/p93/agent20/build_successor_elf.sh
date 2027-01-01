#!/usr/bin/env bash
# agent-20 p93 helper: clean-worktree ELF rebuild from committed 327885d2
# with DG_VIDEO_ENABLE_OPENH264=ON, self-built libdg_openh264.a b6b52ad1.
set -eo pipefail
ROOT=/c/dgps4-a20/work/succ
SRC=C:/dgps4-a20/work/succ/tree
TC=C:/dgps4-a20/work/p93/openorbis/OpenOrbis/PS4Toolchain
OG=C:/dgps4-a20/work/p93/psbc-work/opengnm/include
OGL=C:/dgps4-a20/work/p93/opengnm-ps4/libopengnm.a
OH=C:/dgps4-a20/work/succ/openh264
export PATH="/c/ProgramData/Chocolatey/bin:$PATH"
export MSYS_NO_PATHCONV=1
export MSYS2_ARG_CONV_EXCL='*'
bdir="$ROOT/build-oh264"
rm -rf "$bdir"
cmake -G Ninja -S "$SRC" -B "$bdir" \
  -DCMAKE_TOOLCHAIN_FILE="$SRC/cmake/toolchains/ps4.cmake" \
  -DPS4_TOOLCHAIN="$TC" \
  -DCMAKE_BUILD_TYPE=Release \
  -DDG_TARGET_PS4=ON -DDG_RENDER_PS4_GNM=ON \
  -DDG_OPENGNM_INCLUDE_DIR="$OG" \
  -DDG_OPENORBIS_INCLUDE_DIR="$TC/include" \
  -DDG_OPENGNM_LIBRARY="$OGL" \
  "-DDG_PS4_SHADER_DIR=/app0/assets/shaders" \
  "-DPS4_CLANG=C:/Program Files/LLVM/bin/clang.exe" \
  "-DPS4_CLANGXX=C:/Program Files/LLVM/bin/clang++.exe" \
  "-DPS4_LD=C:/Program Files/LLVM/bin/ld.lld.exe" \
  "-DPS4_AR=C:/Program Files/LLVM/bin/llvm-ar.exe" \
  "-DPS4_RANLIB=C:/Program Files/LLVM/bin/llvm-ranlib.exe" \
  -DDG_VIDEO_ENABLE_OPENH264=ON \
  -DDG_OPENH264_INCLUDE_DIR="$OH/openh264-652bdb7719f30b52b08e506645a7322ff1b2cc6f/codec/api/wels" \
  -DDG_OPENH264_LIBRARY="C:/dgps4-a20/work/succ/openh264/orbis/libdg_openh264.a" \
  -DDG_BUILD_TESTS=OFF > "$ROOT/elf_configure.log" 2>&1
{ grep -n "OPENH264\|DG_PS4_SHADER_DIR\|CMAKE_BUILD_TYPE:" "$bdir/CMakeCache.txt" > "$ROOT/elf_cache.txt" || true; }
cmake --build "$bdir" --target drunken_goddess -j 4 > "$ROOT/elf_build.log" 2>&1
out="$bdir/bin/drunken_goddess"
echo "ELF bytes=$(wc -c < "$out") sha=$(sha256sum "$out" | cut -d' ' -f1)" | tee "$ROOT/ELF_RESULT.txt"
echo ELF_BUILD_DONE
