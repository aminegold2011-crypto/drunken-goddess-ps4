#!/usr/bin/env bash
# Clean git-archive PS4 ELF rebuild used for par02 P02-B (agent-14).
#
# Usage:
#   rebuild_from_archive_agent14.sh <commit> <name> [repo] [toolchain-root] [psbc-work] [libopengnm.a]
#
# Defaults target agent-14's RDP (C:\dgps4-a14).  It exports ONLY tracked files
# at <commit> with `git archive`, extracts to a fresh directory, configures a
# fresh Ninja build directory with the canonical PS4/OpenGNM flags
# (DG_RENDER_PS4_GNM=ON, DG_PS4_SHADER_DIR=/app0/assets/shaders, MSYS argument
# conversion disabled), builds target `drunken_goddess`, and writes the ELF to
# work/a14_par02/variants/<name>/out/drunken_goddess.elf plus configure/build
# logs.
set -euo pipefail
COMMIT="${1:?commit required}"
NAME="${2:?name required}"
REPO="${3:-/c/dgps4-a14/repo}"
TC="${4:-/c/dgps4-a14/work/p93/tools/OpenOrbis/PS4Toolchain}"
PSBC="${5:-/c/dgps4-a14/work/p93/psbc-work}"
LIB="${6:-/c/dgps4-a14/work/p93/opengnm-build/libopengnm.a}"
BASE=/c/dgps4-a14/work/a14_par02
SRC="$BASE/src_${NAME}"
TAR="$BASE/src_${NAME}.tar"
ROOT="$BASE/variants/$NAME"
BD="$ROOT/cmake-build"
OUT="$ROOT/out"

export PATH="/c/Program Files/LLVM/bin:$PATH"
export MSYS2_ARG_CONV_EXCL="*"

rm -rf "$SRC" "$TAR" "$BD" "$OUT"
mkdir -p "$SRC" "$BD" "$OUT"
git -C "$REPO" archive --format=tar "$COMMIT" -o "$(cygpath -m "$TAR")"
tar -xf "$TAR" -C "$SRC"

export OO_PS4_TOOLCHAIN="$(cygpath -m "$TC")"
cmake -S "$(cygpath -m "$SRC")" -B "$(cygpath -m "$BD")" -G Ninja \
  "-DCMAKE_TOOLCHAIN_FILE=$(cygpath -m "$SRC")/cmake/toolchains/ps4.cmake" \
  "-DPS4_TOOLCHAIN=$(cygpath -m "$TC")" \
  "-DCMAKE_BUILD_TYPE=Release" \
  "-DDG_BUILD_TESTS=OFF" \
  "-DDG_RENDER_PS4_GNM=ON" \
  "-DDG_OPENGNM_INCLUDE_DIR=$(cygpath -m "$PSBC")/opengnm/include" \
  "-DDG_OPENORBIS_INCLUDE_DIR=$(cygpath -m "$TC")/include" \
  "-DDG_OPENGNM_LIBRARY=$(cygpath -m "$LIB")" \
  "-DDG_PS4_SHADER_DIR=/app0/assets/shaders" \
  "-DPS4_CLANG=C:/Program Files/LLVM/bin/clang.exe" \
  "-DPS4_CLANGXX=C:/Program Files/LLVM/bin/clang++.exe" \
  "-DPS4_LD=C:/Program Files/LLVM/bin/ld.lld.exe" \
  "-DPS4_AR=C:/Program Files/LLVM/bin/llvm-ar.exe" \
  "-DPS4_RANLIB=C:/Program Files/LLVM/bin/llvm-ranlib.exe" \
  > "$OUT/cmake-configure.log" 2>&1 || { tail -40 "$OUT/cmake-configure.log"; exit 1; }
cmake --build "$(cygpath -m "$BD")" --target drunken_goddess --parallel 4 \
  > "$OUT/cmake-build.log" 2>&1 || { tail -60 "$OUT/cmake-build.log"; exit 1; }
cp "$BD/bin/drunken_goddess" "$OUT/drunken_goddess.elf"
echo "name=$NAME commit=$COMMIT"
sha256sum "$OUT/drunken_goddess.elf"
wc -c < "$OUT/drunken_goddess.elf"
tail -1 "$OUT/cmake-build.log"
