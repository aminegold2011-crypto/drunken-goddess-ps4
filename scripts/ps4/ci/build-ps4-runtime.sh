#!/usr/bin/env bash
# Build the clean-room Drunken Goddess Reflux PS4 runtime and fake PKG.
#
# Pipeline (matches docs/ps4/packaging.md and cmake/toolchains/ps4.cmake):
#   0. When DG_RENDER_PS4_GNM=ON (default): build opengnm-psbc, compile and
#      validate the seven GNM .sb shaders (clear.frag, dg_2d.vert/frag,
#      tri_static.vert/frag, dg_scene3d.vert/frag) and build OpenGNM's Orbis
#      libopengnm.a (scripts/ps4/ci/gnm_prepare.sh).
#   1. CMake configure/build of target `drunken_goddess` (s12
#      src/ps4_app/ps4_entry.cpp + dg_ps4_app + dg_core + PS4 runtime services)
#      with the verified OpenOrbis v0.5.4 headers/libs/link.x and host LLVM
#      clang/clang++/ld.lld -> $BUILD_ROOT/cmake-build/bin/drunken_goddess.
#      DG_RENDER_PS4_GNM=ON selects the real OpenGNM/OpenOrbis GNM backend and
#      links libopengnm.a + libSceGnmDriver + libSceVideoOut. The pinned
#      OpenH264 v2.6.0 Orbis subset is always built/linked with
#      DG_VIDEO_ENABLE_OPENH264=ON (fix05 production video decode closure).
#      The pinned FDK-AAC v2.0.3 Orbis subset is likewise built/linked with
#      DG_VIDEO_ENABLE_AAC=ON (fix05 production movie audio decode closure).
#   2. readelf checks -> drunken_goddess.elf + readelf-header.txt +
#      drunken_goddess.imports.txt (DT_NEEDED + undefined imports; asserts the
#      s12 entry `main`, PS4 service imports, and the real OpenH264 video +
#      FDK-AAC audio decode backend closure markers/symbols are present;
#      never a decode stub).
#   3. create-fself -> drunken_goddess.oelf + drunken_goddess.eboot.bin
#      (fSELF magic 4f 15 3d 1d) with readoelf header capture.
#   4. Stage eboot.bin + sce_sys/param.sfo + clean-room icon0.png +
#      OpenOrbis right.sprx/libc.prx/libSceFios2.prx (+ assets/shaders/*.sb
#      for the console path /app0/assets/shaders when GNM is ON), then run the
#      tested scripts/ps4/build_pkg.py wrapper (sfo_new -> create-gp4 ->
#      pkg_build -> pkg_validate) to produce
#      IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg.
#   5. Emit build-info.txt + SHA256SUMS.txt in $PS4_OUT_DIR for upload.
#
# Works on ubuntu-latest CI (Linux bin/ tools + clang-18/lld-18) and under
# Git Bash on Windows (bin/windows tools + LLVM clang/lld + Windows Python) so
# the exact same script can be verified locally before merging to main.
#
# Environment:
#   OO_PS4_TOOLCHAIN / OPENORBIS_ROOT  verified OpenOrbis root
#                                      (default /opt/pacbrew/ps4/openorbis)
#   PS4_OUT_DIR                        artifact output dir (default ./artifacts)
#   PS4_BUILD_ROOT                     scratch dir (default $RUNNER_TEMP/dgps4-ps4-runtime)
#   PS4_CLANG / PS4_CXX / PS4_LD       host LLVM tools (default clang-18/clang++, ld.lld-18 or generic)
#   PS4_AR / PS4_RANLIB                host archiver (default llvm-ar-18/llvm-ar/ar)
#   PS4_CMAKE_GENERATOR                optional CMake generator override
#   PS4_JOBS                           parallel build jobs (default nproc)
#   PS4_RENDER_PS4_GNM                 DG_RENDER_PS4_GNM value (default ON)
#   OPENH264_SRC                       pinned OpenH264 v2.6.0 source tree
#                                      (run fetch-openh264-ci.sh; required,
#                                      provides codec/api/wels/codec_api.h)
#   OPENH264_ORBIS_LIBRARY             optional prebuilt Orbis libdg_openh264.a
#                                      (otherwise built via build_openh264.py)
#   AAC_SRC                            pinned FDK-AAC v2.0.3 source tree
#                                      (run fetch-aac-ci.sh; required, provides
#                                      libAACdec/include/aacdecoder_lib.h)
#   AAC_ORBIS_LIBRARY                  optional prebuilt Orbis libdg_aac.a
#                                      (otherwise built via build_aac.py)
#   GLSLANG_VALIDATOR / GLSLANG_ROOT   glslang CLI or install prefix (GNM ON)
#   PS4_PSBC_WORK / PS4_PSBC_DIST      optional persistent opengnm-psbc caches
#   PS4_CONTENT_ID / PS4_TITLE_ID / PS4_TITLE / PS4_VERSION
#                                      package metadata (defaults below)
#   PS4_COMPAT_LIBDIR                  optional directory containing libssl.so.1.1
#                                      + libcrypto.so.1.1 (OpenOrbis PkgTool.Core
#                                      is a .NET Core 3.0 app whose OpenSSL shim
#                                      predates libssl3). On Linux defaults to
#                                      /opt/pacbrew/ps4/libssl1.1/usr/lib/x86_64-linux-gnu
#                                      when present (see install-pkgtool-compat-ci.sh).
#
# If packaging fails after the ELF/OELF/eboot are built, the ELF artifacts and
# build/pkg logs are still written to $PS4_OUT_DIR (and the workflow uploads
# them) before the script exits non-zero with the failing package log path.
set -euo pipefail

