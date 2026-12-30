#!/usr/bin/env bash
# Build the full PS4 Drunken Goddess package (app ELF/eboot + x12 asset bundle)
# into an unsigned fake PKG and verify every staging/extraction layer.
#
# Pipeline (task s14; see docs/ps4/packaging.md section 8):
#   0. When building the app with DG_RENDER_PS4_GNM=ON (default): build
#      opengnm-psbc, compile + validate the five GNM .sb shaders and build
#      OpenGNM's Orbis libopengnm.a (scripts/ps4/ci/gnm_prepare.sh).
#   1. Obtain the app binary: prebuilt PS4_EBOOT, prebuilt PS4_ELF, or build
#      the CMake target (default drunken_goddess) with the verified OpenOrbis
#      v0.5.4 headers/libs/link.x and host LLVM clang/clang++/ld.lld.
#   2. Convert ELF -> fSELF eboot.bin + oelf with create-fself (unless a
#      prebuilt PS4_EBOOT was supplied or PS4_PACKAGE_DRY_RUN=1).
#   3. Run scripts/ps4/package_full.py:
#        - fixture mode: generate a tiny synthetic x12 bundle from committed
#          fixtures via scripts/ps4/ci/make_fixture_bundle.py;
#        - full mode: use --bundle-dir (validated with
#          tools/ps4/validate_asset_manifest.py --verify-payloads, lock/index
#          consistency, 2.5 GiB budget and x12 reference hashes).
#      The script stages eboot/sce_sys/sce_module/assets (+ assets/shaders/*.sb
#      when GNM is ON so the console path /app0/assets/shaders resolves), runs
#      build_pkg.py (sfo -> create-gp4 -> pkg_build -> pkg_validate 28/28 [OK]),
#      verifies the fake PKG magic, extracts it with pkg_extract and compares
#      every inner-PFS staged file by size + SHA-256, then writes
#      package-report.json.
#   4. Write build-info.txt and SHA256SUMS.txt covering every artifact/log.
#
# Works on ubuntu-latest CI (Linux bin/ tools + clang-18/lld-18) and under Git
# Bash on Windows (bin/windows tools + LLVM clang/lld + Windows Python).
#
# Environment:
#   OO_PS4_TOOLCHAIN / OPENORBIS_ROOT  verified OpenOrbis root
#                                      (default /opt/pacbrew/ps4/openorbis)
#   PS4_OUT_DIR                        artifact output dir (default ./artifacts)
#   PS4_BUILD_ROOT                     scratch dir (default $RUNNER_TEMP/dgps4-ps4-full-package)
#   PS4_PACKAGE_MODE                   fixture (default) or full
#   PS4_BUNDLE_DIR                     x12 bundle dir (required for full mode)
#   PS4_ELF                            optional prebuilt app ELF
#   PS4_EBOOT                          optional prebuilt fSELF eboot.bin
#   PS4_PACKAGE_DRY_RUN                1 = validate/plan only (no PKG/extract)
#   PS4_CMAKE_TARGET                   CMake target to build (default drunken_goddess)
#   PS4_RENDER_PS4_GNM                 DG_RENDER_PS4_GNM value (default ON)
#   PS4_SHADER_DIR                     optional prebuilt .sb shader dir to stage
#                                      (default: the validated build output when
#                                      GNM is ON and the app is built here)
#   GLSLANG_VALIDATOR / GLSLANG_ROOT   glslang CLI or install prefix (GNM ON)
#   PS4_PSBC_WORK / PS4_PSBC_DIST      optional persistent opengnm-psbc caches
#   PS4_CLANG / PS4_CXX / PS4_LD / PS4_AR / PS4_RANLIB
#                                      host LLVM tools (default clang-18/..., ld.lld-18/...)
#   PS4_CMAKE_GENERATOR                optional CMake generator override
#   PS4_JOBS                           parallel build jobs (default nproc)
#   PS4_CONTENT_ID / PS4_TITLE_ID / PS4_TITLE / PS4_VERSION
#                                      package metadata (defaults below)
#   PS4_REFERENCE_DIR                  full mode: reference metadata dir
#                                      (default repo analysis/bundle)
#   PS4_ALLOW_NONREFERENCE_BUNDLE      1 = full mode accepts another valid bundle
#   PS4_PACKAGE_KEEP_EXTRACT           1 = keep verified pkg_extract tree in scratch
#   PS4_PACKAGE_NO_HARDLINK            1 = copy bundle payloads into staging
#   PS4_COMPAT_LIBDIR                  optional libssl.so.1.1/libcrypto.so.1.1 dir
#                                      for PkgTool.Core (Linux CI default below)
set -euo pipefail

