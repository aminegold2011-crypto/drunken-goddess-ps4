#!/usr/bin/env bash
# Build the full PS4 Drunken Goddess package (app ELF/eboot + x12 asset bundle)
# into an unsigned fake PKG and verify every staging/extraction layer.
#
# Pipeline (task s14; see docs/ps4/packaging.md section 8):
#   1. Obtain the app binary: prebuilt PS4_EBOOT, prebuilt PS4_ELF, or build
#      the CMake target (default drunken_goddess) with the verified OpenOrbis
#      v0.5.4 headers/libs/link.x and host LLVM clang/clang++/ld.lld. When
#      building the ELF the pinned OpenH264 v2.6.0 Orbis subset is compiled/
#      linked with DG_VIDEO_ENABLE_OPENH264=ON, and the pinned FDK-AAC v2.0.3
#      Orbis subset is built/linked with DG_VIDEO_ENABLE_AAC=ON; any ELF is
#      checked for the real video + audio decode backend closure markers/symbols
#      (fix05; never a decode stub).
#   2. Convert ELF -> fSELF eboot.bin + oelf with create-fself (unless a
#      prebuilt PS4_EBOOT was supplied or PS4_PACKAGE_DRY_RUN=1).
#   3. Run scripts/ps4/package_full.py:
#        - fixture mode: generate a tiny synthetic x12 bundle from committed
#          fixtures via scripts/ps4/ci/make_fixture_bundle.py;
#        - full mode: use --bundle-dir (validated with
#          tools/ps4/validate_asset_manifest.py --verify-payloads, lock/index
#          consistency, 2.5 GiB budget and x12 reference hashes).
#      The script stages eboot/sce_sys/sce_module/assets, runs build_pkg.py
#      (sfo -> create-gp4 -> pkg_build -> pkg_validate 28/28 [OK]), verifies
#      the fake PKG magic, extracts it with pkg_extract and compares every
#      inner-PFS staged file by size + SHA-256, then writes package-report.json.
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
#   PS4_REPO_COMMIT                    override repo commit recorded in reproduce.sh
#   PS4_BUNDLE_DIR                     x12 bundle dir (required for full mode)
#   PS4_ELF                            optional prebuilt app ELF
#   PS4_EBOOT                          optional prebuilt fSELF eboot.bin
#   PS4_PACKAGE_DRY_RUN                1 = validate/plan only (no PKG/extract)
#   PS4_CMAKE_TARGET                   CMake target to build (default drunken_goddess)
#   PS4_RENDER_PS4_GNM                 DG_RENDER_PS4_GNM value (default OFF)
#   OPENH264_SRC                       pinned OpenH264 v2.6.0 source tree
#                                      (run fetch-openh264-ci.sh; required
#                                      when building the app ELF)
#   OPENH264_ORBIS_LIBRARY             optional prebuilt Orbis libdg_openh264.a
#                                      (otherwise built via build_openh264.py)
#   AAC_SRC                            pinned FDK-AAC v2.0.3 source tree
#                                      (run fetch-aac-ci.sh; required when
#                                      building the app ELF)
#   AAC_ORBIS_LIBRARY                  optional prebuilt Orbis libdg_aac.a
#                                      (otherwise built via build_aac.py)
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
#   PS4_SPLIT_RELEASE                  1 = run scripts/ps4/release_split.py split after
#                                      packaging and verify the <2 GiB release parts
#                                      (default 0)
#   PS4_SPLIT_CHUNK_BYTES              max bytes per split part (default 1992294400
#                                      = 1,900 MiB; must be < 2 GiB)
#   PS4_SHADER_DIR                     optional host dir of compiled GNM *.sb shaders
#                                      staged at assets/shaders/<name>
#   PS4_PREPARED_MOVIES_MANIFEST       optional host path of prepared_movies_manifest.json
#                                      staged at assets/prepared_movies_manifest.json
#   PS4_EXTRA_FILES                    optional newline-separated HOST<TAB>STAGE_REL
#                                      entries staged via --extra-file (assets/ or movies/)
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
RENDER_GNM="${PS4_RENDER_PS4_GNM:-OFF}"
OPENH264_SRC="${OPENH264_SRC:-}"
OPENH264_ORBIS_LIBRARY="${OPENH264_ORBIS_LIBRARY:-}"
LIBOPENH264=""
AAC_SRC="${AAC_SRC:-}"
AAC_ORBIS_LIBRARY="${AAC_ORBIS_LIBRARY:-}"
LIBAAC=""
VIDEO_CLOSURE_STATUS="not-checked"
AAC_CLOSURE_STATUS="not-checked"
SPLIT_RELEASE="${PS4_SPLIT_RELEASE:-0}"
SPLIT_CHUNK_BYTES="${PS4_SPLIT_CHUNK_BYTES:-1992294400}"
SHADER_DIR="${PS4_SHADER_DIR:-}"
PREPARED_MANIFEST="${PS4_PREPARED_MOVIES_MANIFEST:-}"
EXTRA_FILES="${PS4_EXTRA_FILES:-}"
EXTRA_FILE_LIST="${PS4_EXTRA_FILE_LIST:-}"
REFERENCE_DIR="${PS4_REFERENCE_DIR:-}"
if [[ -n "$REFERENCE_DIR" && ! -d "$REFERENCE_DIR" && -d "$REPO_ROOT/$REFERENCE_DIR" ]]; then
    # Allow relative CI inputs such as analysis/bundle_v2 regardless of cwd.
    REFERENCE_DIR="$REPO_ROOT/$REFERENCE_DIR"
