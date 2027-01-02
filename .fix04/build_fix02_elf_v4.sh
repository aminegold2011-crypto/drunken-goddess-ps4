#!/usr/bin/env bash
set -euo pipefail
export PATH="/c/Program Files/CMake/bin:/c/ProgramData/Chocolatey/bin:/c/mingw64/bin:/c/Windows/System32:$PATH"
ROOT=/c/dgps4-a56/work/fix02_v4/elf
SRC=$ROOT/src
BUILD=$ROOT/build
OUT=$ROOT/out
BASE=/c/dgps4-a56/work/par12_agent56
TOOL=$BASE/openorbis/OpenOrbis/PS4Toolchain
mkdir -p "$OUT"
if [ ! -f "$SRC/src/ps4_app/direct_mmap.cpp" ]; then echo "missing direct_mmap.cpp"; exit 1; fi
echo "SRC=$SRC (fix04 snapshot)"
rm -rf "$BUILD"
mkdir -p "$BUILD"
export OO_PS4_TOOLCHAIN="$(cygpath -m "$TOOL")"
export DOTNET_ROLL_FORWARD=Major
export DOTNET_SYSTEM_GLOBALIZATION_INVARIANT=1
NINJA_BIN="$(command -v ninja)"
WIN_SRC="$(cygpath -m "$SRC")"
WIN_BUILD="$(cygpath -m "$BUILD")"
WIN_TOOL="$(cygpath -m "$TOOL")"
WIN_TOOLCHAIN_FILE="$WIN_SRC/cmake/toolchains/ps4.cmake"
# Keep /app0/assets/shaders literal through MSYS/Git Bash argument conversion.
export MSYS_NO_PATHCONV=1
export MSYS2_ARG_CONV_EXCL='*'
cmake -S "$WIN_SRC" -B "$WIN_BUILD" -G Ninja \
  -DCMAKE_MAKE_PROGRAM="$(cygpath -m "$NINJA_BIN")" \
  -DCMAKE_TOOLCHAIN_FILE="$WIN_TOOLCHAIN_FILE" \
  -DPS4_TOOLCHAIN="$WIN_TOOL" \
  -DCMAKE_BUILD_TYPE=Release \
  -DDG_BUILD_TESTS=OFF \
  -DDG_RENDER_PS4_GNM=ON \
  -DDG_OPENGNM_INCLUDE_DIR="$(cygpath -m "$BASE/psbc-work/opengnm/include")" \
  -DDG_OPENORBIS_INCLUDE_DIR="$(cygpath -m "$TOOL/include")" \
  -DDG_OPENGNM_LIBRARY="$(cygpath -m "$BASE/opengnm-ps4/libopengnm.a")" \
  -DDG_PS4_SHADER_DIR=/app0/assets/shaders \
  -DDG_VIDEO_ENABLE_OPENH264=OFF \
  -DDG_VIDEO_ENABLE_FFMPEG=ON \
  -DDG_VIDEO_PS4_ORBIS=ON \
  -DDG_INPUT_BUILD_PS4_SCE_PAD=ON \
  -DDG_UI_WITH_D04_RENDERER=ON \
  -DDG_AUDIO_ENABLE_PS4=OFF \
  -DPS4_CLANG="C:/Program Files/LLVM/bin/clang.exe" \
  -DPS4_CLANGXX="C:/Program Files/LLVM/bin/clang++.exe" \
  -DPS4_LD="C:/Program Files/LLVM/bin/ld.lld.exe" \
  -DPS4_AR="C:/Program Files/LLVM/bin/llvm-ar.exe" \
  -DPS4_RANLIB="C:/Program Files/LLVM/bin/llvm-ranlib.exe" \
  2>&1 | tee "$OUT/cmake-configure.log"
grep -n "DG_PS4_SHADER_DIR" "$BUILD/CMakeCache.txt" | head -5 | tee "$OUT/cache-shader-dir.txt"
cmake --build "$WIN_BUILD" --target drunken_goddess --parallel 8 2>&1 | tee "$OUT/cmake-build.log"
cp "$BUILD/bin/drunken_goddess" "$OUT/drunken_goddess.elf"
sha256sum "$OUT/drunken_goddess.elf" | tee "$OUT/elf-sha256.txt"
wc -c "$OUT/drunken_goddess.elf" | tee "$OUT/elf-size.txt"
python - "$(cygpath -m "$OUT/drunken_goddess.elf")" <<'PY'
import sys
b=open(sys.argv[1],'rb').read()
bad=b.find(b'C:/Program Files/Git')
good=b.find(b'/app0/assets/shaders\x00')
print('bad_path_offset', bad)
print('good_path_offset', good)
assert bad < 0, 'host-mangled shader path still present'
assert good >= 0, 'literal /app0/assets/shaders missing'
print('SHADER_PATH_OK')
PY