log() { printf '[ps4-full-package] %s\n' "$*"; }
die() {
    printf '[ps4-full-package] ERROR: %s\n' "$*" >&2
    exit 1
}

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../../.." && pwd)"

TOOLCHAIN="${OO_PS4_TOOLCHAIN:-${OPENORBIS_ROOT:-/opt/pacbrew/ps4/openorbis}}"
TOOLCHAIN="${TOOLCHAIN%/}"
OUT_DIR="${PS4_OUT_DIR:-$PWD/artifacts}"
JOBS="${PS4_JOBS:-$(nproc 2>/dev/null || printf '2')}"
BUILD_ROOT="${PS4_BUILD_ROOT:-${RUNNER_TEMP:-/tmp}/dgps4-ps4-full-package}"
TITLE_ID="${PS4_TITLE_ID:-DGOD00001}"
CONTENT_ID="${PS4_CONTENT_ID:-IV0000-${TITLE_ID}_00-DRUNKENGODDESS00}"
TITLE="${PS4_TITLE:-Drunken Goddess Reflux}"
VERSION="${PS4_VERSION:-1.00}"
MODE="${PS4_PACKAGE_MODE:-fixture}"
DRY_RUN="${PS4_PACKAGE_DRY_RUN:-0}"
BUNDLE_DIR="${PS4_BUNDLE_DIR:-}"
ELF_INPUT="${PS4_ELF:-}"
EBOOT_INPUT="${PS4_EBOOT:-}"
CMAKE_TARGET="${PS4_CMAKE_TARGET:-drunken_goddess}"
RENDER_GNM="${PS4_RENDER_PS4_GNM:-ON}"
SHADER_DIR_INPUT="${PS4_SHADER_DIR:-}"

case "$MODE" in
    fixture | full) ;;
    *) die "PS4_PACKAGE_MODE must be 'fixture' or 'full' (got '$MODE')" ;;
esac
case "$RENDER_GNM" in
    ON | OFF) ;;
    *) die "PS4_RENDER_PS4_GNM must be 'ON' or 'OFF' (got '$RENDER_GNM')" ;;
esac
if [[ -n "$SHADER_DIR_INPUT" && ! -d "$SHADER_DIR_INPUT" ]]; then
    die "PS4_SHADER_DIR='$SHADER_DIR_INPUT' is not a directory"
fi
case "$DRY_RUN" in
    0 | 1) ;;
    *) die "PS4_PACKAGE_DRY_RUN must be 0 or 1 (got '$DRY_RUN')" ;;
esac
if [[ "$MODE" == full ]]; then
    [[ -n "$BUNDLE_DIR" ]] || die "PS4_PACKAGE_MODE=full requires PS4_BUNDLE_DIR=<x12 bundle dir>"
    [[ -d "$BUNDLE_DIR" ]] || die "PS4_BUNDLE_DIR='$BUNDLE_DIR' is not a directory"
fi
if [[ -n "$EBOOT_INPUT" && ! -f "$EBOOT_INPUT" ]]; then
    die "PS4_EBOOT='$EBOOT_INPUT' not found"
fi
if [[ -n "$ELF_INPUT" && ! -f "$ELF_INPUT" ]]; then
    die "PS4_ELF='$ELF_INPUT' not found"
fi

case "$(uname -s)" in
    MINGW* | MSYS* | CYGWIN*) PLATFORM=windows; CDIR=windows; EXE=.exe ;;
    Darwin) PLATFORM=macos; CDIR=macos; EXE= ;;
    *) PLATFORM=linux; CDIR=linux; EXE= ;;
esac

NATIVE_PATHS=0
if [[ "$PLATFORM" == windows ]] && command -v cygpath >/dev/null 2>&1; then
    NATIVE_PATHS=1
fi
native() {
    if [[ "$NATIVE_PATHS" == 1 ]]; then
        cygpath -m "$1"
    else
        printf '%s\n' "$1"
    fi
}

