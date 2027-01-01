#!/usr/bin/env bash
# Agent-22 P95: clean tree 07703f4e (NO package_full patch) canonical-input build attempt.
# Expected/observed failure: rc1, package_full.py: error: unrecognized arguments:
# --extra-file-list ... C:/dgps4-a22/work/p93/extras_local_313.tsv (exit=2 inside script).
set -euo pipefail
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
export PS4_PREPARED_MOVIES_MANIFEST="$ROOT/prepared_movies_manifest.uniform720.json"
export PS4_EXTRA_FILE_LIST="$ROOT/extras_local_313.tsv"
export PS4_REFERENCE_DIR="$WT/analysis/bundle_v2"
export PS4_RENDER_PS4_GNM="ON"
export PS4_OUT_DIR="$P95/out_merge_clean_nopatch"
export PS4_BUILD_ROOT="$P95/build_merge_clean_nopatch"
export PS4_PACKAGE_KEEP_EXTRACT="0"
export DOTNET_ROLL_FORWARD="Major"
export DOTNET_SYSTEM_GLOBALIZATION_INVARIANT="1"
export PATH="/c/Program Files/Git/usr/bin:/c/Program Files/LLVM/bin:$PATH"
rm -rf "$PS4_OUT_DIR" "$PS4_BUILD_ROOT"
echo "BUILD_HEAD=$(git -C "$WT" rev-parse HEAD)"
echo "BUILD_HEAD_STATUS=$(git -C "$WT" status --porcelain | wc -l)"
bash "$WT/scripts/ps4/ci/build-ps4-full-package.sh"
echo "MERGE_CANON_RC=0"
rm -rf "$PS4_BUILD_ROOT"