log() { printf '[ps4-runtime] %s\n' "$*"; }
die() {
    printf '[ps4-runtime] ERROR: %s\n' "$*" >&2
    exit 1
}

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../../.." && pwd)"

TOOLCHAIN="${OO_PS4_TOOLCHAIN:-${OPENORBIS_ROOT:-/opt/pacbrew/ps4/openorbis}}"
TOOLCHAIN="${TOOLCHAIN%/}"
OUT_DIR="${PS4_OUT_DIR:-$PWD/artifacts}"
JOBS="${PS4_JOBS:-$(nproc 2>/dev/null || printf '2')}"
BUILD_ROOT="${PS4_BUILD_ROOT:-${RUNNER_TEMP:-/tmp}/dgps4-ps4-runtime}"
TITLE_ID="${PS4_TITLE_ID:-DGOD00001}"
CONTENT_ID="${PS4_CONTENT_ID:-IV0000-${TITLE_ID}_00-DRUNKENGODDESS00}"
TITLE="${PS4_TITLE:-Drunken Goddess Reflux}"
VERSION="${PS4_VERSION:-1.00}"
RENDER_GNM="${PS4_RENDER_PS4_GNM:-ON}"
case "$RENDER_GNM" in
    ON | OFF) ;;
    *) die "PS4_RENDER_PS4_GNM must be 'ON' or 'OFF' (got '$RENDER_GNM')" ;;
esac

case "$(uname -s)" in
    MINGW* | MSYS* | CYGWIN*) PLATFORM=windows; CDIR=windows; EXE=.exe ;;
    Darwin) PLATFORM=macos; CDIR=macos; EXE= ;;
    *) PLATFORM=linux; CDIR=linux; EXE= ;;
esac

NATIVE_PATHS=0
if [[ "$PLATFORM" == windows ]] && command -v cygpath >/dev/null 2>&1; then
    NATIVE_PATHS=1
fi
# Convert a POSIX path to a path accepted by native (Windows) tools.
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

CLANG_BIN="$(choose_tool "${PS4_CLANG:-}" clang-18 clang)"
CXX_BIN="$(choose_tool "${PS4_CXX:-}" clang++-18 clang++)"
LD_BIN="$(choose_tool "${PS4_LD:-}" ld.lld-18 ld.lld)"
AR_BIN="$(choose_tool "${PS4_AR:-}" llvm-ar-18 llvm-ar ar)"
RANLIB_BIN="$(choose_tool "${PS4_RANLIB:-}" llvm-ranlib-18 llvm-ranlib ranlib)"
CMAKE_BIN="$(choose_tool "${CMAKE:-}" cmake)"
PYTHON_BIN="$(choose_tool "${PYTHON:-}" python3 python)"
READELF_BIN="$(choose_tool "${PS4_READELF:-}" readelf)"
pick_tool sha256sum >/dev/null || die "required host tool not found on PATH: sha256sum"
pick_tool od >/dev/null || die "required host tool not found on PATH: od"

