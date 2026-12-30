#!/usr/bin/env bash
# Configure, build and test the d05 2D UI text renderer on the host (Linux/macOS).
#
# Standalone host build of src/ui (CMake target dg_ui, tests and sample demo).
# The optional d04 renderer adapter (D04RenderSink) is enabled automatically
# when src/render/renderer.h exists next to src/ui (i.e. after the d04 branch is
# merged), or when D04_SOURCE_DIR points at a checked-out src/render directory.
# No original game files are required: CMake generates deterministic synthetic
# test-only TrueType fixture faces at build time
# (tools/text/gen_test_fixture_font.py). Tests and the sample demo use those
# faces; host system fonts remain available via --font-system (see
# src/ui/system_fonts.cpp). There is no embedded 5x7 bitmap fallback font.
#
# Usage:
#   scripts/build_ui_host.sh [options]
# Options:
#   --build-dir DIR        Build directory (default: <repo>/build/ui-host)
#   --build-type TYPE      CMAKE_BUILD_TYPE (default: Release)
#   --d04-source DIR       Path to a d04 src/render directory (contains renderer.h)
#   --compiler PATH        C++ compiler (default: CMake default / c++)
#   --backend NAME         Demo backend: software (default) or d04
#   --no-tests             Configure with -DDG_UI_BUILD_TESTS=OFF
#   --run-demo             Run the sample renderer after tests
#   --clean                Remove the build directory first
#   -h, --help             Show this help
set -euo pipefail

script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
repo_root="$(cd "${script_dir}/.." && pwd)"
ui_source="${repo_root}/src/ui"
build_dir=""
build_type="Release"
d04_source=""
compiler=""
backend="software"
no_tests=0
run_demo=0
clean=0

while [[ $# -gt 0 ]]; do
  case "$1" in
    --build-dir) build_dir="$2"; shift 2 ;;
    --build-type) build_type="$2"; shift 2 ;;
    --d04-source) d04_source="$2"; shift 2 ;;
    --compiler) compiler="$2"; shift 2 ;;
    --backend) backend="$2"; shift 2 ;;
    --no-tests) no_tests=1; shift ;;
    --run-demo) run_demo=1; shift ;;
    --clean) clean=1; shift ;;
    -h|--help) sed -n '2,22p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) echo "unknown option: $1" >&2; exit 2 ;;
  esac
done

if [[ "${backend}" != "software" && "${backend}" != "d04" ]]; then
  echo "error: --backend must be 'software' or 'd04' (got '${backend}')" >&2
  exit 2
fi
if [[ -z "${build_dir}" ]]; then
  build_dir="${repo_root}/build/ui-host"
fi
if [[ "${clean}" == "1" && -d "${build_dir}" ]]; then
  rm -rf "${build_dir}"
fi

gen_args=()
if command -v ninja >/dev/null 2>&1; then
  gen_args=(-G Ninja)
fi

configure_args=(-S "${ui_source}" -B "${build_dir}" "${gen_args[@]}" "-DCMAKE_BUILD_TYPE=${build_type}")
if [[ -n "${compiler}" ]]; then
  configure_args+=("-DCMAKE_CXX_COMPILER=${compiler}")
fi
if [[ -n "${d04_source}" ]]; then
  if [[ ! -f "${d04_source}/renderer.h" ]]; then
    echo "error: --d04-source does not contain renderer.h: ${d04_source}" >&2
    exit 2
  fi
  configure_args+=("-DDG_UI_D04_SOURCE_DIR=${d04_source}")
fi
if [[ "${no_tests}" == "1" ]]; then
  configure_args+=(-DDG_UI_BUILD_TESTS=OFF)
fi

echo "[d05] cmake ${configure_args[*]}"
cmake "${configure_args[@]}"
echo "[d05] build"
cmake --build "${build_dir}" -j "$(getconf _NPROCESSORS_ONLN 2>/dev/null || echo 4)"

if [[ "${no_tests}" != "1" ]]; then
  echo "[d05] ctest"
  ctest --test-dir "${build_dir}" --output-on-failure
fi

if [[ "${run_demo}" == "1" ]]; then
  out_dir="${build_dir}/test_output"
  mkdir -p "${out_dir}"
  demo="${build_dir}/bin/dg_ui_text_demo"
  [[ -x "${demo}" ]] || demo="${build_dir}/dg_ui_text_demo"
  backend="software"
  if [[ -n "${d04_source}" ]]; then
    backend="d04"
  fi
  "${demo}" --backend "${backend}" --out "${out_dir}/d05_sample_text_${backend}.ppm"
fi
echo "[d05] done (${build_dir})"
