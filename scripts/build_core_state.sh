#!/usr/bin/env bash
# Build, test and demo the d08 state-stack / event-loop core on Linux/macOS hosts.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BUILD="${ROOT}/build/d08-host"

if command -v ninja >/dev/null 2>&1; then
    cmake -S "${ROOT}" -B "${BUILD}" -G Ninja -DCMAKE_BUILD_TYPE=RelWithDebInfo
else
    cmake -S "${ROOT}" -B "${BUILD}" -DCMAKE_BUILD_TYPE=RelWithDebInfo
fi
cmake --build "${BUILD}" --config RelWithDebInfo
ctest --test-dir "${BUILD}" --output-on-failure -C RelWithDebInfo

EXE="${BUILD}/dg_headless_loop"
if [ ! -x "${EXE}" ]; then
    EXE="${BUILD}/RelWithDebInfo/dg_headless_loop"
fi
"${EXE}" --ticks 120 --verbose