run_logged() {
    local logfile="$1"
    shift
    set +e
    "$@" 2>&1 | tee "$logfile"
    local rc=${PIPESTATUS[0]}
    set -e
    return "$rc"
}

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

CMAKE_BUILD_DIR="$BUILD_ROOT/cmake-build"
STAGE_DIR="$BUILD_ROOT/stage"
PKG_OUT_DIR="$BUILD_ROOT/pkg-out"
PKG_NAME="$CONTENT_ID.pkg"

rm -rf "$BUILD_ROOT" "$OUT_DIR"
mkdir -p "$CMAKE_BUILD_DIR" "$OUT_DIR" "$STAGE_DIR/sce_sys/about" "$STAGE_DIR/sce_module" "$PKG_OUT_DIR"

TOOLCHAIN_NATIVE="$(native "$TOOLCHAIN")"
REPO_NATIVE="$(native "$REPO_ROOT")"
export OO_PS4_TOOLCHAIN="$TOOLCHAIN_NATIVE"
export DOTNET_ROLL_FORWARD="${DOTNET_ROLL_FORWARD:-Major}"
# PkgTool.Core (.NET Core 3.0) only uses UTF-8/ordinal SFO strings; invariant
# globalization avoids failures against newer ICU sonames on ubuntu-latest.
export DOTNET_SYSTEM_GLOBALIZATION_INVARIANT="${DOTNET_SYSTEM_GLOBALIZATION_INVARIANT:-1}"

GNM_CMAKE_ARGS=()
if [[ "$RENDER_GNM" == ON ]]; then
    log "GNM renderer enabled (DG_RENDER_PS4_GNM=ON): preparing opengnm-psbc, .sb shaders and libopengnm.a"
    prepare_gnm_toolchain
else
    log "GNM renderer disabled (DG_RENDER_PS4_GNM=OFF): using nullptr GCM hook stub"
fi

# ---------------------------------------------------------------------------
# OpenH264 v2.6.0 Orbis software decoder (fix05 production build closure)
# ---------------------------------------------------------------------------
OPENH264_SRC="${OPENH264_SRC:-}"
OPENH264_ORBIS_LIBRARY="${OPENH264_ORBIS_LIBRARY:-}"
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

# ---------------------------------------------------------------------------
# FDK-AAC v2.0.3 Orbis AAC-LC decoder (fix05 production build closure)
# ---------------------------------------------------------------------------
AAC_SRC="${AAC_SRC:-}"
AAC_ORBIS_LIBRARY="${AAC_ORBIS_LIBRARY:-}"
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

GEN_ARGS=()
GENERATOR_LABEL="default"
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

log "host: $(uname -srm) (+$PLATFORM, tools bin/$CDIR)"
log "OpenOrbis: $TOOLCHAIN"
log "compiler: $CXX_BIN ($("$CXX_BIN" --version | sed -n '1p'))"
log "linker:   $LD_BIN ($("$LD_BIN" --version | sed -n '1p'))"
log "CMake:    $("$CMAKE_BIN" --version | sed -n '1p') [generator: $GENERATOR_LABEL]"

log "configuring runtime target (cmake/toolchains/ps4.cmake, DG_RENDER_PS4_GNM=$RENDER_GNM)"
# GNM ON (default) links the real OpenGNM/OpenOrbis backend and libopengnm.a
# and stages the validated .sb shaders at /app0/assets/shaders; GNM OFF keeps
# the nullptr GCM hook stub for diagnostics.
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

log "building target drunken_goddess ($JOBS jobs)"
set +e
"$CMAKE_BIN" --build "$(native "$CMAKE_BUILD_DIR")" --target drunken_goddess --parallel "$JOBS" \
    2>&1 | tee "$OUT_DIR/cmake-build.log"
build_rc=${PIPESTATUS[0]}
set -e
[[ "$build_rc" -eq 0 ]] || die "CMake build failed (log: $OUT_DIR/cmake-build.log)"

built_elf="$CMAKE_BUILD_DIR/bin/drunken_goddess"
[[ -s "$built_elf" ]] || die "expected CMake output missing or empty: $built_elf"

magic_of() { od -An -tx1 -N4 "$1" | tr -d ' \n'; }

