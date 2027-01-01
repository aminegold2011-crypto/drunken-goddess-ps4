#!/usr/bin/env bash
set -euo pipefail
cd /c/dgps4-a55/repo
export OO_PS4_TOOLCHAIN=/c/dgps4-a55/work/orbis/openorbis
export OPENH264_SRC=/c/dgps4-a55/work/fix05_libs/openh264-652bdb7719f30b52b08e506645a7322ff1b2cc6f
export AAC_SRC=/c/dgps4-a55/work/orbis/fdk-aac-2.0.3
export GLSLANG_VALIDATOR=/c/dgps4-a55/work/orbis/glslang-16.7.0/bin/glslang.exe
export PS4_OUT_DIR=/c/dgps4-a55/work/orbis/out
export PS4_BUILD_ROOT=/c/dgps4-a55/work/orbis/build
export PS4_PSBC_WORK=/c/dgps4-a55/work/orbis/psbc-work
export PS4_PSBC_DIST=/c/dgps4-a55/work/orbis/psbc-dist
export PS4_JOBS=${PS4_JOBS:-8}
export PS4_RENDER_PS4_GNM=${PS4_RENDER_PS4_GNM:-ON}
exec bash scripts/ps4/ci/build-ps4-runtime.sh