fi

case "$MODE" in
    fixture | full) ;;
    *) die "PS4_PACKAGE_MODE must be 'fixture' or 'full' (got '$MODE')" ;;
esac
case "$DRY_RUN" in
    0 | 1) ;;
    *) die "PS4_PACKAGE_DRY_RUN must be 0 or 1 (got '$DRY_RUN')" ;;
esac
case "$SPLIT_RELEASE" in
    0 | 1) ;;
    *) die "PS4_SPLIT_RELEASE must be 0 or 1 (got '$SPLIT_RELEASE')" ;;
esac
[[ "$SPLIT_CHUNK_BYTES" =~ ^[0-9]+$ ]] || die "PS4_SPLIT_CHUNK_BYTES must be a positive integer (got '$SPLIT_CHUNK_BYTES')"
if [[ -n "$SHADER_DIR" && ! -d "$SHADER_DIR" ]]; then
    die "PS4_SHADER_DIR='$SHADER_DIR' is not a directory"
fi
if [[ -n "$PREPARED_MANIFEST" && ! -f "$PREPARED_MANIFEST" ]]; then
    die "PS4_PREPARED_MOVIES_MANIFEST='$PREPARED_MANIFEST' not found"
fi
EXTRA_HOSTS=()
EXTRA_STAGES=()
if [[ -n "$EXTRA_FILES" ]]; then
    while IFS=$'\t' read -r extra_host extra_stage; do
        [[ -z "$extra_host" && -z "$extra_stage" ]] && continue
        [[ -n "$extra_host" && -n "$extra_stage" ]] \
            || die "PS4_EXTRA_FILES entries must be 'HOST<TAB>STAGE_REL' (got '$extra_host' / '$extra_stage')"
        [[ -f "$extra_host" ]] || die "PS4_EXTRA_FILES host file not found: $extra_host"
        EXTRA_HOSTS+=("$extra_host")
        EXTRA_STAGES+=("$extra_stage")
    done <<< "$EXTRA_FILES"
fi
if [[ -n "$EXTRA_FILE_LIST" && ! -f "$EXTRA_FILE_LIST" ]]; then
    die "PS4_EXTRA_FILE_LIST='$EXTRA_FILE_LIST' not found"
fi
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

run_logged() {
    local logfile="$1"
    shift
    set +e
    "$@" 2>&1 | tee "$logfile"
    local rc=${PIPESTATUS[0]}
    set -e
    return "$rc"
}

PYTHON_BIN="$(choose_tool "${PYTHON:-}" python3 python)"
pick_tool sha256sum >/dev/null || die "required host tool not found on PATH: sha256sum"
pick_tool od >/dev/null || die "required host tool not found on PATH: od"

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

if [[ -n "$ELF_INPUT" ]]; then
    cp "$ELF_INPUT" "$APP_ELF"
    HAVE_ELF=1