cp "$built_elf" "$OUT_DIR/drunken_goddess.elf"
elf="$OUT_DIR/drunken_goddess.elf"
[[ "$(magic_of "$elf")" == "7f454c46" ]] || die "$elf does not have ELF magic (7f454c46)"
"$READELF_BIN" -h "$(native "$elf")" > "$OUT_DIR/drunken_goddess.readelf-header.txt" \
    || die "readelf failed to parse $elf"
grep -q 'ELF64' "$OUT_DIR/drunken_goddess.readelf-header.txt" || die "$elf is not an ELF64 file"
grep -q 'X86-64' "$OUT_DIR/drunken_goddess.readelf-header.txt" || die "$elf is not x86-64"
grep -q 'DYN' "$OUT_DIR/drunken_goddess.readelf-header.txt" || die "$elf is not a PIE/DYN executable"

# s12: record the ELF dependency/import fingerprint and verify the PS4 entry
# (main + libkernel + the wired PS4 service stubs) actually made it into the
# linked runtime binary.
imports_file="$OUT_DIR/drunken_goddess.imports.txt"
{
    printf 'elf_bytes=%s\n' "$(wc -c < "$elf" | tr -d ' \r\n')"
    printf '\n== dynamic ==\n'
    "$READELF_BIN" -dW "$(native "$elf")" | tr -d '\r'
    printf '\n== undefined symbols ==\n'
    "$READELF_BIN" --dyn-syms -W "$(native "$elf")" | tr -d '\r' \
        | awk '$7 == "UND" && $8 != "" { print $8 }' | sort -u
} > "$imports_file"
grep -q 'Shared library: \[libkernel.so\]' "$imports_file" \
    || die "$elf does not import libkernel.so"
for required_import in \
    libSceAudioOut.so \
    libScePad.so \
    libSceUserService.so \
    libSceVideoOut.so \
    libSceGnmDriver.so; do
    grep -q "Shared library: \[$required_import\]" "$imports_file" \
        || die "$elf does not import $required_import (PS4 runtime service missing)"
done
if ! "$READELF_BIN" -sW "$(native "$elf")" | tr -d '\r' \
    | awk '$5 == "GLOBAL" && $6 == "DEFAULT" && $8 == "main" { found = 1 }
           END { exit found ? 0 : 1 }'; then
    die "$elf does not define main (s12 PS4 entry point missing)"
fi
if [[ "$RENDER_GNM" == ON ]]; then
    # The OpenGNM backend object must be linked into the runtime ELF, carrying
    # the runtime .sb shader names and GNM/VoiceOut driver imports.
    for marker in clear.frag.sb dg_2d.vert.sb dg_2d.frag.sb; do
        grep -aq "$marker" "$elf" \
            || die "$elf is missing $marker (GNM backend was not linked despite DG_RENDER_PS4_GNM=ON)"
    done
    grep -qx 'sceGnmSubmitAndFlipCommandBuffers' "$imports_file" \
        || die "$elf does not import sceGnmSubmitAndFlipCommandBuffers (GNM backend missing)"
fi

# fix05: the production runtime ELF must link the real OpenH264 software
# decoder. The return-false nullptr fallback compiled with
# DG_VIDEO_ENABLE_OPENH264=OFF still defines createPs4OpenH264DecodeHook but has
# no backend marker string, no WelsCreateDecoder symbol and no decode hook error
# path, so assert all of them (marker first) and record explicit closure
# evidence.
grep -aq 'ps4-openh264-software-decode' "$elf" \
    || die "$elf is missing the ps4-openh264-software-decode backend marker (real OpenH264 decode hook was not linked)"
if ! "$READELF_BIN" -sW "$(native "$elf")" | tr -d '\r' \
    | awk '$7 != "UND" && $8 ~ /createPs4OpenH264DecodeHook/ { found = 1 }
           END { exit found ? 0 : 1 }'; then
    die "$elf does not define createPs4OpenH264DecodeHook (OpenH264 decode hook object not linked)"
fi
if ! "$READELF_BIN" -sW "$(native "$elf")" | tr -d '\r' \
    | awk '$7 != "UND" && $8 == "WelsCreateDecoder" { found = 1 }
           END { exit found ? 0 : 1 }'; then
    die "$elf does not define WelsCreateDecoder (libdg_openh264 was not linked)"
