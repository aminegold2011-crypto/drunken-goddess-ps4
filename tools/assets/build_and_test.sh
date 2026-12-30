#!/usr/bin/env sh
# build_and_test.sh - Configure, build and test the dgpack C++ library and tools.
#
# Usage (from anywhere):
#   sh tools/assets/build_and_test.sh [build_dir] [--system-zlib]
#
# Environment: CMAKE (default: cmake), PYTHON (default: python3 or python).
set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
REPO_ROOT=$(CDPATH= cd -- "$SCRIPT_DIR/../.." && pwd)
BUILD_DIR=${1:-build/dgpack}
USE_SYSTEM_ZLIB=0
for arg in "$@"; do
  case "$arg" in
    --system-zlib) USE_SYSTEM_ZLIB=1 ;;
  esac
done

CMAKE_BIN=${CMAKE:-cmake}
if [ -n "${PYTHON:-}" ]; then
  PYTHON_BIN=$PYTHON
elif command -v python3 >/dev/null 2>&1; then
  PYTHON_BIN=python3
else
  PYTHON_BIN=python
fi

cd "$REPO_ROOT"
set -- -S src/assets -B "$BUILD_DIR" -G Ninja -DCMAKE_BUILD_TYPE=RelWithDebInfo
if [ "$USE_SYSTEM_ZLIB" = "1" ]; then
  set -- "$@" -DDGPACK_USE_SYSTEM_ZLIB=ON
fi

echo "[dgpack] $CMAKE_BIN $*"
"$CMAKE_BIN" "$@"
echo "[dgpack] $CMAKE_BIN --build $BUILD_DIR"
"$CMAKE_BIN" --build "$BUILD_DIR"

echo "[dgpack] $PYTHON_BIN tools/assets/test_dgpack.py"
"$PYTHON_BIN" tools/assets/test_dgpack.py --fixture-dir tests/fixtures/dgpack
echo "[dgpack] fixture semantic check"
"$PYTHON_BIN" tools/assets/make_fixture.py --check tests/fixtures/dgpack

echo "[dgpack] ctest --test-dir $BUILD_DIR --output-on-failure"
ctest --test-dir "$BUILD_DIR" --output-on-failure
echo "[dgpack] all checks passed"