elif [[ "$NEED_BUILD" == 1 ]]; then
    # fix05 production video closure: build/locate the pinned OpenH264 v2.6.0
    # Orbis software decoder before configuring CMake.
    OPENH264_PS4="$BUILD_ROOT/openh264-orbis"
    LIBOPENH264="$OUT_DIR/libdg_openh264_orbis.a"
    if [[ -z "$OPENH264_SRC" || ! -d "$OPENH264_SRC" ]]; then
        die "OPENH264_SRC must point to the pinned OpenH264 v2.6.0 source tree (run scripts/ps4/ci/fetch-openh264-ci.sh or pass OPENH264_SRC)"
    fi
    if [[ ! -f "$OPENH264_SRC/codec/api/wels/codec_api.h" ]]; then
        die "OPENH264_SRC=$OPENH264_SRC does not look like an OpenH264 checkout (missing codec/api/wels/codec_api.h)"
    fi
    if [[ -n "$OPENH264_ORBIS_LIBRARY" ]]; then
        [[ -s "$OPENH264_ORBIS_LIBRARY" ]] || die "OPENH264_ORBIS_LIBRARY does not exist or is empty: $OPENH264_ORBIS_LIBRARY"
        cp "$OPENH264_ORBIS_LIBRARY" "$LIBOPENH264"
        log "using prebuilt OpenH264 Orbis archive: $OPENH264_ORBIS_LIBRARY"
    else
        log "building OpenH264 v2.6.0 Orbis subset libdg_openh264.a (scripts/ps4/ci/build_openh264.py)"
        if ! run_logged "$OUT_DIR/openh264-orbis-build.log" \
            "$PYTHON_BIN" "$REPO_ROOT/scripts/ps4/ci/build_openh264.py" \
            --variant orbis \
            --src "$(native "$OPENH264_SRC")" \
            --out-dir "$(native "$OPENH264_PS4")" \
            --toolchain "$TOOLCHAIN_NATIVE" \
            --cxx "$(native "$CXX_BIN")" \
            --ar "$(native "$AR_BIN")" \
            --jobs "$JOBS"; then
            die "OpenH264 Orbis library build failed (log: $OUT_DIR/openh264-orbis-build.log)"
        fi
        cp "$OPENH264_PS4/libdg_openh264.a" "$LIBOPENH264"
        cp "$OPENH264_PS4/openh264-orbis-build-info.txt" "$OUT_DIR/openh264-orbis-build-info.txt"
    fi
    [[ -s "$LIBOPENH264" ]] || die "OpenH264 Orbis archive missing: $LIBOPENH264"
    log "OpenH264 Orbis archive ready: $LIBOPENH264 ($(sha256sum "$LIBOPENH264" | awk '{print $1}'))"
    # fix05 production movie audio closure: build/locate the pinned FDK-AAC
    # v2.0.3 Orbis AAC-LC decoder before configuring CMake.
    AAC_PS4="$BUILD_ROOT/aac-orbis"
    LIBAAC="$OUT_DIR/libdg_aac_orbis.a"
    if [[ -z "$AAC_SRC" || ! -d "$AAC_SRC" ]]; then
        die "AAC_SRC must point to the pinned FDK-AAC v2.0.3 source tree (run scripts/ps4/ci/fetch-aac-ci.sh or pass AAC_SRC)"
    fi
    if [[ ! -f "$AAC_SRC/libAACdec/include/aacdecoder_lib.h" ]]; then
        die "AAC_SRC=$AAC_SRC does not look like an FDK-AAC v2.0.3 checkout (missing libAACdec/include/aacdecoder_lib.h)"
    fi
    if [[ -n "$AAC_ORBIS_LIBRARY" ]]; then
        [[ -s "$AAC_ORBIS_LIBRARY" ]] || die "AAC_ORBIS_LIBRARY does not exist or is empty: $AAC_ORBIS_LIBRARY"
        cp "$AAC_ORBIS_LIBRARY" "$LIBAAC"
        log "using prebuilt FDK-AAC Orbis archive: $AAC_ORBIS_LIBRARY"
    else
        log "building FDK-AAC v2.0.3 Orbis subset libdg_aac.a (scripts/ps4/ci/build_aac.py)"
        if ! run_logged "$OUT_DIR/aac-orbis-build.log" \
            "$PYTHON_BIN" "$REPO_ROOT/scripts/ps4/ci/build_aac.py" \
            --variant orbis \
            --src "$(native "$AAC_SRC")" \
            --out-dir "$(native "$AAC_PS4")" \
            --toolchain "$TOOLCHAIN_NATIVE" \
            --cxx "$(native "$CXX_BIN")" \
            --ar "$(native "$AR_BIN")" \
            --jobs "$JOBS"; then
            die "FDK-AAC Orbis library build failed (log: $OUT_DIR/aac-orbis-build.log)"
        fi
        cp "$AAC_PS4/libdg_aac.a" "$LIBAAC"
        cp "$AAC_PS4/aac-orbis-build-info.txt" "$OUT_DIR/aac-orbis-build-info.txt"
    fi
    [[ -s "$LIBAAC" ]] || die "FDK-AAC Orbis archive missing: $LIBAAC"
    log "FDK-AAC Orbis archive ready: $LIBAAC ($(sha256sum "$LIBAAC" | awk '{print $1}'))"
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
        "-DDG_VIDEO_ENABLE_OPENH264=ON" \
        "-DDG_OPENH264_INCLUDE_DIR=$(native "$OPENH264_SRC/codec/api/wels")" \
        "-DDG_OPENH264_LIBRARY=$(native "$LIBOPENH264")" \
        "-DDG_VIDEO_ENABLE_AAC=ON" \
        "-DDG_AAC_INCLUDE_DIR=$(native "$AAC_SRC")" \
        "-DDG_AAC_LIBRARY=$(native "$LIBAAC")" \
        "-DPS4_EXTRA_LINK_LIBRARIES=--undefined=aacDecoder_Open;--undefined=_ZN2dg5video10AacDecoderC1Ev" \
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
    # fix05: never package an ELF whose video decoder is the return-false stub.
    # Built or supplied ELFs must carry the real OpenH264 decode backend.
    grep -aq 'ps4-openh264-software-decode' "$APP_ELF" \
        || die "$APP_ELF is missing the ps4-openh264-software-decode backend marker (real OpenH264 decode hook was not linked)"
    if ! "$READELF_BIN" -sW "$(native "$APP_ELF")" | tr -d '\r' \
        | awk '$7 != "UND" && $8 ~ /createPs4OpenH264DecodeHook/ { found = 1 }
               END { exit found ? 0 : 1 }'; then
        die "$APP_ELF does not define createPs4OpenH264DecodeHook (OpenH264 decode hook object not linked)"
    fi
    if ! "$READELF_BIN" -sW "$(native "$APP_ELF")" | tr -d '\r' \
        | awk '$7 != "UND" && $8 == "WelsCreateDecoder" { found = 1 }
               END { exit found ? 0 : 1 }'; then
        die "$APP_ELF does not define WelsCreateDecoder (libdg_openh264 was not linked)"
    fi
    grep -aq 'OpenH264 WelsCreateDecoder failed rc=' "$APP_ELF" \
        || die "$APP_ELF is missing the real OpenH264 decode hook error path"
    {
        printf 'video_decoder_backend=ps4-openh264-software-decode\n'
        printf 'backend_marker_string=present\n'
        printf 'symbol_createPs4OpenH264DecodeHook=defined\n'
        printf 'symbol_WelsCreateDecoder=defined\n'
        printf 'decode_hook_error_path=present\n'
        if [[ -n "$LIBOPENH264" && -s "$LIBOPENH264" ]]; then
            printf 'libdg_openh264_orbis_bytes=%s\n' "$(wc -c < "$LIBOPENH264" | tr -d ' \r\n')"
            printf 'libdg_openh264_orbis_sha256=%s\n' "$(sha256sum "$LIBOPENH264" | awk '{print $1}')"
        fi
        printf 'elf_bytes=%s\n' "$(wc -c < "$APP_ELF" | tr -d ' \r\n')"
        printf 'elf_sha256=%s\n' "$(sha256sum "$APP_ELF" | awk '{print $1}')"
    } > "$OUT_DIR/video-closure.txt"
    VIDEO_CLOSURE_STATUS="ps4-openh264-software-decode"
    # fix05: never package an ELF without the real FDK-AAC-LC movie audio
    # decoder (the DG_VIDEO_ENABLE_AAC=OFF fail-closed stub has no FDK
    # aacDecoder_* symbols and carries the stub diagnostic string).
    for aac_sym in aacDecoder_Open aacDecoder_ConfigRaw aacDecoder_Fill aacDecoder_DecodeFrame aacDecoder_Close; do
        if ! "$READELF_BIN" -sW "$(native "$APP_ELF")" | tr -d '\r' \
            | awk -v sym="$aac_sym" '$7 != "UND" && $8 == sym { found = 1 }
                   END { exit found ? 0 : 1 }'; then
            die "$APP_ELF does not define $aac_sym (libdg_aac was not linked; DG_VIDEO_ENABLE_AAC=ON not active)"
        fi
    done
    if grep -aq 'AAC: decoder is not compiled in this build' "$APP_ELF"; then
        die "$APP_ELF carries the fail-closed AAC decoder stub diagnostic (DG_VIDEO_ENABLE_AAC=OFF)"
    fi
    {
        printf 'audio_decoder_backend=fdk-aac-v2.0.3-orbis\n'
        printf 'symbol_aacDecoder_Open=defined\n'
        printf 'symbol_aacDecoder_ConfigRaw=defined\n'
        printf 'symbol_aacDecoder_Fill=defined\n'
        printf 'symbol_aacDecoder_DecodeFrame=defined\n'
        printf 'symbol_aacDecoder_Close=defined\n'
        printf 'aac_stub_diagnostic=absent\n'
        if [[ -n "$LIBAAC" && -s "$LIBAAC" ]]; then
            printf 'libdg_aac_orbis_bytes=%s\n' "$(wc -c < "$LIBAAC" | tr -d ' \r\n')"
            printf 'libdg_aac_orbis_sha256=%s\n' "$(sha256sum "$LIBAAC" | awk '{print $1}')"
        fi
        printf 'elf_bytes=%s\n' "$(wc -c < "$APP_ELF" | tr -d ' \r\n')"
        printf 'elf_sha256=%s\n' "$(sha256sum "$APP_ELF" | awk '{print $1}')"
    } > "$OUT_DIR/aac-closure.txt"
    AAC_CLOSURE_STATUS="fdk-aac-v2.0.3-orbis"