fi
grep -aq 'OpenH264 WelsCreateDecoder failed rc=' "$elf" \
    || die "$elf is missing the real OpenH264 decode hook error path"
{
    printf 'video_decoder_backend=ps4-openh264-software-decode\n'
    printf 'backend_marker_string=present\n'
    printf 'symbol_createPs4OpenH264DecodeHook=defined\n'
    printf 'symbol_WelsCreateDecoder=defined\n'
    printf 'decode_hook_error_path=present\n'
    printf 'libdg_openh264_orbis_bytes=%s\n' "$(wc -c < "$LIBOPENH264" | tr -d ' \r\n')"
    printf 'libdg_openh264_orbis_sha256=%s\n' "$(sha256sum "$LIBOPENH264" | awk '{print $1}')"
    printf 'elf_bytes=%s\n' "$(wc -c < "$elf" | tr -d ' \r\n')"
    printf 'elf_sha256=%s\n' "$(sha256sum "$elf" | awk '{print $1}')"
} > "$OUT_DIR/video-closure.txt"

# fix05: the production runtime ELF must also link the real FDK-AAC-LC movie
# audio decoder. The DG_VIDEO_ENABLE_AAC=OFF fail-closed stub has no FDK
# aacDecoder_* symbols and carries the "AAC: decoder is not compiled in this
# build" diagnostic, so assert the FDK entry points are defined and the stub
# string is absent. -DPS4_EXTRA_LINK_LIBRARIES=--undefined=aacDecoder_Open
# makes ld.lld pull the FDK archive member (all seven aacDecoder_* API entry
# points live in that single object) even before a production
# MovieAudioPcmSource consumer references AacDecoder in the runtime.
for aac_sym in aacDecoder_Open aacDecoder_ConfigRaw aacDecoder_Fill aacDecoder_DecodeFrame aacDecoder_Close; do
    if ! "$READELF_BIN" -sW "$(native "$elf")" | tr -d '\r' \
        | awk -v sym="$aac_sym" '$7 != "UND" && $8 == sym { found = 1 }
               END { exit found ? 0 : 1 }'; then
        die "$elf does not define $aac_sym (libdg_aac was not linked; DG_VIDEO_ENABLE_AAC=ON not active)"
    fi
done
if grep -aq 'AAC: decoder is not compiled in this build' "$elf"; then
    die "$elf carries the fail-closed AAC decoder stub diagnostic (DG_VIDEO_ENABLE_AAC=OFF)"
fi
{
    printf 'audio_decoder_backend=fdk-aac-v2.0.3-orbis\n'
    printf 'symbol_aacDecoder_Open=defined\n'
    printf 'symbol_aacDecoder_ConfigRaw=defined\n'
    printf 'symbol_aacDecoder_Fill=defined\n'
    printf 'symbol_aacDecoder_DecodeFrame=defined\n'
    printf 'symbol_aacDecoder_Close=defined\n'
    printf 'aac_stub_diagnostic=absent\n'
    printf 'libdg_aac_orbis_bytes=%s\n' "$(wc -c < "$LIBAAC" | tr -d ' \r\n')"
    printf 'libdg_aac_orbis_sha256=%s\n' "$(sha256sum "$LIBAAC" | awk '{print $1}')"
    printf 'elf_bytes=%s\n' "$(wc -c < "$elf" | tr -d ' \r\n')"
    printf 'elf_sha256=%s\n' "$(sha256sum "$elf" | awk '{print $1}')"
} > "$OUT_DIR/aac-closure.txt"

oelf_tmp="$BUILD_ROOT/drunken_goddess.oelf"
eboot_tmp="$BUILD_ROOT/eboot.bin"
create_fself="$TOOLCHAIN/bin/$CDIR/create-fself$EXE"
log "running create-fself -> oelf + eboot.bin"
set +e
"$create_fself" \
    "-in=$(native "$elf")" \
    "-out=$(native "$oelf_tmp")" \
    "-eboot=$(native "$eboot_tmp")" \
    --paid 0x3800000000000011 > "$OUT_DIR/create-fself.log" 2>&1
fself_rc=$?
set -e
if [[ "$fself_rc" -ne 0 ]]; then
    cat "$OUT_DIR/create-fself.log" >&2 || true
    die "create-fself failed with exit code $fself_rc"
