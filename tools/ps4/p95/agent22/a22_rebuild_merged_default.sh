#!/usr/bin/env bash
# Agent-22 P95: repo-default full-mode build from clean merge 07703f4e
# (no PS4_EXTRA_FILE_LIST / no PS4_PREPARED_MOVIES_MANIFEST / no PS4_EXTRA_FILES override).
# Recorded run used wt_clean @ first merge f576856d whose build-relevant content is
# byte-identical to 07703f4e. Fail-open result: rc0, 109 staged files, no boot pins.
set -uo pipefail
ROOT="C:/dgps4-a22/work/p93"
P95="C:/dgps4-a22/work/p95"
WT="$P95/wt_new"
export OO_PS4_TOOLCHAIN="$ROOT/openorbis/OpenOrbis/PS4Toolchain"
export OPENORBIS_VERSION="v0.5.4"
export OPENORBIS_SHA256="3c7cd5bb593ca74fa1c13fd59f3938dc0fc07985167f7275063019e63abe4526"
export PS4_PACKAGE_MODE="full"
export PS4_SPLIT_RELEASE="0"
export PS4_BUNDLE_DIR="$ROOT/bundle_v2"
export PS4_ELF="$ROOT/canon_elf/drunken_goddess.elf"
export PS4_SHADER_DIR="$ROOT/shaders/sb"
unset PS4_PREPARED_MOVIES_MANIFEST PS4_EXTRA_FILE_LIST PS4_EXTRA_FILES
export PS4_REFERENCE_DIR="$WT/analysis/bundle_v2"
export PS4_RENDER_PS4_GNM="ON"
export PS4_OUT_DIR="$P95/out_merge_default"
export PS4_BUILD_ROOT="$P95/build_merge_default"
export PS4_PACKAGE_KEEP_EXTRACT="0"
export DOTNET_ROLL_FORWARD="Major"
export DOTNET_SYSTEM_GLOBALIZATION_INVARIANT="1"
export PATH="/c/Program Files/Git/usr/bin:/c/Program Files/LLVM/bin:$PATH"
rm -rf "$PS4_OUT_DIR" "$PS4_BUILD_ROOT"
echo "BUILD_HEAD=$(git -C "$WT" rev-parse HEAD)"
bash "$WT/scripts/ps4/ci/build-ps4-full-package.sh"
rc=$?
echo "MERGE_DEFAULT_RC=$rc"
rm -rf "$PS4_BUILD_ROOT"
exit $rc

