#!/usr/bin/env bash
# agent-19 p93: corrected canonical v2.1 single-file PKG on agent-45.
# Same recipe as canonical a44 c1d9a22a, EXCEPT PS4_ELF = 9f39fd06... built from
# canonical 5ad3c14a + p16 post-closure delta b713d4ef (U10 overflow fix,
# U11/U18/U19 native search rules). Isolated dir; reuses a45 tree/bundle/inputs.
set -uo pipefail
BASE=/c/dgps4-a45/work/p93_agent45
IN="$BASE/pkg_inputs/extracted"
ROOT=/c/dgps4-a45/work/p93_a19_oh264_pkg
TREE="$ROOT/tree"
OUT="$ROOT/out"
WORK="$ROOT/work"
LOG="$ROOT/build.log"
ELF=/c/dgps4-a45/work/p93_a19_canon/build-oh264/bin/drunken_goddess
export OO_PS4_TOOLCHAIN="$BASE/tools/PS4Toolchain"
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
export PS4_ELF="$ELF"
export PS4_BUNDLE_DIR="$IN/bundle_v2"
export PS4_REFERENCE_DIR="$TREE/analysis/bundle_v2"
export PS4_SHADER_DIR="$BASE/out/shaders_sb"
export PS4_PREPARED_MOVIES_MANIFEST="$IN/final_inputs/prepared_movies_manifest.uniform720.agent12-370f53cf.json"
unset PS4_EXTRA_FILES || true
export PS4_EXTRA_FILE_LIST="$IN/local_inputs/extra_files_313.local.tsv"
export PS4_OUT_DIR="$OUT"
export PS4_BUILD_ROOT="$WORK"
export PYTHON="python"
rm -rf "$ROOT/tree" "$OUT" "$WORK"
mkdir -p "$ROOT"
cp -a "$IN/tree" "$ROOT/tree"
: > "$LOG"
echo "=== A19 START $(date -u +%Y-%m-%dT%H:%M:%SZ) ===" >> "$LOG"
echo "ELF sha: $(sha256sum "$PS4_ELF" | awk '{print $1}') bytes: $(wc -c < "$PS4_ELF")" >> "$LOG"
echo "MANIFEST sha: $(sha256sum "$PS4_PREPARED_MOVIES_MANIFEST" | awk '{print $1}')" >> "$LOG"
echo "TSV lines: $(grep -c . "$PS4_EXTRA_FILE_LIST")" >> "$LOG"
echo "SHADERS: $(find "$PS4_SHADER_DIR" -maxdepth 1 -type f -name '*.sb' | wc -l)" >> "$LOG"
cd "$TREE"
bash scripts/ps4/ci/build-ps4-full-package.sh >> "$LOG" 2>&1
rc=$?
echo "=== A19 END rc=$rc $(date -u +%Y-%m-%dT%H:%M:%SZ) ===" >> "$LOG"
if [ $rc -eq 0 ] && [ -f "$OUT/package-report.json" ]; then
    echo "BUILD_OK" >> "$LOG"
    sha256sum "$OUT"/*.pkg >> "$LOG" 2>/dev/null || true
    exit 0
fi
exit "$rc"
