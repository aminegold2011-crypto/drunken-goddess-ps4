#!/usr/bin/env bash
# p93 final PKG v2.1 full-mode package build (agent-51).
set -euo pipefail
export OO_PS4_TOOLCHAIN="C:/dgps4-a51/live_release/tools/openorbis/OpenOrbis/PS4Toolchain"
export OPENORBIS_VERSION="v0.5.4"
export OPENORBIS_SHA256="3c7cd5bb593ca74fa1c13fd59f3938dc0fc07985167f7275063019e63abe4526"
export PS4_RENDER_PS4_GNM="ON"
export PS4_PACKAGE_MODE="full"
export PS4_BUNDLE_DIR="C:/dgps4-a51/v21/bundle_uniform720"
export PS4_REFERENCE_DIR="C:/dgps4-a51/repo/analysis/bundle_v2"
export PS4_ELF="C:/dgps4-a51/v21/final_elf/drunken_goddess.elf"
export PS4_SHADER_DIR="C:/dgps4-a51/v21/rt_baseline_out/app0/assets/shaders"
export PS4_PREPARED_MOVIES_MANIFEST="C:/dgps4-a51/repo/analysis/video/prepared_movies_manifest.json"
export PS4_OUT_DIR="C:/dgps4-a51/v21/final_out"
export PS4_BUILD_ROOT="C:/dgps4-a51/v21/final_work"
export PS4_SPLIT_RELEASE="1"
export PS4_JOBS="4"
cd C:/dgps4-a51/repo
bash scripts/ps4/ci/build-ps4-full-package.sh