else
    log "WARNING: only a prebuilt PS4_EBOOT was supplied; OpenH264/AAC decode closure cannot be verified without the ELF"
    VIDEO_CLOSURE_STATUS="not-checked-prebuilt-eboot"
    AAC_CLOSURE_STATUS="not-checked-prebuilt-eboot"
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
if [[ "$DRY_RUN" == 1 ]]; then
    # With only an ELF input package_full.py records the planned create-fself step.
    PKG_ARGS+=(--dry-run)
fi
if [[ -n "$REFERENCE_DIR" ]]; then
    PKG_ARGS+=(--reference-dir "$(native "$REFERENCE_DIR")")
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
if [[ -n "$SHADER_DIR" ]]; then
    PKG_ARGS+=(--shader-dir "$(native "$SHADER_DIR")")
fi
if [[ -n "$PREPARED_MANIFEST" ]]; then
    PKG_ARGS+=(--extra-file "$(native "$PREPARED_MANIFEST")" "assets/prepared_movies_manifest.json")
fi
if [[ ${#EXTRA_HOSTS[@]} -gt 0 ]]; then
    for i in "${!EXTRA_HOSTS[@]}"; do
        PKG_ARGS+=(--extra-file "$(native "${EXTRA_HOSTS[$i]}")" "${EXTRA_STAGES[$i]}")
    done
fi
if [[ -n "$EXTRA_FILE_LIST" ]]; then
    PKG_ARGS+=(--extra-file-list "$(native "$EXTRA_FILE_LIST")")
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
# 3. reproduce.sh + build-info.txt + optional split release + SHA256SUMS.txt
# ---------------------------------------------------------------------------
compiler_line="unused"
linker_line="unused"
cmake_line="unused"
if [[ -n "$CXX_BIN" ]]; then
    compiler_line="$("$CXX_BIN" --version | sed -n '1p')"
    linker_line="$("$LD_BIN" --version | sed -n '1p')"
    cmake_line="$("$CMAKE_BIN" --version | sed -n '1p')"
fi

toolchain_meta_value() {
    local key env_val val
    key="$1"
    env_val="$2"
    if [[ -n "$env_val" ]]; then
        printf '%s\n' "$env_val"
        return 0
    fi
    if [[ -f "$TOOLCHAIN/.dgps4-openorbis-ci" ]]; then
        val="$(awk -F= -v k="$key" '$1 == k {print substr($0, index($0, "=") + 1); exit}' "$TOOLCHAIN/.dgps4-openorbis-ci" 2>/dev/null || true)"
        if [[ -n "$val" ]]; then
            printf '%s\n' "$val"
            return 0
        fi
    fi
    printf 'unknown\n'
}
TOOLCHAIN_VERSION="$(toolchain_meta_value openorbis_version "${OPENORBIS_VERSION:-}")"
TOOLCHAIN_SHA256="$(toolchain_meta_value openorbis_sha256 "${OPENORBIS_SHA256:-}")"

REPO_COMMIT="${PS4_REPO_COMMIT:-$(git -C "$REPO_ROOT" rev-parse HEAD 2>/dev/null || printf 'unknown')}"
REPRO_ARGS=(
    --out "$(native "$OUT_DIR/reproduce.sh")"
    --repo-root "$REPO_ROOT"
    --repo-commit "$REPO_COMMIT"
    --mode "$MODE"
    --dry-run "$DRY_RUN"
    --content-id "$CONTENT_ID"
    --title-id "$TITLE_ID"
    --title "$TITLE"
    --version "$VERSION"
    --toolchain "$TOOLCHAIN_NATIVE"
    --toolchain-version "$TOOLCHAIN_VERSION"
    --toolchain-sha256 "$TOOLCHAIN_SHA256"
    --split-release "$SPLIT_RELEASE"
    --split-chunk-bytes "$SPLIT_CHUNK_BYTES"
    --python "$PYTHON_BIN"
)
if [[ -n "$BUNDLE_DIR" ]]; then
    REPRO_ARGS+=(--bundle-dir "$BUNDLE_DIR")
fi
if [[ "$MODE" == full ]]; then
    REPRO_ARGS+=(--reference-dir "${REFERENCE_DIR:-$REPO_ROOT/analysis/bundle}")
elif [[ -n "$REFERENCE_DIR" ]]; then
    REPRO_ARGS+=(--reference-dir "$REFERENCE_DIR")
fi
if [[ -n "$SHADER_DIR" ]]; then
    REPRO_ARGS+=(--shader-dir "$SHADER_DIR")
fi
if [[ -n "$OPENH264_SRC" ]]; then
    REPRO_ARGS+=(--openh264-src "$OPENH264_SRC")
fi
if [[ -n "$AAC_SRC" ]]; then
    REPRO_ARGS+=(--aac-src "$AAC_SRC")
fi
if [[ -n "$PREPARED_MANIFEST" ]]; then
    REPRO_ARGS+=(--prepared-movies-manifest "$PREPARED_MANIFEST")
fi
if [[ ${#EXTRA_HOSTS[@]} -gt 0 ]]; then
    for i in "${!EXTRA_HOSTS[@]}"; do
        REPRO_ARGS+=(--extra-file "${EXTRA_HOSTS[$i]}" "${EXTRA_STAGES[$i]}")
    done
fi
if [[ -n "$EXTRA_FILE_LIST" ]]; then
    REPRO_ARGS+=(--extra-file-list "$EXTRA_FILE_LIST")
fi
if [[ -s "$OUT_DIR/package-report.json" ]]; then
    REPRO_ARGS+=(--build-report "$(native "$OUT_DIR/package-report.json")")
fi
log "writing reproduce.sh"
"$PYTHON_BIN" "$(native "$REPO_ROOT/scripts/ps4/ci/write_reproduce.py")" "${REPRO_ARGS[@]}"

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
    printf 'video_decoder_backend=%s\n' "$VIDEO_CLOSURE_STATUS"
    printf 'audio_decoder_backend=%s\n' "$AAC_CLOSURE_STATUS"
    if [[ -n "$LIBOPENH264" && -s "$LIBOPENH264" ]]; then
        printf 'libdg_openh264_orbis_bytes=%s\n' "$(size_of "$LIBOPENH264")"
        printf 'libdg_openh264_orbis_sha256=%s\n' "$(sha256_of "$LIBOPENH264")"
    fi
    if [[ -n "$LIBAAC" && -s "$LIBAAC" ]]; then
        printf 'libdg_aac_orbis_bytes=%s\n' "$(size_of "$LIBAAC")"
        printf 'libdg_aac_orbis_sha256=%s\n' "$(sha256_of "$LIBAAC")"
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
    printf 'split_release=%s\n' "$SPLIT_RELEASE"
    printf 'split_chunk_bytes=%s\n' "$SPLIT_CHUNK_BYTES"
    printf 'reproduce_script=reproduce.sh\n'
    printf 'shader_dir=%s\n' "${SHADER_DIR:-none}"
    printf 'prepared_movies_manifest=%s\n' "${PREPARED_MANIFEST:-none}"
    if [[ -n "$PREPARED_MANIFEST" ]]; then
        printf 'prepared_movies_manifest_sha256=%s\n' "$(sha256sum "$PREPARED_MANIFEST" | awk '{print $1}')"
    fi
    if [[ -s "$OUT_DIR/package-report.json" ]]; then
        extra_total="$("$PYTHON_BIN" - "$(native "$OUT_DIR/package-report.json")" <<'PY'
import json
import sys

report = json.load(open(sys.argv[1], encoding="utf-8"))
print((report.get("staging") or {}).get("extra_asset_file_count", 0))
PY
)"
    else
        extra_total="${#EXTRA_HOSTS[@]}"
    fi
    printf 'extra_file_count=%s\n' "$extra_total"
    if [[ -n "$EXTRA_FILE_LIST" ]]; then
        printf 'extra_file_list=%s\n' "$EXTRA_FILE_LIST"
        printf 'extra_file_list_count=%s\n' "$(grep -c . "$EXTRA_FILE_LIST" || true)"
    fi
    if [[ ${#EXTRA_HOSTS[@]} -gt 0 ]]; then
        for i in "${!EXTRA_HOSTS[@]}"; do
            printf 'extra_file_%s=%s -> %s\n' "$((i + 1))" "${EXTRA_HOSTS[$i]}" "${EXTRA_STAGES[$i]}"
        done
    fi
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
staging = report.get("staging") or {}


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
emit("bundle_reference_kind", bundle["reference"].get("reference_kind"))
emit("bundle_reference_label", bundle["reference"].get("reference_label"))
emit("bundle_manifest_validator", (bundle.get("validator") or {}).get("line"))
emit("extra_asset_file_count", staging.get("extra_asset_file_count"))
emit("extra_asset_total_bytes", staging.get("extra_asset_total_bytes"))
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

split_status="skipped"
if [[ "$SPLIT_RELEASE" == 1 ]]; then
    if [[ "$packaging_status" == "ok" ]]; then
        RELEASE_DIR="$OUT_DIR/release"
        log "splitting PKG into <2 GiB parts -> $RELEASE_DIR"
        set +e
        "$PYTHON_BIN" "$(native "$REPO_ROOT/scripts/ps4/release_split.py")" split \
            --pkg "$(native "$OUT_DIR/$PKG_NAME")" \
            --report "$(native "$OUT_DIR/package-report.json")" \
            --build-info "$(native "$OUT_DIR/build-info.txt")" \
            --reproduce "$(native "$OUT_DIR/reproduce.sh")" \
            --chunk-size "$SPLIT_CHUNK_BYTES" \
            --out "$(native "$RELEASE_DIR")" \
            2>&1 | tee "$OUT_DIR/release-split.log"
        split_rc=${PIPESTATUS[0]}
        set -e
        if [[ "$split_rc" -eq 0 ]]; then
            split_status="ok"
        else
            split_status="failed(exit=$split_rc)"
        fi
    else
        log "release split skipped because packaging status is '$packaging_status'"
    fi
fi

checksum_files=()
while IFS= read -r name; do
    checksum_files+=("$name")
done < <(cd "$OUT_DIR" && find . -maxdepth 1 -type f ! -name 'SHA256SUMS.txt' ! -name '.*' -printf '%f\n' | LC_ALL=C sort)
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

if [[ "$split_status" != "skipped" && "$split_status" != "ok" ]]; then
    die "release split failed: $split_status (see $OUT_DIR/release-split.log)"
fi
if [[ "$packaging_status" != "ok" && "$packaging_status" != "dry-run-ok" ]]; then
    die "full package build failed: $packaging_status (see $OUT_DIR/package-full.log); artifacts and logs were still written to $OUT_DIR"
fi
if [[ "$packaging_status" == "dry-run-ok" ]]; then
    log "dry-run validation complete (mode=$MODE; no staging/PKG/extract created)"
else
    if [[ "$SPLIT_RELEASE" == 1 ]]; then
        log "full package complete (mode=$MODE, 28 pkg_validate checks OK, extract hashes verified, split release verified, checksums written)"
    else
        log "full package complete (mode=$MODE, 28 pkg_validate checks OK, extract hashes verified, checksums written)"
    fi
fi
