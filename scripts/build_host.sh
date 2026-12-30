#!/usr/bin/env bash
# Configure, build and test the host runtime skeleton on Linux/macOS (GCC/Clang).
set -euo pipefail

usage() {
  cat <<'EOF'
Usage: scripts/build_host.sh [options]

Options:
  --config NAME         Debug, Release, RelWithDebInfo or MinSizeRel (default: Release)
  --cxx-standard N      C++ standard, 17 or 20 (default: 20)
  --build-dir DIR       Build directory (default: <repo>/build/host)
  --generator NAME      CMake generator (for example "Ninja" or "Unix Makefiles")
  --toolchain-file F    CMake toolchain file
  --warnings-as-errors  Configure with DG_WARNINGS_AS_ERRORS=ON
  --clean               Remove the build directory before configuring
  --no-tests            Configure with DG_BUILD_TESTS=OFF and skip CTest
  -h, --help            Show this help
EOF
}

config="Release"
cxx_standard="20"
build_dir=""
generator=""
toolchain_file=""
warnings_as_errors=0
clean=0
run_tests=1

while [[ $# -gt 0 ]]; do
  case "$1" in
    --config)
      [[ $# -ge 2 ]] || { echo "error: --config requires a value" >&2; exit 2; }
      config="$2"; shift 2 ;;
    --config=*)
      config="${1#*=}"; shift ;;
    --cxx-standard)
      [[ $# -ge 2 ]] || { echo "error: --cxx-standard requires a value" >&2; exit 2; }
      cxx_standard="$2"; shift 2 ;;
    --cxx-standard=*)
      cxx_standard="${1#*=}"; shift ;;
    --build-dir)
      [[ $# -ge 2 ]] || { echo "error: --build-dir requires a value" >&2; exit 2; }
      build_dir="$2"; shift 2 ;;
    --build-dir=*)
      build_dir="${1#*=}"; shift ;;
    --generator)
      [[ $# -ge 2 ]] || { echo "error: --generator requires a value" >&2; exit 2; }
      generator="$2"; shift 2 ;;
    --generator=*)
      generator="${1#*=}"; shift ;;
    --toolchain-file)
      [[ $# -ge 2 ]] || { echo "error: --toolchain-file requires a value" >&2; exit 2; }
      toolchain_file="$2"; shift 2 ;;
    --toolchain-file=*)
      toolchain_file="${1#*=}"; shift ;;
    --warnings-as-errors)
      warnings_as_errors=1; shift ;;
    --clean)
      clean=1; shift ;;
    --no-tests)
      run_tests=0; shift ;;
    -h|--help)
      usage; exit 0 ;;
    *)
      echo "error: unknown argument: $1" >&2
      usage >&2
      exit 2 ;;
  esac
done

case "${config}" in
  Debug|Release|RelWithDebInfo|MinSizeRel) ;;
  *) echo "error: invalid --config '${config}'" >&2; exit 2 ;;
esac
case "${cxx_standard}" in
  17|20) ;;
  *) echo "error: --cxx-standard must be 17 or 20" >&2; exit 2 ;;
esac

script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
repo_root="$(cd "${script_dir}/.." && pwd)"

if [[ -z "${build_dir}" ]]; then
  build_dir="${repo_root}/build/host"
elif [[ "${build_dir}" != /* ]]; then
  build_dir="${repo_root}/${build_dir}"
fi

if [[ "${clean}" -eq 1 ]]; then
  rm -rf "${build_dir}"
fi

cmake_args=(
  -S "${repo_root}"
  -B "${build_dir}"
  "-DDG_CXX_STANDARD=${cxx_standard}"
  "-DCMAKE_BUILD_TYPE=${config}"
)
if [[ -n "${generator}" ]]; then
  cmake_args+=(-G "${generator}")
fi
if [[ -n "${toolchain_file}" ]]; then
  cmake_args+=("-DCMAKE_TOOLCHAIN_FILE=${toolchain_file}")
fi
if [[ "${warnings_as_errors}" -eq 1 ]]; then
  cmake_args+=(-DDG_WARNINGS_AS_ERRORS=ON)
fi
if [[ "${run_tests}" -eq 0 ]]; then
  cmake_args+=(-DDG_BUILD_TESTS=OFF)
fi

echo "== configure =="
cmake "${cmake_args[@]}"

echo "== build =="
cmake --build "${build_dir}" --config "${config}" --parallel

if [[ "${run_tests}" -eq 1 ]]; then
  echo "== test =="
  ctest --test-dir "${build_dir}" -C "${config}" --output-on-failure
fi

echo "host build complete: ${build_dir} (${config}, C++${cxx_standard})"
