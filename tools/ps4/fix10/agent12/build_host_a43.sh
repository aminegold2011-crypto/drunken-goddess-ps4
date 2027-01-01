#!/usr/bin/env bash
# agent-12 fix10 helper: host build of only the agent-43 RuntimeEngine acceptance harness.
# Usage: build_host_a43.sh <src-dir> <build-dir> <log-file>
set -u
SRC="$1"
B="$2"
LOG="$3"
BASH_B="/c${B#C:}"
rm -rf "$BASH_B"
mkdir -p "$BASH_B"
cmake -S "$SRC" -B "$B" -G Ninja \
  -DCMAKE_MAKE_PROGRAM=C:/ProgramData/chocolatey/bin/ninja.exe \
  -DCMAKE_C_COMPILER=C:/mingw64/bin/gcc.exe \
  -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe \
  -DCMAKE_BUILD_TYPE=Release -DDG_BUILD_TESTS=ON > "$LOG" 2>&1
echo "configure=$?" >> "$LOG"
cmake --build "$B" --target dg_fix10_agent43_runtime_bcs --parallel 8 >> "$LOG" 2>&1
echo "build=$?" >> "$LOG"
tail -4 "$LOG"
ls -la "$BASH_B/bin/dg_fix10_agent43_runtime_bcs.exe" 2>&1
