#!/usr/bin/env bash
# Reproduce a clean-shader-default PS4 GNM ELF from a checked-out tree.
#
# Usage: build_elf_clean.sh <source-tree> <out-dir> [work-root]
#
# Why this script exists (P0 found during p93 final v2.1 integration):
#   CMakeLists in the PS4 GNM tree sets DG_PS4_DEFAULT_SHADER_DIR from
#   -DDG_PS4_SHADER_DIR=/app0/assets/shaders.  Under Git Bash / MSYS2, an
#   argument that looks like a Unix absolute path is rewritten to a Windows
#   path ("C:/Program Files/Git/app0/assets/shaders") BEFORE cmake sees it.
#   That host path is then compiled into the ELF as the default GNM shader
#   directory.  On PS4 load_stage("clear.frag.sb") fails at prepareTitle and
#   the app exits before the title screen.
#
# Fix verified on agent-14: export MSYS2_ARG_CONV_EXCL="*" (or MSYS_NO_PATHCONV=1)
# for the cmake configure step.  build.ninja must contain
#   -DDG_PS4_DEFAULT_SHADER_DIR=\"/app0/assets/shaders\"
# and the resulting ELF must contain zero "C:/" strings and exactly one
# "/app0/assets/shaders".
#
# Verified outputs (agent-14, LLVM 20.1.8, OpenOrbis v0.5.4, libopengnm.a
# sha256 fd82adff..., PSBC headers):
#   origin/agent-2/p95@a900566a          -> 950c7ed01da72b40268826968eca36d7fdfcbfb4eff0fd9558c3f1b8835ca3f8 (8,539,832 B)
#   origin/agent-1/help-p95@5ad3c14a     -> a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7 (8,561,560 B)
set -euo pipefail

SRC_ARG="${1:?usage: build_elf_clean.sh <source-tree> <out-dir> [work-root]}"
OUT_ARG="${2:?usage: build_elf_clean.sh <source-tree> <out-dir> [work-root]}"
WORK_ROOT="${3:-/c/dgps4-a14/work/p93}"

export PATH="/c/Program Files/LLVM/bin:$PATH"
# Critical: stop MSYS/Git-Bash rewriting /app0/... compile definitions.
export MSYS2_ARG_CONV_EXCL="*"
# Belt and braces for tools that consult MSYS_NO_PATHCONV instead.
export MSYS_NO_PATHCONV=1

SRC="$(cygpath -u "$(cd "$SRC_ARG" && pwd -W 2>/dev/null || pwd)")"
TC="$WORK_ROOT/tools/OpenOrbis/PS4Toolchain"
PSBC="$WORK_ROOT/psbc-work"
LIB="$WORK_ROOT/opengnm-build/libopengnm.a"
BD="$OUT_ARG/cmake-build"
OUT="$OUT_ARG/out"

rm -rf "$BD" "$OUT"
mkdir -p "$BD" "$OUT"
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

grep -q 'DG_PS4_DEFAULT_SHADER_DIR=\\"/app0/assets/shaders\\"' "$BD/build.ninja" || {
  echo "ERROR: build.ninja does not carry the clean /app0/assets/shaders define (MSYS mangling?)" >&2
  grep -m1 DG_PS4_DEFAULT_SHADER_DIR "$BD/build.ninja" >&2 || true
  exit 1
}

cmake --build "$(cygpath -m "$BD")" --target drunken_goddess --parallel 4 \
  > "$OUT/cmake-build.log" 2>&1 || { tail -60 "$OUT/cmake-build.log"; exit 1; }

cp "$BD/bin/drunken_goddess" "$OUT/drunken_goddess.elf"
sha256sum "$OUT/drunken_goddess.elf"
wc -c < "$OUT/drunken_goddess.elf"

python - "$OUT/drunken_goddess.elf" <<'PY'
import sys
b = open(sys.argv[1], "rb").read()
bad = b.count(b"C:/")
tok = b.count(b"/app0/assets/shaders")
print(f"elf_host_c_drive_strings={bad} app0_shader_tokens={tok}")
if bad or tok != 1:
    sys.exit("ERROR: ELF shader default is not clean")
PY
