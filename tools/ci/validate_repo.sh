#!/usr/bin/env sh
# Wrapper for tools/ci/validate_repo.py (POSIX shells).
#
# Usage:
#   sh tools/ci/validate_repo.sh [--quick] [--verbose] [--json-out FILE]
#
# Set PYTHON=/path/to/python to override interpreter discovery.
set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
REPO_ROOT=$(CDPATH= cd -- "$SCRIPT_DIR/../.." && pwd)

if [ -n "${PYTHON:-}" ]; then
  PYTHON_BIN=$PYTHON
elif command -v python3 >/dev/null 2>&1; then
  PYTHON_BIN=python3
elif command -v python >/dev/null 2>&1; then
  PYTHON_BIN=python
else
  echo "error: python3/python not found on PATH (set PYTHON)" >&2
  exit 127
fi

exec "$PYTHON_BIN" "$SCRIPT_DIR/validate_repo.py" --root "$REPO_ROOT" "$@"
