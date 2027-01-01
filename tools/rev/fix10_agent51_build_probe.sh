#!/usr/bin/env bash
# fix10 helper agent-51: build the C++ codec probe against the repo baseline
# or against an owner working-tree snapshot (the 6 BCS/GVAS/save_io files).
#
# Usage:
#   fix10_agent51_build_probe.sh --out <dir> [--repo <dir>] [--save-root <dir>]
#
#   --repo       repo root (default: two levels above this script)
#   --save-root  tree providing src/save/include + src/save/src/gvas.cpp,
#                bcs_save.cpp, save_io.cpp (default: --repo = baseline build;
#                pass the owner snapshot root to probe uncommitted owner edits)
#   --out        output directory; writes <out>/codec_probe.exe (or
#                codec_probe on non-Windows)
#
# Requires g++ (C++17) on PATH (verified with g++ 15.2.0 MinGW64).
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="$(cd "$SCRIPT_DIR/../.." && pwd)"
SAVE_ROOT=""
OUT=""

while [ $# -gt 0 ]; do
  case "$1" in
    --repo) REPO="$2"; shift 2 ;;
    --save-root) SAVE_ROOT="$2"; shift 2 ;;
    --out) OUT="$2"; shift 2 ;;
    *) echo "unknown argument: $1" >&2; exit 2 ;;
  esac
done
if [ -z "$OUT" ]; then
  echo "--out is required" >&2
  exit 2
fi
if [ -z "$SAVE_ROOT" ]; then
  SAVE_ROOT="$REPO"
fi
mkdir -p "$OUT"

SRCS=(
  "$REPO/src/save/src/json.cpp"
  "$REPO/src/save/src/codec.cpp"
  "$REPO/src/save/src/dgrs.cpp"
  "$REPO/src/save/src/settings.cpp"
  "$REPO/src/save/src/game_user_settings.cpp"
  "$REPO/src/save/src/gameplay.cpp"
  "$REPO/src/save/src/store.cpp"
  "$REPO/src/save/src/settings_store.cpp"
  "$REPO/src/save/src/paths.cpp"
  "$REPO/src/save/src/bcs_settings_ini.cpp"
  "$REPO/src/save/src/bcs_paths.cpp"
  "$SAVE_ROOT/src/save/src/gvas.cpp"
  "$SAVE_ROOT/src/save/src/bcs_save.cpp"
  "$SAVE_ROOT/src/save/src/save_io.cpp"
)
EXTRA_INC=()
if [ "$(cd "$SAVE_ROOT" && pwd)" != "$(cd "$REPO" && pwd)" ]; then
  EXTRA_INC=(-I"$SAVE_ROOT/src/save/include")
fi

EXE="$OUT/codec_probe.exe"
if ! command -v g++ >/dev/null 2>&1; then
  EXE="$OUT/codec_probe"
fi
g++ -std=c++17 -O2 -D_CRT_SECURE_NO_WARNINGS -w \
  "${EXTRA_INC[@]}" -I"$REPO/src/save/include" \
  "$SCRIPT_DIR/fix10_agent51_codec_probe.cpp" "${SRCS[@]}" \
  -o "$EXE"
echo "built $EXE"