resolve_tool() {
    local name candidate
    name="$1"
    if [[ "$name" == */* ]]; then
        candidate="$name"
    else
        candidate="$(command -v "$name" 2>/dev/null || true)"
    fi
    [[ -n "$candidate" ]] || return 1
    if [[ "$PLATFORM" == windows && ! -f "$candidate" && -f "${candidate}.exe" ]]; then
        candidate="${candidate}.exe"
    fi
    [[ -f "$candidate" ]] || return 1
    printf '%s\n' "$candidate"
}

pick_tool() {
    local name resolved
    for name in "$@"; do
        if resolved="$(resolve_tool "$name")"; then
            printf '%s\n' "$resolved"
            return 0
        fi
    done
    return 1
}

choose_tool() {
    local configured names
    configured="$1"
    shift
    names="$*"
    if [[ -n "$configured" ]]; then
        resolve_tool "$configured" || die "configured host tool not found: $configured"
    else
        pick_tool "$@" || die "required host tool not found on PATH: $names"
    fi
}

PYTHON_BIN="$(choose_tool "${PYTHON:-}" python3 python)"
pick_tool sha256sum >/dev/null || die "required host tool not found on PATH: sha256sum"
pick_tool od >/dev/null || die "required host tool not found on PATH: od"

# shellcheck source=gnm_prepare.sh
source "$SCRIPT_DIR/gnm_prepare.sh"

[[ -d "$TOOLCHAIN" ]] \
    || die "OpenOrbis toolchain not found at '$TOOLCHAIN'. Run scripts/ps4/ci/install-openorbis-ci.sh first or set OO_PS4_TOOLCHAIN/OPENORBIS_ROOT."
for rel in \
    "link.x" \
    "lib/crt1.o" \
    "lib/libc.a" \
    "lib/libc++.a" \
    "lib/libkernel.so" \
    "include/orbis/libkernel.h" \
    "include/c++/v1/iostream" \
    "samples/hello_world/sce_sys/about/right.sprx" \
    "samples/hello_world/sce_module/libc.prx" \
    "samples/hello_world/sce_module/libSceFios2.prx" \
    "bin/$CDIR/create-fself$EXE" \
    "bin/$CDIR/create-gp4$EXE" \
    "bin/$CDIR/PkgTool.Core$EXE" \
    "bin/$CDIR/readoelf$EXE"; do
    [[ -s "$TOOLCHAIN/$rel" ]] || die "OpenOrbis toolchain is missing '$rel' under $TOOLCHAIN"
done

[[ -n "$OUT_DIR" && "$OUT_DIR" != "/" ]] \
    || die "PS4_OUT_DIR must be a non-root directory (got '$OUT_DIR')"
[[ -n "$BUILD_ROOT" && "$BUILD_ROOT" != "/" ]] \
    || die "PS4_BUILD_ROOT must be a non-root directory (got '$BUILD_ROOT')"
[[ -n "$CONTENT_ID" ]] || die "PS4_CONTENT_ID is empty"

NEED_BUILD=0
if [[ -z "$EBOOT_INPUT" && -z "$ELF_INPUT" ]]; then
    NEED_BUILD=1
fi
NEED_ELF_CHECK=0
if [[ "$NEED_BUILD" == 1 || -n "$ELF_INPUT" ]]; then
    NEED_ELF_CHECK=1
fi

CMAKE_BIN=""
CLANG_BIN=""
CXX_BIN=""
LD_BIN=""
AR_BIN=""
RANLIB_BIN=""
READELF_BIN=""
GENERATOR_LABEL="n/a"
if [[ "$NEED_ELF_CHECK" == 1 ]]; then
    READELF_BIN="$(choose_tool "${PS4_READELF:-}" readelf)"
fi
if [[ "$NEED_BUILD" == 1 ]]; then
    CLANG_BIN="$(choose_tool "${PS4_CLANG:-}" clang-18 clang)"
    CXX_BIN="$(choose_tool "${PS4_CXX:-}" clang++-18 clang++)"
    LD_BIN="$(choose_tool "${PS4_LD:-}" ld.lld-18 ld.lld)"
    AR_BIN="$(choose_tool "${PS4_AR:-}" llvm-ar-18 llvm-ar ar)"
    RANLIB_BIN="$(choose_tool "${PS4_RANLIB:-}" llvm-ranlib-18 llvm-ranlib ranlib)"
    CMAKE_BIN="$(choose_tool "${CMAKE:-}" cmake)"
fi

rm -rf "$BUILD_ROOT" "$OUT_DIR"
PACKAGE_WORK="$BUILD_ROOT/package-work"
mkdir -p "$OUT_DIR" "$PACKAGE_WORK"

TOOLCHAIN_NATIVE="$(native "$TOOLCHAIN")"
REPO_NATIVE="$(native "$REPO_ROOT")"
export OO_PS4_TOOLCHAIN="$TOOLCHAIN_NATIVE"
export DOTNET_ROLL_FORWARD="${DOTNET_ROLL_FORWARD:-Major}"
export DOTNET_SYSTEM_GLOBALIZATION_INVARIANT="${DOTNET_SYSTEM_GLOBALIZATION_INVARIANT:-1}"

COMPAT_LIBDIR="${PS4_COMPAT_LIBDIR:-}"
if [[ -z "$COMPAT_LIBDIR" && "$PLATFORM" == linux ]]; then
    default_compat=/opt/pacbrew/ps4/libssl1.1/usr/lib/x86_64-linux-gnu
    if [[ -f "$default_compat/libssl.so.1.1" && -f "$default_compat/libcrypto.so.1.1" ]]; then
        COMPAT_LIBDIR="$default_compat"
    fi
fi
if [[ -n "$COMPAT_LIBDIR" ]]; then
    [[ -f "$COMPAT_LIBDIR/libssl.so.1.1" && -f "$COMPAT_LIBDIR/libcrypto.so.1.1" ]] \
        || die "PS4_COMPAT_LIBDIR=$COMPAT_LIBDIR must contain libssl.so.1.1 and libcrypto.so.1.1"
    log "PkgTool.Core libssl1.1 compat dir: $COMPAT_LIBDIR"
fi

magic_of() { od -An -tx1 -N4 "$1" | tr -d ' \n'; }

log "host: $(uname -srm) (+$PLATFORM, tools bin/$CDIR)"
log "OpenOrbis: $TOOLCHAIN"
log "mode: $MODE dry_run=$DRY_RUN"
log "output: $OUT_DIR"
log "scratch: $BUILD_ROOT"

# ---------------------------------------------------------------------------
# 1. Obtain app ELF and/or fSELF eboot.bin
# ---------------------------------------------------------------------------
APP_ELF="$OUT_DIR/drunken_goddess.elf"
APP_EBOOT="$OUT_DIR/drunken_goddess.eboot.bin"
HAVE_EBOOT=0
HAVE_ELF=0
EBOOT_ORIGIN="provided-eboot"

if [[ -n "$EBOOT_INPUT" ]]; then
    cp "$EBOOT_INPUT" "$APP_EBOOT"
    HAVE_EBOOT=1
    eboot_magic="$(magic_of "$APP_EBOOT")"
    [[ "$eboot_magic" == "4f153d1d" ]] \
        || die "$EBOOT_INPUT is not a PS4 fSELF eboot.bin (magic $eboot_magic, expected 4f153d1d)"
    log "using supplied fSELF eboot.bin: $EBOOT_INPUT"
fi

GNM_CMAKE_ARGS=()
GNM_LOCAL_BUILD=0
SHADER_STAGE_DIR=""
if [[ -n "$SHADER_DIR_INPUT" ]]; then
    SHADER_STAGE_DIR="$SHADER_DIR_INPUT"
fi
if [[ -n "$ELF_INPUT" ]]; then
    cp "$ELF_INPUT" "$APP_ELF"
    HAVE_ELF=1
elif [[ "$NEED_BUILD" == 1 ]]; then
    if [[ "$RENDER_GNM" == ON ]]; then
        log "GNM renderer enabled (DG_RENDER_PS4_GNM=ON): preparing opengnm-psbc, .sb shaders and libopengnm.a"
        prepare_gnm_toolchain
        GNM_LOCAL_BUILD=1
        SHADER_STAGE_DIR="$OUT_DIR/app0/assets/shaders"
    else
        log "GNM renderer disabled (DG_RENDER_PS4_GNM=OFF): using nullptr GCM hook stub"
    fi
    GEN_ARGS=()
    if [[ -n "${PS4_CMAKE_GENERATOR:-}" ]]; then
        GEN_ARGS=(-G "$PS4_CMAKE_GENERATOR")
        GENERATOR_LABEL="$PS4_CMAKE_GENERATOR"
    elif NINJA_BIN="$(pick_tool ninja)"; then
        GEN_ARGS=(-G Ninja "-DCMAKE_MAKE_PROGRAM=$(native "$NINJA_BIN")")
        GENERATOR_LABEL="Ninja"
    elif [[ "$PLATFORM" == windows ]]; then
        GEN_ARGS=(-G "MinGW Makefiles")
        GENERATOR_LABEL="MinGW Makefiles"
    else
        GEN_ARGS=(-G "Unix Makefiles")
        GENERATOR_LABEL="Unix Makefiles"
    fi
    CMAKE_BUILD_DIR="$BUILD_ROOT/cmake-build"
    log "compiler: $CXX_BIN ($("$CXX_BIN" --version | sed -n '1p'))"
    log "linker:   $LD_BIN ($("$LD_BIN" --version | sed -n '1p'))"
    log "CMake:    $("$CMAKE_BIN" --version | sed -n '1p') [generator: $GENERATOR_LABEL]"
    log "configuring PS4 app target '$CMAKE_TARGET' (DG_RENDER_PS4_GNM=$RENDER_GNM)"
    set +e
    "$CMAKE_BIN" -S "$REPO_NATIVE" -B "$(native "$CMAKE_BUILD_DIR")" "${GEN_ARGS[@]}" \
        "-DCMAKE_TOOLCHAIN_FILE=$REPO_NATIVE/cmake/toolchains/ps4.cmake" \
        "-DPS4_TOOLCHAIN=$TOOLCHAIN_NATIVE" \
        "-DCMAKE_BUILD_TYPE=Release" \
        "-DDG_BUILD_TESTS=OFF" \
        "-DDG_RENDER_PS4_GNM=$RENDER_GNM" \
        "${GNM_CMAKE_ARGS[@]}" \
        "-DPS4_CLANG=$(native "$CLANG_BIN")" \
        "-DPS4_CLANGXX=$(native "$CXX_BIN")" \
        "-DPS4_LD=$(native "$LD_BIN")" \
        "-DPS4_AR=$(native "$AR_BIN")" \
        "-DPS4_RANLIB=$(native "$RANLIB_BIN")" \
        2>&1 | tee "$OUT_DIR/cmake-configure.log"
    configure_rc=${PIPESTATUS[0]}
    set -e
    [[ "$configure_rc" -eq 0 ]] || die "CMake configure failed (log: $OUT_DIR/cmake-configure.log)"
    log "building target $CMAKE_TARGET ($JOBS jobs)"
    set +e
    "$CMAKE_BIN" --build "$(native "$CMAKE_BUILD_DIR")" --target "$CMAKE_TARGET" --parallel "$JOBS" \
        2>&1 | tee "$OUT_DIR/cmake-build.log"
    build_rc=${PIPESTATUS[0]}
    set -e
    [[ "$build_rc" -eq 0 ]] || die "CMake build failed (log: $OUT_DIR/cmake-build.log)"
    built_bin="$CMAKE_BUILD_DIR/bin/$CMAKE_TARGET"
    [[ -s "$built_bin" ]] || die "expected CMake output missing or empty: $built_bin"
    cp "$built_bin" "$APP_ELF"
    HAVE_ELF=1
fi

if [[ "$HAVE_ELF" == 1 ]]; then
    elf_magic="$(magic_of "$APP_ELF")"
    [[ "$elf_magic" == "7f454c46" ]] || die "$APP_ELF does not have ELF magic (7f454c46)"
    "$READELF_BIN" -h "$(native "$APP_ELF")" > "$OUT_DIR/drunken_goddess.readelf-header.txt" \
        || die "readelf failed to parse $APP_ELF"
    grep -q 'ELF64' "$OUT_DIR/drunken_goddess.readelf-header.txt" || die "$APP_ELF is not an ELF64 file"
    grep -q 'X86-64' "$OUT_DIR/drunken_goddess.readelf-header.txt" || die "$APP_ELF is not x86-64"
    grep -q 'DYN' "$OUT_DIR/drunken_goddess.readelf-header.txt" || die "$APP_ELF is not a PIE/DYN executable"
fi

CREATE_FSELF="$TOOLCHAIN/bin/$CDIR/create-fself$EXE"
if [[ "$DRY_RUN" == 0 && "$HAVE_EBOOT" == 0 ]]; then
    [[ "$HAVE_ELF" == 1 ]] || die "no ELF available to create eboot.bin"
    log "running create-fself -> oelf + eboot.bin"
    set +e
    "$CREATE_FSELF" \
        "-in=$(native "$APP_ELF")" \
        "-out=$(native "$OUT_DIR/drunken_goddess.oelf")" \
        "-eboot=$(native "$APP_EBOOT")" \
        --paid 0x3800000000000011 > "$OUT_DIR/create-fself.log" 2>&1
    fself_rc=$?
    set -e
    if [[ "$fself_rc" -ne 0 ]]; then
        cat "$OUT_DIR/create-fself.log" >&2 || true
        die "create-fself failed with exit code $fself_rc"
    fi
    [[ -s "$OUT_DIR/drunken_goddess.oelf" ]] || die "create-fself did not produce drunken_goddess.oelf"
    [[ -s "$APP_EBOOT" ]] || die "create-fself did not produce drunken_goddess.eboot.bin"
    [[ "$(magic_of "$OUT_DIR/drunken_goddess.oelf")" == "7f454c46" ]] \
        || die "drunken_goddess.oelf does not have ELF magic (7f454c46)"
    [[ "$(magic_of "$APP_EBOOT")" == "4f153d1d" ]] \
        || die "drunken_goddess.eboot.bin does not have PS4 fSELF magic (4f153d1d)"
    "$TOOLCHAIN/bin/$CDIR/readoelf$EXE" -h "$(native "$OUT_DIR/drunken_goddess.oelf")" \
        > "$OUT_DIR/drunken_goddess.oelf-header.txt" \
        || die "readoelf failed to parse $OUT_DIR/drunken_goddess.oelf"
    grep -q 'SCE Executable' "$OUT_DIR/drunken_goddess.oelf-header.txt" \
        || die "oelf header does not report an SCE Executable type"
    grep -q 'EM_X86_64' "$OUT_DIR/drunken_goddess.oelf-header.txt" \
        || die "oelf header does not report EM_X86_64"
    HAVE_EBOOT=1
    EBOOT_ORIGIN="created-from-elf"
fi

# ---------------------------------------------------------------------------
# 2. Run the full packaging/validation Python script
# ---------------------------------------------------------------------------
PKG_ARGS=(
    --mode "$MODE"
    --out "$(native "$OUT_DIR")"
    --work-dir "$(native "$PACKAGE_WORK")"
    --toolchain "$TOOLCHAIN_NATIVE"
    --title-id "$TITLE_ID"
    --content-id "$CONTENT_ID"
    --title "$TITLE"
    --version "$VERSION"
)
if [[ "$HAVE_ELF" == 1 ]]; then
    PKG_ARGS+=(--elf "$(native "$APP_ELF")")
fi
if [[ "$HAVE_EBOOT" == 1 ]]; then
    PKG_ARGS+=(--eboot "$(native "$APP_EBOOT")" --fself-origin "$EBOOT_ORIGIN")
fi
if [[ "$MODE" == full ]]; then
    PKG_ARGS+=(--bundle-dir "$(native "$BUNDLE_DIR")")
fi
if [[ -n "$SHADER_STAGE_DIR" ]]; then
    PKG_ARGS+=(--shader-dir "$(native "$SHADER_STAGE_DIR")")
fi
if [[ "$DRY_RUN" == 1 ]]; then
    # With only an ELF input package_full.py records the planned create-fself step.
    PKG_ARGS+=(--dry-run)
fi
if [[ -n "${PS4_REFERENCE_DIR:-}" ]]; then
    PKG_ARGS+=(--reference-dir "$PS4_REFERENCE_DIR")
fi
if [[ "${PS4_ALLOW_NONREFERENCE_BUNDLE:-0}" == 1 ]]; then
    PKG_ARGS+=(--allow-nonreference-bundle)
fi
if [[ "${PS4_PACKAGE_KEEP_EXTRACT:-0}" == 1 ]]; then
    PKG_ARGS+=(--keep-extract)
fi
if [[ "${PS4_PACKAGE_NO_HARDLINK:-0}" == 1 ]]; then
    PKG_ARGS+=(--no-hardlink)
fi

log "script: scripts/ps4/package_full.py"
set +e
if [[ -n "$COMPAT_LIBDIR" ]]; then
    LD_LIBRARY_PATH="$COMPAT_LIBDIR${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}" \
        "$PYTHON_BIN" "$(native "$REPO_ROOT/scripts/ps4/package_full.py")" "${PKG_ARGS[@]}" \
        2>&1 | tee "$OUT_DIR/package-full.log"
    package_rc=${PIPESTATUS[0]}
else
    "$PYTHON_BIN" "$(native "$REPO_ROOT/scripts/ps4/package_full.py")" "${PKG_ARGS[@]}" \
        2>&1 | tee "$OUT_DIR/package-full.log"
    package_rc=${PIPESTATUS[0]}
fi
set -e

PKG_NAME="$CONTENT_ID.pkg"
packaging_status="ok"
if [[ "$package_rc" -ne 0 ]]; then
    packaging_status="failed(exit=$package_rc)"
elif [[ "$DRY_RUN" == 1 ]]; then
    if [[ ! -s "$OUT_DIR/package-report.json" ]]; then
        packaging_status="failed(missing-report)"
    else
        packaging_status="dry-run-ok"
    fi
elif [[ ! -s "$OUT_DIR/package-report.json" ]]; then
    packaging_status="failed(missing-report)"
elif [[ ! -s "$OUT_DIR/$PKG_NAME" ]]; then
    packaging_status="failed(missing-output)"
else
    pkg_magic="$(magic_of "$OUT_DIR/$PKG_NAME")"
    if [[ "$pkg_magic" != "7f434e54" ]]; then
        packaging_status="failed(bad-pkg-magic=$pkg_magic)"
    fi
fi

size_of() {
    if [[ -f "$1" ]]; then
        wc -c < "$1" | tr -d ' \r\n'
    else
        printf '0'
    fi
}

sha256_of() {
    if [[ -f "$1" ]]; then
        # Read from stdin so GNU coreutils never prefixes the digest with an
        # escaping backslash when the path contains Windows backslashes.
        sha256sum < "$1" | awk '{print $1}'
    else
        printf 'none'
    fi
}

# ---------------------------------------------------------------------------
# 3. build-info.txt + SHA256SUMS.txt
# ---------------------------------------------------------------------------
compiler_line="unused"
linker_line="unused"
cmake_line="unused"
if [[ -n "$CXX_BIN" ]]; then
    compiler_line="$("$CXX_BIN" --version | sed -n '1p')"
    linker_line="$("$LD_BIN" --version | sed -n '1p')"
    cmake_line="$("$CMAKE_BIN" --version | sed -n '1p')"
fi
{
    if [[ -f "$TOOLCHAIN/.dgps4-openorbis-ci" ]]; then
        awk '{print}' "$TOOLCHAIN/.dgps4-openorbis-ci"
    else
        printf 'openorbis_version=%s\n' "${OPENORBIS_VERSION:-unknown}"
        printf 'openorbis_sha256=%s\n' "${OPENORBIS_SHA256:-unknown}"
    fi
    printf 'toolchain_root=%s\n' "$TOOLCHAIN"
    printf 'host=%s\n' "$(uname -srm)"
    printf 'platform_tools=%s\n' "$CDIR"
    printf 'python=%s\n' "$("$PYTHON_BIN" --version 2>&1 | sed -n '1p')"
    printf 'compiler=%s\n' "$compiler_line"
    printf 'linker=%s\n' "$linker_line"
    printf 'cmake=%s\n' "$cmake_line"
    printf 'cmake_generator=%s\n' "$GENERATOR_LABEL"
    printf 'cmake_target=%s\n' "$CMAKE_TARGET"
    printf 'render_ps4_gnm=%s\n' "$RENDER_GNM"
    if [[ "$GNM_LOCAL_BUILD" == 1 ]]; then
        printf 'gnm_backend=opengnm\n'
        printf 'psbc_bytes=%s\n' "$(size_of "$GNM_PSBC_BIN")"
        printf 'psbc_sha256=%s\n' "$(sha256_of "$GNM_PSBC_BIN")"
        printf 'libopengnm_bytes=%s\n' "$(size_of "$GNM_LIBOPENGNM")"
        printf 'libopengnm_sha256=%s\n' "$(sha256_of "$GNM_LIBOPENGNM")"
        printf 'shader_manifest_sha256=%s\n' "$(sha256_of "$OUT_DIR/shader-manifest.json")"
    fi
    if [[ "$RENDER_GNM" == ON && -n "$SHADER_STAGE_DIR" ]]; then
        printf 'shader_sb_count=%s\n' "$(find "$SHADER_STAGE_DIR" -maxdepth 1 -name '*.sb' -type f | wc -l | tr -d ' \r\n')"
        printf 'shaders_console_path=/app0/assets/shaders\n'
    fi
    printf 'package_mode=%s\n' "$MODE"
    printf 'package_dry_run=%s\n' "$DRY_RUN"
    printf 'content_id=%s\n' "$CONTENT_ID"
    printf 'title_id=%s\n' "$TITLE_ID"
    printf 'title=%s\n' "$TITLE"
    printf 'version=%s\n' "$VERSION"
    printf 'bundle_dir=%s\n' "${BUNDLE_DIR:-generated-fixture}"
    printf 'pkgtool_compat_libdir=%s\n' "${COMPAT_LIBDIR:-none}"
    printf 'dotnet_roll_forward=%s\n' "$DOTNET_ROLL_FORWARD"
    printf 'dotnet_globalization_invariant=%s\n' "$DOTNET_SYSTEM_GLOBALIZATION_INVARIANT"
    printf 'elf_bytes=%s\n' "$(size_of "$APP_ELF")"
    printf 'elf_sha256=%s\n' "$(sha256_of "$APP_ELF")"
    printf 'eboot_bytes=%s\n' "$(size_of "$APP_EBOOT")"
    printf 'eboot_sha256=%s\n' "$(sha256_of "$APP_EBOOT")"
    printf 'oelf_bytes=%s\n' "$(size_of "$OUT_DIR/drunken_goddess.oelf")"
    printf 'oelf_sha256=%s\n' "$(sha256_of "$OUT_DIR/drunken_goddess.oelf")"
    printf 'pkg_name=%s\n' "$PKG_NAME"
    printf 'pkg_bytes=%s\n' "$(size_of "$OUT_DIR/$PKG_NAME")"
    printf 'pkg_sha256=%s\n' "$(sha256_of "$OUT_DIR/$PKG_NAME")"
    printf 'packaging=%s\n' "$packaging_status"
    if [[ -f "$OUT_DIR/package-report.json" ]]; then
        "$PYTHON_BIN" - "$(native "$OUT_DIR/package-report.json")" <<'PY'
import json
import sys

report = json.load(open(sys.argv[1], encoding="utf-8"))
bundle = report["bundle"]
counts = bundle["counts"]
totals = bundle["totals"]
app = report["app"]
package = report.get("package") or {}
pv = package.get("pkg_validate") or {}
pl = package.get("pkg_listentries") or {}
extract = (report.get("validation") or {}).get("pkg_extract") or {}


def emit(key, value):
    if isinstance(value, bool):
        value = "true" if value else "false"
    elif value is None:
        value = "n/a"
    print(f"{key}={value}")


emit("report_status", report.get("status"))
emit("bundle_build_id", bundle["manifest"].get("build_id"))
emit("bundle_manifest_sha256", bundle["manifest"].get("sha256"))
emit("bundle_packs", counts.get("packs"))
emit("bundle_entries", counts.get("entries"))
emit("bundle_loose_entries", counts.get("loose_entries"))
emit("bundle_loose_hashes_verified", counts.get("loose_hashes_verified"))
emit("bundle_pack_bytes", totals.get("pack_bytes"))
emit("bundle_loose_bytes", totals.get("loose_bytes"))
emit("bundle_total_bytes", totals.get("total_bytes"))
emit("bundle_budget_bytes", totals.get("budget_bytes"))
emit("bundle_budget_headroom", totals.get("budget_headroom"))
emit("bundle_budget_compliant", totals.get("budget_compliant"))
emit("bundle_reference_verified", bundle["reference"].get("reference_verified"))
emit("bundle_manifest_validator", (bundle.get("validator") or {}).get("line"))
emit("app_fself", app.get("fself"))
emit("app_eboot_sha256", (app.get("eboot") or {}).get("sha256"))
emit("pkg_report_sha256", package.get("sha256"))
emit("pkg_magic", package.get("magic"))
emit("pkg_validate_ok_checks", pv.get("ok_checks"))
emit("pkg_validate_fail_checks", pv.get("fail_checks"))
emit("pkg_listentries_entries", pl.get("entries"))
emit("pkg_extract_checked_files", extract.get("checked_files"))
emit("pkg_extract_matched_files", extract.get("matched_files"))
PY
    fi
} > "$OUT_DIR/build-info.txt"

checksum_files=()
while IFS= read -r name; do
    checksum_files+=("$name")
done < <(cd "$OUT_DIR" && find . -type f ! -name 'SHA256SUMS.txt' ! -name '.*' -printf '%P\n' | LC_ALL=C sort)
if [[ ${#checksum_files[@]} -gt 0 ]]; then
    (
        cd "$OUT_DIR"
        sha256sum "${checksum_files[@]}" > SHA256SUMS.txt
    )
fi

log "artifacts in $OUT_DIR:"
ls -l "$OUT_DIR"
log "SHA256SUMS:"
cat "$OUT_DIR/SHA256SUMS.txt"

if [[ "$packaging_status" != "ok" && "$packaging_status" != "dry-run-ok" ]]; then
    die "full package build failed: $packaging_status (see $OUT_DIR/package-full.log); artifacts and logs were still written to $OUT_DIR"
fi
if [[ "$packaging_status" == "dry-run-ok" ]]; then
    log "dry-run validation complete (mode=$MODE; no staging/PKG/extract created)"
else
    log "full package complete (mode=$MODE, 28 pkg_validate checks OK, extract hashes verified, checksums written)"
fi