fi
[[ -s "$oelf_tmp" ]] || die "create-fself did not produce $oelf_tmp"
[[ -s "$eboot_tmp" ]] || die "create-fself did not produce $eboot_tmp"
[[ "$(magic_of "$oelf_tmp")" == "7f454c46" ]] || die "$oelf_tmp does not have ELF magic (7f454c46)"
[[ "$(magic_of "$eboot_tmp")" == "4f153d1d" ]] || die "$eboot_tmp does not have PS4 fSELF magic (4f153d1d)"

cp "$oelf_tmp" "$OUT_DIR/drunken_goddess.oelf"
cp "$eboot_tmp" "$OUT_DIR/drunken_goddess.eboot.bin"
"$TOOLCHAIN/bin/$CDIR/readoelf$EXE" -h "$(native "$OUT_DIR/drunken_goddess.oelf")" \
    > "$OUT_DIR/drunken_goddess.oelf-header.txt" \
    || die "readoelf failed to parse $OUT_DIR/drunken_goddess.oelf"
grep -q 'SCE Executable' "$OUT_DIR/drunken_goddess.oelf-header.txt" \
    || die "oelf header does not report an SCE Executable type"
grep -q 'EM_X86_64' "$OUT_DIR/drunken_goddess.oelf-header.txt" \
    || die "oelf header does not report EM_X86_64"

# Stage the fake-PKG tree per docs/ps4/packaging.md. right.sprx and the two
# sce_module stubs come from the verified OpenOrbis v0.5.4 toolchain samples;
# param.sfo is generated by build_pkg.py and icon0.png by our clean-room script.
cp "$eboot_tmp" "$STAGE_DIR/eboot.bin"
cp "$TOOLCHAIN/samples/hello_world/sce_sys/about/right.sprx" "$STAGE_DIR/sce_sys/about/right.sprx"
cp "$TOOLCHAIN/samples/hello_world/sce_module/libc.prx" "$STAGE_DIR/sce_module/libc.prx"
cp "$TOOLCHAIN/samples/hello_world/sce_module/libSceFios2.prx" "$STAGE_DIR/sce_module/libSceFios2.prx"
"$PYTHON_BIN" "$(native "$REPO_ROOT/scripts/ps4/ci/make_ps4_icon.py")" \
    --out "$(native "$STAGE_DIR/sce_sys/icon0.png")" > "$OUT_DIR/icon.log"
