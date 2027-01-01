#!/usr/bin/env bash
# Agent-22 P93-17 clean checkout (5ad3c14a) build attempt WITHOUT runtime_staging_agent30.patch.
set -uo pipefail
ROOT="C:/dgps4-a22/work/p93"
export OO_PS4_TOOLCHAIN="$ROOT/openorbis/OpenOrbis/PS4Toolchain"
export OPENORBIS_VERSION="v0.5.4"
export OPENORBIS_SHA256="3c7cd5bb593ca74fa1c13fd59f3938dc0fc07985167f7275063019e63abe4526"
export PS4_PACKAGE_MODE="full"
export PS4_SPLIT_RELEASE="0"
export PS4_BUNDLE_DIR="$ROOT/bundle_v2"
export PS4_ELF="$ROOT/canon_elf/drunken_goddess.elf"
export PS4_SHADER_DIR="$ROOT/shaders/sb"
export PS4_PREPARED_MOVIES_MANIFEST="$ROOT/prepared_movies_manifest.uniform720.json"
export PS4_EXTRA_FILE_LIST="$ROOT/extras_local_313.tsv"
export PS4_REFERENCE_DIR="$ROOT/wt_clean_5ad/analysis/bundle_v2"
export PS4_RENDER_PS4_GNM="ON"
export PS4_OUT_DIR="$ROOT/out_clean_nopatch"
export PS4_BUILD_ROOT="$ROOT/build_clean_nopatch"
export PS4_PACKAGE_KEEP_EXTRACT="1"
export DOTNET_ROLL_FORWARD="Major"
export DOTNET_SYSTEM_GLOBALIZATION_INVARIANT="1"
export PATH="/c/Program Files/Git/usr/bin:/c/Program Files/LLVM/bin:$PATH"
rm -rf "$PS4_OUT_DIR" "$PS4_BUILD_ROOT"
bash "$ROOT/wt_clean_5ad/scripts/ps4/ci/build-ps4-full-package.sh"
rc=$?
echo "CLEAN_NOPATCH_RC=$rc"
exit $rc
