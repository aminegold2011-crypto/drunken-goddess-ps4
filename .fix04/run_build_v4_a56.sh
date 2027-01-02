#!/usr/bin/env bash
set -uo pipefail
export PATH="/usr/bin:/c/hostedtoolcache/windows/Python/3.12.10/x64:/c/Program Files/CMake/bin:/c/ProgramData/Chocolatey/bin:/c/mingw64/bin:$PATH"
ROOT=/d/fix02_v4/pkg
BASE=/c/dgps4-a56/work/par12_agent56
FIX=/d/fix02_v4
TREE=/c/dgps4-a56/work/fix02_v4/elf/src
OUT="$ROOT/out"
WORK="$ROOT/work"
LOG="$ROOT/build.log"
ELF=/c/dgps4-a56/work/fix02_v4/elf/out/drunken_goddess.elf
UROOT="$FIX/v21/extract/uroot"
TOOLCHAIN="$BASE/openorbis/OpenOrbis/PS4Toolchain"
mkdir -p "$ROOT"
cp "$FIX/extra_files_313.local.tsv" "$ROOT/extra_files_313.local.tsv"
cp "$FIX/package_full_patched.py" "$TREE/scripts/ps4/package_full.py"
export OO_PS4_TOOLCHAIN="$(cygpath -m "$TOOLCHAIN")"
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
export PS4_BUNDLE_DIR="$FIX/bundle_v2"
export PS4_REFERENCE_DIR="$TREE/analysis/bundle_v2"
export PS4_SHADER_DIR="$UROOT/assets/shaders"
export PS4_PREPARED_MOVIES_MANIFEST="$UROOT/assets/prepared_movies_manifest.json"
unset PS4_EXTRA_FILES || true
export PS4_EXTRA_FILE_LIST="$ROOT/extra_files_313.local.tsv"
export PS4_OUT_DIR="$OUT"
export PS4_BUILD_ROOT="$WORK"
export PYTHON="python"
export DOTNET_ROLL_FORWARD="Major"
export DOTNET_SYSTEM_GLOBALIZATION_INVARIANT="1"
: > "$LOG"
echo "=== FIX02 V4 BUILD START $(date -u +%Y-%m-%dT%H:%M:%SZ) ===" >> "$LOG"
echo "SOURCE=fix04 snapshot (opencode/fix04-src)" >> "$LOG"
echo "ELF sha: $(sha256sum "$ELF" | awk '{print $1}')" >> "$LOG"
echo "MANIFEST sha: $(sha256sum "$PS4_PREPARED_MOVIES_MANIFEST" | awk '{print $1}')" >> "$LOG"
echo "TSV lines: $(grep -c . "$PS4_EXTRA_FILE_LIST")" >> "$LOG"
rm -rf "$OUT" "$WORK"
cd "$TREE"
bash scripts/ps4/ci/build-ps4-full-package.sh >> "$LOG" 2>&1
rc=$?
echo "=== FIX02 V4 BUILD END rc=$rc $(date -u +%Y-%m-%dT%H:%M:%SZ) ===" >> "$LOG"
echo "$rc" > "$ROOT/status.txt"
exit "$rc"
