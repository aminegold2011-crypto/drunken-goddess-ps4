#!/usr/bin/env bash
# Build and run the standalone host runtime video service tests
# (src/runtime + tests/runtime).
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
build_dir="${1:-$repo_root/build/runtime-host}"
timing_report="${2:-}"

cmake -S "$repo_root/tests/runtime" -B "$build_dir" -DCMAKE_BUILD_TYPE=Release
cmake --build "$build_dir" --config Release
ctest --test-dir "$build_dir" -C Release --output-on-failure

if [[ -n "$timing_report" ]]; then
  mkdir -p "$(dirname "$timing_report")"
  exe=""
  for candidate in \
    "$build_dir/Release/dg_runtime_tests.exe" \
    "$build_dir/dg_runtime_tests.exe" \
    "$build_dir/dg_runtime_tests"; do
    if [[ -x "$candidate" ]]; then
      exe="$candidate"
      break
    fi
  done
  if [[ -z "$exe" ]]; then
    echo "dg_runtime_tests executable not found under $build_dir" >&2
    exit 1
  fi
  "$exe" --timing-report "$timing_report"
  echo "Timing report: $timing_report"
fi
