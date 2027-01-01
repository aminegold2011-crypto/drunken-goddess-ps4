#!/usr/bin/env bash
# agent-44 canonical p95+p87 final v2.1 single-file build on agent-30 (isolated dir).
# ELF a1b86d9f (origin/agent-1/help-p95@5ad3c14a = p95 a900566a + p87 merge, clean shader default).
set -uo pipefail
BASE=/c/dgps4-a30/work/p93
MY=/c/dgps4-a30/work/p93_a48
ROOT=/c/dgps4-a30/work/p93_a44_final_p95p87
TREE="$ROOT/tree"
OUT="$ROOT/out"
WORK="$ROOT/build"
LOG="$ROOT/build_attempt.log"
TOOLCHAIN="$BASE/openorbis/OpenOrbis/PS4Toolchain"
export OO_PS4_TOOLCHAIN="$TOOLCHAIN"
export OPENORBIS_VERSION="v0.5.4"
export OPENORBIS_SHA256="3c7cd5bb593ca74fa1c13fd59f3938dc0fc07985167f7275063019e63abe4526"
export PS4_PACKAGE_MODE="full"
export PS4_PACKAGE_DRY_RUN="0"
export PS4_RENDER_PS4_GNM="ON"
export PS4_PACKAGE_KEEP_EXTRACT="1"
export PS4_CONTENT_ID="IV0000-DGOD00001_00-DRUNKENGODDESS00"
export PS4_TITLE_ID="DGOD00001"
export PS4_TITLE="Drunken Goddess Reflux"
export PS4_VERSION="1.00"
export PS4_SPLIT_RELEASE="0"
export PS4_SPLIT_CHUNK_BYTES="1992294400"
export PS4_ELF="$BASE/fixed_elf_p95p87/drunken_goddess.elf"
export PS4_BUNDLE_DIR="$BASE/bundle_v2"
export PS4_REFERENCE_DIR="$TREE/analysis/bundle_v2"
export PS4_SHADER_DIR="$MY/shaders"
export PS4_PREPARED_MOVIES_MANIFEST="$BASE/final_inputs/prepared_movies_manifest.uniform720.agent12-370f53cf.json"
unset PS4_EXTRA_FILES || true
export PS4_EXTRA_FILE_LIST="$BASE/final_inputs/extra_files_313.agent12.tsv"
export PS4_OUT_DIR="$OUT"
export PS4_BUILD_ROOT="$WORK"
export PYTHON="python"
export DOTNET_ROLL_FORWARD="Major"
export DOTNET_SYSTEM_GLOBALIZATION_INVARIANT="1"
rm -rf "$ROOT/tree" "$OUT" "$WORK"
mkdir -p "$ROOT"
cp -a /c/dgps4-a30/work/p93_a59_final/tree "$ROOT/tree"
: > "$LOG"
echo "=== AGENT44 START $(date -u +%Y-%m-%dT%H:%M:%SZ) ===" >> "$LOG"
echo "ELF sha: $(sha256sum "$PS4_ELF" | awk '{print $1}') bytes: $(wc -c < "$PS4_ELF")" >> "$LOG"
echo "MANIFEST sha: $(sha256sum "$PS4_PREPARED_MOVIES_MANIFEST" | awk '{print $1}')" >> "$LOG"
echo "TSV lines: $(grep -c . "$PS4_EXTRA_FILE_LIST")" >> "$LOG"
cd "$TREE"
bash scripts/ps4/ci/build-ps4-full-package.sh >> "$LOG" 2>&1
rc=$?
echo "=== AGENT44 END rc=$rc $(date -u +%Y-%m-%dT%H:%M:%SZ) ===" >> "$LOG"
if [ $rc -eq 0 ] && [ -f "$OUT/package-report.json" ]; then
    echo "BUILD_OK" >> "$LOG"
    exit 0
fi
exit "$rc"
