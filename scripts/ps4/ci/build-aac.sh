#!/usr/bin/env bash
# Build the pinned FDK-AAC v2.0.3 decoder subset (100 sources) into a single
# deterministic static archive libdg_aac.a for host validation and/or the
# PS4/Orbis target (fix05).
#
#   scripts/ps4/ci/build-aac.sh [--variant host|orbis|all]
#       [--src DIR] [--out-dir DIR] [--toolchain DIR]
#       [--cxx TOOL] [--ar TOOL] [--jobs N]
#
# Defaults / environment:
#   AAC_SRC            FDK-AAC v2.0.3 source tree (fetch with
#                      scripts/ps4/ci/fetch-aac-ci.sh)
#   PS4_OUT_DIR        output dir (default: ./artifacts/aac). For --variant
#                      all: <out-dir>/host/libdg_aac.a and
#                      <out-dir>/orbis/libdg_aac.a; single variant:
#                      <out-dir>/libdg_aac.a
#   PS4_TOOLCHAIN / OO_PS4_TOOLCHAIN / OPENORBIS_ROOT
#                      OpenOrbis toolchain root for the orbis variant
#   PS4_CXX            host LLVM clang++ for orbis (default: clang++-18, clang++)
#   HOST_CXX           host C++ compiler for host variant (default: c++, g++)
#   PS4_AR             archiver (default: llvm-ar-18, llvm-ar, ar)
#   PS4_JOBS           parallel compile jobs (default nproc / 2)
set -euo pipefail

log() { printf '[aac] %s\n' "$*"; }
die() {
    printf '[aac] ERROR: %s\n' "$*" >&2
    exit 1
}

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../../.." && pwd)"

VARIANT="all"
SRC="${AAC_SRC:-${FDK_AAC_SRC:-}}"
OUT_DIR="${PS4_OUT_DIR:-$PWD/artifacts/aac}"
TOOLCHAIN="${PS4_TOOLCHAIN:-${OO_PS4_TOOLCHAIN:-${OPENORBIS_ROOT:-/opt/pacbrew/ps4/openorbis}}}"
JOBS="${PS4_JOBS:-$(nproc 2>/dev/null || printf '2')}"
CXX_OVERRIDE="${PS4_CXX:-}"
HOST_CXX="${HOST_CXX:-}"
AR_OVERRIDE="${PS4_AR:-}"

while [[ $# -gt 0 ]]; do
    case "$1" in
        --variant) VARIANT="${2:?}"; shift 2 ;;
        --src) SRC="${2:?}"; shift 2 ;;
        --out-dir) OUT_DIR="${2:?}"; shift 2 ;;
        --toolchain) TOOLCHAIN="${2:?}"; shift 2 ;;
        --cxx) CXX_OVERRIDE="${2:?}"; shift 2 ;;
        --ar) AR_OVERRIDE="${2:?}"; shift 2 ;;
        --jobs) JOBS="${2:?}"; shift 2 ;;
        -h | --help) sed -n '2,22p' "$0"; exit 0 ;;
        *) die "unknown argument: $1" ;;
    esac
done

case "$VARIANT" in
    host | orbis | all) ;;
    *) die "--variant must be host, orbis or all (got '$VARIANT')" ;;
esac

[[ -n "$SRC" ]] || die "set AAC_SRC or pass --src <FDK-AAC v2.0.3 source tree>"
[[ -d "$SRC" ]] || die "FDK-AAC source directory not found: $SRC"
[[ -n "$OUT_DIR" && "$OUT_DIR" != "/" ]] || die "invalid --out-dir '$OUT_DIR'"

case "$(uname -s)" in
    MINGW* | MSYS* | CYGWIN*) PLATFORM=windows ;;
    Darwin) PLATFORM=macos ;;
    *) PLATFORM=linux ;;
esac
NATIVE_PATHS=0
if [[ "$PLATFORM" == windows ]] && command -v cygpath >/dev/null 2>&1; then
    NATIVE_PATHS=1
fi
native_path() {
    if [[ "$NATIVE_PATHS" == 1 ]]; then
        cygpath -m "$1"
    else
        printf '%s\n' "$1"
    fi
}
PYTHON_BIN="${PYTHON:-}"
if [[ -z "$PYTHON_BIN" ]]; then
    if command -v python3 >/dev/null 2>&1; then
        PYTHON_BIN=python3
    elif command -v python >/dev/null 2>&1; then
        PYTHON_BIN=python
    else
        die "python3/python not found on PATH"
    fi
fi

if [[ -z "$AR_OVERRIDE" ]]; then
    if command -v llvm-ar-18 >/dev/null 2>&1; then AR_OVERRIDE=llvm-ar-18
    elif command -v llvm-ar >/dev/null 2>&1; then AR_OVERRIDE=llvm-ar
    elif command -v ar >/dev/null 2>&1; then AR_OVERRIDE=ar
    else die "no archiver found (llvm-ar-18/llvm-ar/ar)"
    fi
fi

mkdir -p "$OUT_DIR"

build_variant() {
    local variant="$1" dest="$2" cxx="$3"
    local params=(
        "$REPO_ROOT/scripts/ps4/ci/build_aac.py"
        --variant "$variant"
        --src "$(native_path "$(cd "$SRC" && pwd)")"
        --out-dir "$(native_path "$(mkdir -p "$dest" && cd "$dest" && pwd)")"
        --jobs "$JOBS"
    )
    if [[ -n "$AR_OVERRIDE" ]]; then
        if [[ -f "$AR_OVERRIDE" || "$AR_OVERRIDE" == */* || "$AR_OVERRIDE" == *\\* ]]; then
            params+=(--ar "$(native_path "$(cd "$(dirname "$AR_OVERRIDE")" && pwd)/$(basename "$AR_OVERRIDE")")")
        else
            params+=(--ar "$AR_OVERRIDE")
        fi
    fi
    if [[ -n "$cxx" ]]; then
        if [[ -f "$cxx" || "$cxx" == */* || "$cxx" == *\\* ]]; then
            params+=(--cxx "$(native_path "$(cd "$(dirname "$cxx")" && pwd)/$(basename "$cxx")")")
        else
            params+=(--cxx "$cxx")
        fi
    fi
    if [[ "$variant" == orbis ]]; then
        [[ -d "$TOOLCHAIN" ]] || die "OpenOrbis toolchain not found: $TOOLCHAIN"
        params+=(--toolchain "$(native_path "$(cd "$TOOLCHAIN" && pwd)")")
    fi
    log "building $variant FDK-AAC archive in $dest"
    "$PYTHON_BIN" "${params[@]}"
}

case "$VARIANT" in
    host)
        build_variant host "$OUT_DIR" "$HOST_CXX"
        ;;
    orbis)
        build_variant orbis "$OUT_DIR" "$CXX_OVERRIDE"
        ;;
    all)
        build_variant host "$OUT_DIR/host" "$HOST_CXX"
        build_variant orbis "$OUT_DIR/orbis" "$CXX_OVERRIDE"
        ;;
esac

log "done (variant=$VARIANT, out=$OUT_DIR)"