if [[ "$RENDER_GNM" == ON ]]; then
    mkdir -p "$STAGE_DIR/assets/shaders"
    cp "$GNM_SHADER_SB_DIR"/*.sb "$STAGE_DIR/assets/shaders/"
    log "staged $(ls "$STAGE_DIR/assets/shaders" | wc -l | tr -d ' \r\n') .sb shaders under assets/shaders (console /app0/assets/shaders)"
fi

pkg_log="$OUT_DIR/drunken_goddess.pkg-build.txt"
log "packaging fake PKG with scripts/ps4/build_pkg.py"
set +e
if [[ -n "$COMPAT_LIBDIR" ]]; then
    LD_LIBRARY_PATH="$COMPAT_LIBDIR${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}" \
        "$PYTHON_BIN" "$(native "$REPO_ROOT/scripts/ps4/build_pkg.py")" package \
        --staging "$(native "$STAGE_DIR")" \
        --out "$(native "$PKG_OUT_DIR")" \
        --toolchain "$TOOLCHAIN_NATIVE" \
        --title-id "$TITLE_ID" \
        --content-id "$CONTENT_ID" \
        --title "$TITLE" \
        --version "$VERSION" \
        2>&1 | tee "$pkg_log"
    pkg_rc=${PIPESTATUS[0]}
else
    "$PYTHON_BIN" "$(native "$REPO_ROOT/scripts/ps4/build_pkg.py")" package \
        --staging "$(native "$STAGE_DIR")" \
        --out "$(native "$PKG_OUT_DIR")" \
        --toolchain "$TOOLCHAIN_NATIVE" \
        --title-id "$TITLE_ID" \
        --content-id "$CONTENT_ID" \
        --title "$TITLE" \
        --version "$VERSION" \
        2>&1 | tee "$pkg_log"
    pkg_rc=${PIPESTATUS[0]}
fi
set -e

packaging_status="ok"
ok_count=0
pkg_built="$PKG_OUT_DIR/$PKG_NAME"
if [[ "$pkg_rc" -ne 0 ]]; then
    packaging_status="failed(exit=$pkg_rc)"
elif [[ ! -s "$pkg_built" ]]; then
    packaging_status="failed(missing-output)"
else
    pkg_magic="$(magic_of "$pkg_built")"
    if [[ "$pkg_magic" != "7f434e54" ]]; then
        packaging_status="failed(bad-pkg-magic=$pkg_magic)"
    elif grep -q '\[FAIL\]' "$pkg_log"; then
        packaging_status="failed(pkg_validate-reported-FAIL)"
    else
        ok_count="$(grep -c '\[OK\]' "$pkg_log" || true)"
        if [[ "$ok_count" != "28" ]]; then
            packaging_status="failed(expected-28-OK-got-$ok_count)"
        else
            cp "$pkg_built" "$OUT_DIR/$PKG_NAME"
        fi
    fi
fi

size_of() {
    if [[ -f "$1" ]]; then
        wc -c < "$1" | tr -d ' \r\n'
    else
        printf '0'
    fi
}

compiler_line="$("$CXX_BIN" --version | sed -n '1p')"
linker_line="$("$LD_BIN" --version | sed -n '1p')"
cmake_line="$("$CMAKE_BIN" --version | sed -n '1p')"
gnm_backend="nullptr-hook"
if [[ "$RENDER_GNM" == ON ]]; then
    gnm_backend="opengnm"
fi
{
    if [[ -f "$TOOLCHAIN/.dgps4-openorbis-ci" ]]; then
        cat "$TOOLCHAIN/.dgps4-openorbis-ci"
    else
        printf 'openorbis_version=%s\n' "${OPENORBIS_VERSION:-unknown}"
        printf 'openorbis_sha256=%s\n' "${OPENORBIS_SHA256:-unknown}"
    fi
    printf 'toolchain_root=%s\n' "$TOOLCHAIN"
    printf 'host=%s\n' "$(uname -srm)"
    printf 'platform_tools=%s\n' "$CDIR"
    printf 'compiler=%s\n' "$compiler_line"
    printf 'linker=%s\n' "$linker_line"
    printf 'cmake=%s\n' "$cmake_line"
    printf 'cmake_generator=%s\n' "$GENERATOR_LABEL"
    printf 'content_id=%s\n' "$CONTENT_ID"
    printf 'title_id=%s\n' "$TITLE_ID"
    printf 'title=%s\n' "$TITLE"
    printf 'version=%s\n' "$VERSION"
    printf 'pkgtool_compat_libdir=%s\n' "${COMPAT_LIBDIR:-none}"
    printf 'dotnet_roll_forward=%s\n' "$DOTNET_ROLL_FORWARD"
    printf 'dotnet_globalization_invariant=%s\n' "$DOTNET_SYSTEM_GLOBALIZATION_INVARIANT"
    printf 'render_ps4_gnm=%s\n' "$RENDER_GNM"
    printf 'gnm_backend=%s\n' "$gnm_backend"
    printf 'libdg_openh264_orbis_bytes=%s\n' "$(size_of "$LIBOPENH264")"
    printf 'libdg_openh264_orbis_sha256=%s\n' "$(sha256sum "$LIBOPENH264" | awk '{print $1}')"
    printf 'video_decoder_backend=ps4-openh264-software-decode\n'
    printf 'audio_decoder_backend=fdk-aac-v2.0.3-orbis\n'
    printf 'libdg_aac_orbis_bytes=%s\n' "$(size_of "$LIBAAC")"
    printf 'libdg_aac_orbis_sha256=%s\n' "$(sha256sum "$LIBAAC" | awk '{print $1}')"
    if [[ "$RENDER_GNM" == ON ]]; then
        printf 'psbc_bytes=%s\n' "$(size_of "$GNM_PSBC_BIN")"
        printf 'psbc_sha256=%s\n' "$(sha256sum "$GNM_PSBC_BIN" | awk '{print $1}')"
        printf 'libopengnm_bytes=%s\n' "$(size_of "$GNM_LIBOPENGNM")"
        printf 'libopengnm_sha256=%s\n' "$(sha256sum "$GNM_LIBOPENGNM" | awk '{print $1}')"
        printf 'shader_manifest_sha256=%s\n' "$(sha256sum "$OUT_DIR/shader-manifest.json" | awk '{print $1}')"
        printf 'shader_sb_count=%s\n' "$(ls "$GNM_SHADER_SB_DIR"/*.sb | wc -l | tr -d ' \r\n')"
        printf 'shaders_console_path=/app0/assets/shaders\n'
    fi
    printf 'elf_bytes=%s\n' "$(size_of "$OUT_DIR/drunken_goddess.elf")"
    printf 'elf_sha256=%s\n' "$(sha256sum "$OUT_DIR/drunken_goddess.elf" | awk '{print $1}')"
    printf 'oelf_bytes=%s\n' "$(size_of "$OUT_DIR/drunken_goddess.oelf")"
    printf 'oelf_sha256=%s\n' "$(sha256sum "$OUT_DIR/drunken_goddess.oelf" | awk '{print $1}')"
    printf 'eboot_bytes=%s\n' "$(size_of "$OUT_DIR/drunken_goddess.eboot.bin")"
    printf 'eboot_sha256=%s\n' "$(sha256sum "$OUT_DIR/drunken_goddess.eboot.bin" | awk '{print $1}')"
    printf 'pkg_bytes=%s\n' "$(size_of "$OUT_DIR/$PKG_NAME")"
    if [[ -f "$OUT_DIR/$PKG_NAME" ]]; then
        printf 'pkg_sha256=%s\n' "$(sha256sum "$OUT_DIR/$PKG_NAME" | awk '{print $1}')"
    fi
    printf 'pkg_validate_ok_checks=%s\n' "$ok_count"
    printf 'packaging=%s\n' "$packaging_status"
} > "$OUT_DIR/build-info.txt"

checksum_files=(
    drunken_goddess.elf
    drunken_goddess.oelf
    drunken_goddess.eboot.bin
    drunken_goddess.readelf-header.txt
    drunken_goddess.oelf-header.txt
    drunken_goddess.imports.txt
    drunken_goddess.pkg-build.txt
    libdg_openh264_orbis.a
    libdg_aac_orbis.a
    video-closure.txt
    aac-closure.txt
    build-info.txt
)
if [[ "$packaging_status" == "ok" ]]; then
    checksum_files=("$PKG_NAME" "${checksum_files[@]}")
fi
if [[ -f "$OUT_DIR/create-fself.log" ]]; then
    checksum_files+=(create-fself.log)
fi
if [[ -f "$OUT_DIR/icon.log" ]]; then
    checksum_files+=(icon.log)
fi
if [[ -f "$OUT_DIR/cmake-configure.log" ]]; then
    checksum_files+=(cmake-configure.log)
fi
if [[ -f "$OUT_DIR/cmake-build.log" ]]; then
    checksum_files+=(cmake-build.log)
fi
if [[ -f "$OUT_DIR/openh264-orbis-build-info.txt" ]]; then
    checksum_files+=(openh264-orbis-build-info.txt)
fi
if [[ -f "$OUT_DIR/openh264-orbis-build.log" ]]; then
    checksum_files+=(openh264-orbis-build.log)
fi
if [[ -f "$OUT_DIR/aac-orbis-build-info.txt" ]]; then
    checksum_files+=(aac-orbis-build-info.txt)
fi
if [[ -f "$OUT_DIR/aac-orbis-build.log" ]]; then
    checksum_files+=(aac-orbis-build.log)
fi
if [[ "$RENDER_GNM" == ON ]]; then
    checksum_files+=(shader-manifest.json psbc-build-info.txt opengnm-ps4-build-info.txt)
    for sb in "${GNM_SHADER_SET[@]}"; do
        checksum_files+=("app0/assets/shaders/$sb")
    done
fi
(
    cd "$OUT_DIR"
    sha256sum "${checksum_files[@]}" > SHA256SUMS.txt
)

log "artifacts in $OUT_DIR:"
ls -l "$OUT_DIR"
cat "$OUT_DIR/SHA256SUMS.txt"

if [[ "$packaging_status" != "ok" ]]; then
    die "runtime ELF/OELF/eboot built, but fake PKG packaging failed: $packaging_status (see $pkg_log); artifacts and logs were still written to $OUT_DIR"
fi
log "runtime ELF/OELF/eboot + fake PKG complete ($ok_count pkg_validate checks OK)"
