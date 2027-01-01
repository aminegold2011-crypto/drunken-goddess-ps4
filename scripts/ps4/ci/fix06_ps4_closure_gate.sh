#!/usr/bin/env bash
# fix06 PS4 closure / no-mock CI gate (agent-59 helper).
#
# Wraps tools/ps4/fix06/audit_fix06_ps4_closure.py over a built PS4 runtime ELF
# and the source tree it was built from.  Fails the build if:
#   * the ELF .symtab still defines/references Memory*Service, MemoryScriptRunner,
#     SyntheticBootMediaPlayer, MemoryBoot* fixtures, Mock*Provider,
#     run_full_round_scenario or the synthetic UI builder;
#   * host-only boot_harness/scoring_ui code is linked into the PS4 closure;
#   * the default PS4 gameplay path is disabled or still calls the memory/mock
#     gameplay fixture instead of a recovered real service.
#
# Usage (called by build-ps4-runtime.sh):
#   scripts/ps4/ci/fix06_ps4_closure_gate.sh \
#       --repo <repo> --elf <built ELF> --build-dir <cmake build> \
#       --out-dir <artifact dir> [--python <python>]
set -euo pipefail

die() { printf '[fix06-gate] ERROR: %s\n' "$*" >&2; exit 2; }
log() { printf '[fix06-gate] %s\n' "$*"; }

REPO=""
ELF=""
BUILD_DIR=""
OUT_DIR=""
PYTHON="${PYTHON:-}"
while [[ $# -gt 0 ]]; do
    case "$1" in
        --repo) REPO="${2:-}"; shift 2 ;;
        --elf) ELF="${2:-}"; shift 2 ;;
        --build-dir) BUILD_DIR="${2:-}"; shift 2 ;;
        --out-dir) OUT_DIR="${2:-}"; shift 2 ;;
        --python) PYTHON="${2:-}"; shift 2 ;;
        -h|--help) sed -n '2,22p' "$0"; exit 0 ;;
        *) die "unknown argument: $1" ;;
    esac
done

[[ -n "$REPO" ]] || die "--repo is required"
[[ -d "$REPO" ]] || die "repo directory not found: $REPO"
[[ -n "$ELF" ]] || die "--elf is required"
[[ -s "$ELF" ]] || die "ELF missing or empty: $ELF"
[[ -n "$OUT_DIR" ]] || die "--out-dir is required"
mkdir -p "$OUT_DIR"

if [[ -z "$PYTHON" ]]; then
    if command -v python3 >/dev/null 2>&1; then
        PYTHON="$(command -v python3)"
    elif command -v python >/dev/null 2>&1; then
        PYTHON="$(command -v python)"
    else
        die "python3/python not found on PATH"
    fi
fi

AUDIT_TOOL="$REPO/tools/ps4/fix06/audit_fix06_ps4_closure.py"
AUDIT_TESTS="$REPO/tests/ps4/test_fix06_ps4_closure_audit.py"
[[ -f "$AUDIT_TOOL" ]] || die "audit tool missing: $AUDIT_TOOL"
[[ -f "$AUDIT_TESTS" ]] || die "audit tests missing: $AUDIT_TESTS"

log "running fix06 audit unit tests"
tests_log="$OUT_DIR/fix06-audit-tests.log"
if ! "$PYTHON" "$AUDIT_TESTS" > "$tests_log" 2>&1; then
    cat "$tests_log" >&2 || true
    die "fix06 audit unit tests failed (log: $tests_log)"
fi
log "audit unit tests OK ($(grep -E '^Ran [0-9]+ tests' "$tests_log" | tail -n 1 || true))"

audit_args=(
    --tree "$REPO"
    --elf "$ELF"
    --require-elf
    --json-out "$OUT_DIR/fix06-ps4-closure-audit.json"
    --md-out "$OUT_DIR/fix06-ps4-closure-audit.md"
)
if [[ -n "$BUILD_DIR" ]]; then
    audit_args+=(--build-dir "$BUILD_DIR")
fi

log "auditing PS4 ELF symbols, CMake link closure and default gameplay path"
if ! "$PYTHON" "$AUDIT_TOOL" "${audit_args[@]}"; then
    die "fix06 PS4 closure/no-mock audit FAILED (see $OUT_DIR/fix06-ps4-closure-audit.md)"
fi
log "fix06 PS4 closure/no-mock audit PASS"
