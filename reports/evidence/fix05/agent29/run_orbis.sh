#!/usr/bin/env bash
set -euo pipefail
export PATH="/c/mingw64/bin:/c/Program Files/LLVM/bin:$PATH"
W=/c/dgps4-a29/work/fix05_a29
REPO=/c/dgps4-a29/repo
export OO_PS4_TOOLCHAIN="$W/openorbis"
export PS4_OUT_DIR="$W/out-runtime"
export PS4_BUILD_ROOT="$W/build-runtime"
export PS4_RENDER_PS4_GNM=ON
export PS4_JOBS=4
export OPENH264_SRC="$W/prefix/openh264-2.6.0"
export AAC_SRC="$W/prefix/fdk-aac-2.0.3"
export GLSLANG_ROOT="$W/glslang/x"
export PS4_PSBC_WORK="$W/psbc-work"
export PS4_PSBC_DIST="$W/psbc-dist"
cd "$REPO"
bash scripts/ps4/ci/build-ps4-runtime.sh
