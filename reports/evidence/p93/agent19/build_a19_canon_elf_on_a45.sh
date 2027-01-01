#!/usr/bin/env bash
# agent-19 canonical-tree PS4 ELF build on agent-45 (borrowed toolchain/CPU):
# source = origin/agent-1/help-p95@5ad3c14a + p16 post-closure delta (b713d4ef)
#          + newer-main non-src files (irrelevant to ELF); only 4 src files patched.
set -euo pipefail
ROOT=/c/dgps4-a45/work/p93_a19_canon
SRC=C:/dgps4-a45/work/p93_a19_canon/src
TOOLS=C:/dgps4-a45/work/p93_agent45/tools
rm -rf "$ROOT/src" "$ROOT/build"
mkdir -p "$ROOT/src"
tar -xzf /c/dgps4-a45/work/p95_p87_5ad3c14a.tar.gz -C "$ROOT/src"
cp -a "$ROOT/patch/src/." "$ROOT/src/src/"
sha256sum "$ROOT/src/src/gameplay/search_collection.cpp" \
          "$ROOT/src/src/gameplay/search_native_rules.cpp" \
          "$ROOT/src/src/gameplay/search_native_rules.h" \
          "$ROOT/src/src/gameplay/CMakeLists.txt" > "$ROOT/patch_applied_sha256.txt"
export MSYS_NO_PATHCONV=1
export MSYS2_ARG_CONV_EXCL='*'
bdir="C:/dgps4-a45/work/p93_a19_canon/build"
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
  -DDG_BUILD_TESTS=OFF > "$ROOT/configure.log" 2>&1
grep -n "DG_PS4_SHADER_DIR" "$bdir/CMakeCache.txt" > "$ROOT/shader_define.txt" || true
grep -n "DG_PS4_DEFAULT_SHADER_DIR" "$bdir/build.ninja" | head -3 >> "$ROOT/shader_define.txt" || true
cmake --build "$bdir" --target drunken_goddess -j 6 > "$ROOT/build.log" 2>&1
out="$bdir/bin/drunken_goddess"
echo "A19_CANON bytes=$(wc -c < "$out") sha=$(sha256sum "$out" | cut -d' ' -f1)" | tee "$ROOT/RESULT.txt"
cp "$out" "$ROOT/drunken_goddess.elf"
python /c/dgps4-a45/work/p93_agent45/out/entry_audit.py elf --elf "$bdir/bin/drunken_goddess" --out "$ROOT/elf_audit.json" > "$ROOT/entry_audit.log" 2>&1 || true
tail -5 "$ROOT/entry_audit.log" >> "$ROOT/RESULT.txt" || true
