#!/usr/bin/env bash
# Build the PS4 GNM renderer deliverables for CI (task s08):
#   1. Build the pinned host shader compiler opengnm-psbc
#      (scripts/ps4/opengnm/build_psbc.py).
#   2. Compile GLSL -> SPIR-V -> PS4 GNM .sb with
#      src/render/ps4/scripts/compile_shaders.py --require-psbc and validate
#      the binaries (structure, GPU target, stage, PS4 CRC32) with
#      scripts/ps4/opengnm/validate_sb.py -> shader-manifest.json.
#   3. Build the pinned OpenGNM Orbis libopengnm.a
#      (scripts/ps4/opengnm/build_opengnm_ps4.py) and the pinned OpenH264
#      v2.6.0 decoder subset Orbis libdg_openh264.a (p25,
#      scripts/ps4/ci/build_openh264.py --variant orbis) so the video smoke
#      links the real software decoder instead of the diagnostic stub.
#   4. Cross-compile + link dg_ps4_firstlight, dg_ps4_ui2d and
#      dg_ps4_video_smoke through the repo CMake toolchain
#      (cmake/toolchains/ps4.cmake) with the real GNM backend and OpenH264
#      hook enabled, then inspect ELF headers / DT_NEEDED / undefined imports
#      with readelf.
#   5. Wrap each ELF with create-fself (eboot.bin) and package each app as an
#      unsigned fake PKG with the 5 validated .sb shaders staged under
#      assets/shaders -> /app0/assets/shaders on console. The video smoke app
#      (s10/p25) drives Ps4VideoPresenter + the GNM async flip queue; when
#      PS4_VIDEO_SMOKE_MOVIE names a prepared MP4 (e.g. movie_00.mp4), it is
#      staged as assets/video/movie_00.mp4 -> /app0/assets/video/movie_00.mp4
#      for `--movie /app0/assets/video/movie_00.mp4` real-decode smoke runs.
#   6. Write build-info.txt + SHA256SUMS.txt in $PS4_OUT_DIR for upload.
#
# No hardware is executed here: running the ELFs on a PS4 console is a
# separate manual/device-run step (documented in src/render/ps4/README.md and
# reports/tasks/s08.md).
#
# Environment:
#   OO_PS4_TOOLCHAIN / OPENORBIS_ROOT  verified OpenOrbis root
#                                      (default /opt/pacbrew/ps4/openorbis)
#   PS4_OUT_DIR                        artifact output dir (default ./artifacts)
#   PS4_BUILD_ROOT                     scratch dir (default $RUNNER_TEMP/dgps4-ps4-gnm)
#   PS4_JOBS                           parallel jobs (default nproc)
#   PS4_SHADER_TARGET                  base (default, GFX7) or neo (GFX8)
#   GLSLANG_VALIDATOR / GLSLANG_ROOT   glslang CLI (default
#                                      $GLSLANG_ROOT/bin/glslang or
#                                      /opt/pacbrew/ps4/glslang-16.7.0/bin/glslang)
#   PS4_CLANG / PS4_CXX / PS4_LD / PS4_AR / PS4_RANLIB
#                                      host LLVM tools (default clang-18/clang++-18,
#                                      ld.lld-18, llvm-ar-18, llvm-ranlib-18)
#   PS4_COMPAT_LIBDIR                  optional libssl1.1 compat dir for
#                                      PkgTool.Core (same as build-ps4-runtime.sh)
#   PS4_PSBC_WORK / PS4_PSBC_DIST      optional persistent opengnm-psbc build
#                                      cache dirs (default $PS4_BUILD_ROOT/...)
#                                      so local/CI reruns reuse compiled objects
#   OPENH264_SRC                       pinned OpenH264 v2.6.0 source tree
#                                      (required; fetched by
#                                      scripts/ps4/ci/fetch-openh264-ci.sh)
#   OPENH264_ORBIS_LIBRARY             optional prebuilt Orbis
#                                      libdg_openh264.a (when set, skip the
#                                      local OpenH264 compile)
#   PS4_VIDEO_SMOKE_MOVIE              optional prepared MP4 staged into the
#                                      video smoke PKG at
#                                      /app0/assets/video/movie_00.mp4
#   PS4_GNM_SKIP_PKG=1                 skip fake-PKG packaging (debug only)
set -euo pipefail

log() { printf '[ps4-gnm] %s\n' "$*"; }
die() {
    printf '[ps4-gnm] ERROR: %s\n' "$*" >&2
    exit 1
}

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../../.." && pwd)"

TOOLCHAIN="${OO_PS4_TOOLCHAIN:-${OPENORBIS_ROOT:-/opt/pacbrew/ps4/openorbis}}"
TOOLCHAIN="${TOOLCHAIN%/}"
OUT_DIR="${PS4_OUT_DIR:-$PWD/artifacts}"
JOBS="${PS4_JOBS:-$(nproc 2>/dev/null || printf '2')}"
BUILD_ROOT="${PS4_BUILD_ROOT:-${RUNNER_TEMP:-/tmp}/dgps4-ps4-gnm}"
SHADER_TARGET="${PS4_SHADER_TARGET:-base}"
SKIP_PKG="${PS4_GNM_SKIP_PKG:-0}"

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

case "$SHADER_TARGET" in
    base | neo) ;;
    *) die "PS4_SHADER_TARGET must be 'base' or 'neo' (got '$SHADER_TARGET')" ;;
esac

PYTHON_BIN="$(choose_tool "${PYTHON:-}" python3 python)"
CMAKE_BIN="$(choose_tool "${CMAKE:-}" cmake)"
CLANG_BIN="$(choose_tool "${PS4_CLANG:-}" clang-18 clang)"
CXX_BIN="$(choose_tool "${PS4_CXX:-}" clang++-18 clang++)"
LD_BIN="$(choose_tool "${PS4_LD:-}" ld.lld-18 ld.lld)"
AR_BIN="$(choose_tool "${PS4_AR:-}" llvm-ar-18 llvm-ar ar)"
RANLIB_BIN="$(choose_tool "${PS4_RANLIB:-}" llvm-ranlib-18 llvm-ranlib ranlib)"
READELF_BIN="$(choose_tool "${PS4_READELF:-}" readelf)"
pick_tool sha256sum >/dev/null || die "required host tool not found on PATH: sha256sum"
pick_tool od >/dev/null || die "required host tool not found on PATH: od"
pick_tool tee >/dev/null || die "required host tool not found on PATH: tee"

if [[ -n "${GLSLANG_VALIDATOR:-}" ]]; then
    GLSLANG_BIN="$(resolve_tool "$GLSLANG_VALIDATOR")" \
        || die "GLSLANG_VALIDATOR not found: $GLSLANG_VALIDATOR"
elif [[ -n "${GLSLANG_ROOT:-}" && -f "${GLSLANG_ROOT%/}/bin/glslang${EXE}" ]]; then
    GLSLANG_BIN="${GLSLANG_ROOT%/}/bin/glslang${EXE}"
elif [[ -f "/opt/pacbrew/ps4/glslang-16.7.0/bin/glslang${EXE}" ]]; then
    GLSLANG_BIN="/opt/pacbrew/ps4/glslang-16.7.0/bin/glslang${EXE}"
elif GLSLANG_BIN="$(pick_tool glslang glslangValidator glslang.exe glslangValidator.exe)"; then
    :
else
    die "glslang not found; run scripts/ps4/ci/install-glslang-ci.sh or set GLSLANG_VALIDATOR"
fi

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

rm -rf "$BUILD_ROOT" "$OUT_DIR"
mkdir -p "$BUILD_ROOT" "$OUT_DIR" "$OUT_DIR/app0/assets/shaders"

TOOLCHAIN_NATIVE="$(native "$TOOLCHAIN")"
REPO_NATIVE="$(native "$REPO_ROOT")"
OUT_NATIVE="$(native "$OUT_DIR")"
BUILD_NATIVE="$(native "$BUILD_ROOT")"
export OO_PS4_TOOLCHAIN="$TOOLCHAIN_NATIVE"
export DOTNET_ROLL_FORWARD="${DOTNET_ROLL_FORWARD:-Major}"
export DOTNET_SYSTEM_GLOBALIZATION_INVARIANT="${DOTNET_SYSTEM_GLOBALIZATION_INVARIANT:-1}"

STATUS_WRITTEN=0
write_checksums() {
    local sums_tmp
    sums_tmp="$(mktemp "${TMPDIR:-/tmp}/dgps4-sums.XXXXXX")"
    (
        cd "$OUT_DIR"
        find . -type f ! -name 'SHA256SUMS.txt' -printf '%P\n' 2>/dev/null \
            | LC_ALL=C sort > "$sums_tmp"
        if [[ -s "$sums_tmp" ]]; then
            # shellcheck disable=SC2046
            sha256sum $(cat "$sums_tmp") > SHA256SUMS.txt
        else
            : > SHA256SUMS.txt
        fi
    )
    rm -f "$sums_tmp"
}

on_exit() {
    local rc=$?
    set +e
    if [[ "$STATUS_WRITTEN" -ne 1 ]]; then
        {
            printf 'status=failed(exit=%s)\n' "$rc"
            printf 'host=%s\n' "$(uname -srm)"
        } > "$OUT_DIR/build-info.txt"
        write_checksums
    fi
    trap - EXIT
    exit "$rc"
}
trap on_exit EXIT

run_logged() {
    local logfile="$1"
    shift
    set +e
    "$@" 2>&1 | tee "$logfile"
    local rc=${PIPESTATUS[0]}
    set -e
    return "$rc"
}

size_of() {
    if [[ -f "$1" ]]; then
        wc -c < "$1" | tr -d ' \r\n'
    else
        printf '0'
    fi
}

magic_of() { od -An -tx1 -N4 "$1" | tr -d ' \n'; }

log "host: $(uname -srm) (+$PLATFORM, tools bin/$CDIR)"
log "OpenOrbis: $TOOLCHAIN"
log "glslang: $GLSLANG_BIN ($("$GLSLANG_BIN" --version 2>&1 | head -n 1 || true))"
log "compiler: $CXX_BIN ($("$CXX_BIN" --version | sed -n '1p'))"
log "linker:   $LD_BIN ($("$LD_BIN" --version | sed -n '1p'))"
log "shader target: $SHADER_TARGET"

# ---------------------------------------------------------------------------
# 1. Build opengnm-psbc (pinned upstream repositories)
# ---------------------------------------------------------------------------
PSBC_WORK="${PS4_PSBC_WORK:-$BUILD_ROOT/psbc-work}"
PSBC_DIST="${PS4_PSBC_DIST:-$BUILD_ROOT/psbc-dist}"
mkdir -p "$PSBC_WORK" "$PSBC_DIST"
log "building opengnm-psbc from pinned upstream sources (scripts/ps4/opengnm/build_psbc.py)"
PSBC_ARGS=(
    "$REPO_ROOT/scripts/ps4/opengnm/build_psbc.py"
    --work-dir "$(native "$PSBC_WORK")"
    --out-dir "$(native "$PSBC_DIST")"
    --jobs "$JOBS"
)
if [[ "$PLATFORM" == linux ]]; then
    PSBC_ARGS+=(--cc clang-18 --cxx clang++-18 --ld clang++-18 --ar ar)
elif [[ "$PLATFORM" == windows ]]; then
    PSBC_ARGS+=(--cc gcc --cxx g++ --ld g++ --ar ar)
fi
if ! run_logged "$OUT_DIR/psbc-build.log" "$PYTHON_BIN" "${PSBC_ARGS[@]}"; then
    die "opengnm-psbc build failed (log: $OUT_DIR/psbc-build.log)"
fi
PSBC_BIN="$PSBC_DIST/opengnm-psbc$EXE"
[[ -x "$PSBC_BIN" || -f "$PSBC_BIN" ]] || die "built opengnm-psbc missing: $PSBC_BIN"
cp "$PSBC_DIST/psbc-build-info.txt" "$OUT_DIR/psbc-build-info.txt"
log "opengnm-psbc built: $(cat "$PSBC_DIST/psbc-build-info.txt" | tr '\n' ' ' | cut -c1-240)"

# ---------------------------------------------------------------------------
# 2. Compile shaders GLSL -> SPIR-V -> .sb and validate them
# ---------------------------------------------------------------------------
SHADER_SPV="$BUILD_ROOT/shaders/spv"
SHADER_SB="$BUILD_ROOT/shaders/sb"
mkdir -p "$SHADER_SPV" "$SHADER_SB"
log "compiling GLSL -> SPIR-V -> GNM .sb (--require-psbc --ps4-target $SHADER_TARGET)"
if ! run_logged "$OUT_DIR/shader-compile.log" \
    "$PYTHON_BIN" "$REPO_ROOT/src/render/ps4/scripts/compile_shaders.py" \
    --require-psbc \
    --ps4-target "$SHADER_TARGET" \
    --glslang "$(native "$GLSLANG_BIN")" \
    --psbc "$(native "$PSBC_BIN")" \
    --spirv-out "$(native "$SHADER_SPV")" \
    --sb-out "$(native "$SHADER_SB")"; then
    die "shader compilation failed (log: $OUT_DIR/shader-compile.log)"
fi

for sb in clear.frag.sb dg_2d.vert.sb dg_2d.frag.sb tri_static.vert.sb tri_static.frag.sb; do
    [[ -s "$SHADER_SB/$sb" ]] || die "expected shader output missing or empty: $SHADER_SB/$sb"
done

log "validating .sb container headers, GPU target, stage, shader hash and PS4 CRC32"
if ! run_logged "$OUT_DIR/shader-validate.log" \
    "$PYTHON_BIN" "$REPO_ROOT/scripts/ps4/opengnm/validate_sb.py" \
    --sb-dir "$(native "$SHADER_SB")" \
    --target "$SHADER_TARGET" \
    --manifest "$(native "$OUT_DIR/shader-manifest.json")"; then
    die "shader validation failed (log: $OUT_DIR/shader-validate.log)"
fi
cp "$SHADER_SB"/*.sb "$OUT_DIR/app0/assets/shaders/"
log "staged shaders under app0/assets/shaders (console path /app0/assets/shaders)"

# ---------------------------------------------------------------------------
# 3. Build OpenGNM Orbis static library from the pinned checkout
# ---------------------------------------------------------------------------
OPENGNM_PS4="$BUILD_ROOT/opengnm-ps4"
log "building OpenGNM Orbis libopengnm.a (scripts/ps4/opengnm/build_opengnm_ps4.py)"
if ! run_logged "$OUT_DIR/opengnm-ps4-build.log" \
    "$PYTHON_BIN" "$REPO_ROOT/scripts/ps4/opengnm/build_opengnm_ps4.py" \
    --opengnm-dir "$(native "$PSBC_WORK/opengnm")" \
    --toolchain "$(native "$TOOLCHAIN")" \
    --out-dir "$(native "$OPENGNM_PS4")" \
    --cc "$(native "$CLANG_BIN")" \
    --ar "$(native "$AR_BIN")" \
    --jobs "$JOBS"; then
    die "OpenGNM Orbis library build failed (log: $OUT_DIR/opengnm-ps4-build.log)"
fi
LIBOPENGNM="$OPENGNM_PS4/libopengnm.a"
[[ -s "$LIBOPENGNM" ]] || die "libopengnm.a missing: $LIBOPENGNM"
cp "$OPENGNM_PS4/opengnm-ps4-build-info.txt" "$OUT_DIR/opengnm-ps4-build-info.txt"

# ---------------------------------------------------------------------------
# 3b. Build the pinned OpenH264 v2.6.0 Orbis decoder subset (p25)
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
# 4. Cross-compile and link the PS4 GNM test binaries with CMake
# ---------------------------------------------------------------------------
CMAKE_BUILD="$BUILD_ROOT/cmake-build"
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
log "configuring PS4 GNM targets with cmake/toolchains/ps4.cmake [generator: $GENERATOR_LABEL]"
if ! run_logged "$OUT_DIR/cmake-configure.log" \
    "$CMAKE_BIN" -S "$REPO_NATIVE" -B "$(native "$CMAKE_BUILD")" "${GEN_ARGS[@]}" \
    "-DCMAKE_TOOLCHAIN_FILE=$REPO_NATIVE/cmake/toolchains/ps4.cmake" \
    "-DPS4_TOOLCHAIN=$TOOLCHAIN_NATIVE" \
    "-DCMAKE_BUILD_TYPE=Release" \
    "-DDG_OPENGNM_INCLUDE_DIR=$(native "$PSBC_WORK/opengnm/include")" \
    "-DDG_OPENORBIS_INCLUDE_DIR=$(native "$TOOLCHAIN/include")" \
    "-DDG_OPENGNM_LIBRARY=$(native "$LIBOPENGNM")" \
    "-DDG_VIDEO_ENABLE_OPENH264=ON" \
    "-DDG_OPENH264_INCLUDE_DIR=$(native "$OPENH264_SRC/codec/api/wels")" \
    "-DDG_OPENH264_LIBRARY=$(native "$LIBOPENH264")" \
    "-DDG_PS4_SHADER_DIR=/app0/assets/shaders" \
    "-DPS4_CLANG=$(native "$CLANG_BIN")" \
    "-DPS4_CLANGXX=$(native "$CXX_BIN")" \
    "-DPS4_LD=$(native "$LD_BIN")" \
    "-DPS4_AR=$(native "$AR_BIN")" \
    "-DPS4_RANLIB=$(native "$RANLIB_BIN")" \
    "-DDG_BUILD_TESTS=OFF"; then
    die "CMake configure failed (log: $OUT_DIR/cmake-configure.log)"
fi

log "building dg_ps4_firstlight, dg_ps4_ui2d and dg_ps4_video_smoke ($JOBS jobs)"
if ! run_logged "$OUT_DIR/cmake-build.log" \
    "$CMAKE_BIN" --build "$(native "$CMAKE_BUILD")" \
    --target dg_ps4_firstlight dg_ps4_ui2d dg_ps4_video_smoke --parallel "$JOBS"; then
    die "CMake build failed (log: $OUT_DIR/cmake-build.log)"
fi

# ---------------------------------------------------------------------------
# 5. Verify ELF headers/imports, create-fself, package fake PKGs with shaders
# ---------------------------------------------------------------------------
export OO_PS4_TOOLCHAIN="$TOOLCHAIN_NATIVE"
CREATE_FSELF="$TOOLCHAIN/bin/$CDIR/create-fself$EXE"
READOELF="$TOOLCHAIN/bin/$CDIR/readoelf$EXE"
CHECKSUM_FILES=()

for name in dg_ps4_firstlight dg_ps4_ui2d dg_ps4_video_smoke; do
    built="$CMAKE_BUILD/bin/$name"
    [[ -s "$built" ]] || die "expected CMake output missing or empty: $built"
    cp "$built" "$OUT_DIR/$name.elf"
    elf="$OUT_DIR/$name.elf"
    [[ "$(magic_of "$elf")" == "7f454c46" ]] || die "$elf does not have ELF magic (7f454c46)"
    "$READELF_BIN" -h "$(native "$elf")" > "$OUT_DIR/$name.readelf-header.txt" \
        || die "readelf -h failed on $elf"
    grep -q 'ELF64' "$OUT_DIR/$name.readelf-header.txt" || die "$name is not ELF64"
    grep -q 'X86-64' "$OUT_DIR/$name.readelf-header.txt" || die "$name is not x86-64"
    grep -q 'DYN' "$OUT_DIR/$name.readelf-header.txt" || die "$name is not a PIE/DYN executable"
    "$READELF_BIN" -d "$(native "$elf")" > "$OUT_DIR/$name.readelf-dynamic.txt" \
        || die "readelf -d failed on $elf"
    for soname in libkernel.so libSceGnmDriver.so libSceVideoOut.so; do
        grep -q "NEEDED.*\\[$soname\\]" "$OUT_DIR/$name.readelf-dynamic.txt" \
            || die "$name DT_NEEDED is missing $soname"
    done
    "$READELF_BIN" --dyn-syms -W "$(native "$elf")" > "$OUT_DIR/$name.readelf-dynsyms.txt" \
        || die "readelf --dyn-syms failed on $elf"
    # Drop the nameless null symbol (index 0, Ndx=UND) so imports.txt only
    # lists real undefined symbols.
    grep ' UND ' "$OUT_DIR/$name.readelf-dynsyms.txt" \
        | awk '$NF != "UND" {print $NF}' | LC_ALL=C sort -u > "$OUT_DIR/$name.imports.txt"
    sce_count="$(grep -c '^sce' "$OUT_DIR/$name.imports.txt" || true)"
    [[ "$sce_count" -ge 30 ]] || die "$name has only $sce_count sce* imports (expected >= 30)"
    for sym in \
        sceGnmSubmitAndFlipCommandBuffers \
        sceGnmFlushGarlic \
        sceGnmSubmitDone \
        sceVideoOutOpen \
        sceVideoOutSetBufferAttribute \
        sceVideoOutRegisterBuffers \
        sceVideoOutSubmitFlip \
        sceKernelCreateEqueue \
        sceKernelWaitEqueue; do
        grep -qx "$sym" "$OUT_DIR/$name.imports.txt" \
            || die "$name is missing expected import $sym"
    done
    # The backend loads these shader files by name at runtime.
    for marker in clear.frag.sb dg_2d.vert.sb dg_2d.frag.sb; do
        grep -aq "$marker" "$elf" || die "$name ELF is missing runtime shader name string: $marker"
    done
    if [[ "$name" == dg_ps4_ui2d ]]; then
        grep -aq 'ui2d: RESULT PASS' "$elf" || die "$name ELF is missing UI2D driver marker"
    elif [[ "$name" == dg_ps4_video_smoke ]]; then
        grep -aq 'video-smoke: RESULT PASS' "$elf" || die "$name ELF is missing video smoke driver marker"
        # p25: the smoke app must link the real software decoder, never the
        # legacy diagnostic stub, and must accept --movie PATH.
        grep -aq 'ps4-openh264-software-decode' "$elf" \
            || die "$name ELF is missing the OpenH264 software decoder backend marker"
        grep -aq -- '--movie' "$elf" \
            || die "$name ELF is missing the --movie real-movie smoke option"
    else
        grep -aq 'first-light: RESULT PASS' "$elf" || die "$name ELF is missing firstlight driver marker"
    fi

    oelf_tmp="$BUILD_ROOT/$name.oelf"
    eboot_tmp="$BUILD_ROOT/$name.eboot.bin"
    log "create-fself $name -> .oelf + eboot.bin"
    set +e
    "$CREATE_FSELF" \
        "-in=$(native "$elf")" \
        "-out=$(native "$oelf_tmp")" \
        "-eboot=$(native "$eboot_tmp")" \
        --paid 0x3800000000000011 > "$OUT_DIR/$name.create-fself.log" 2>&1
    fself_rc=$?
    set -e
    if [[ "$fself_rc" -ne 0 ]]; then
        cat "$OUT_DIR/$name.create-fself.log" >&2 || true
        die "create-fself failed for $name (exit $fself_rc)"
    fi
    [[ -s "$oelf_tmp" && -s "$eboot_tmp" ]] || die "create-fself did not produce outputs for $name"
    [[ "$(magic_of "$oelf_tmp")" == "7f454c46" ]] || die "$name.oelf is not an ELF"
    [[ "$(magic_of "$eboot_tmp")" == "4f153d1d" ]] || die "$name.eboot.bin is not fSELF (4f153d1d)"
    cp "$oelf_tmp" "$OUT_DIR/$name.oelf"
    cp "$eboot_tmp" "$OUT_DIR/$name.eboot.bin"
    "$READOELF" -h "$(native "$OUT_DIR/$name.oelf")" > "$OUT_DIR/$name.oelf-header.txt" \
        || die "readoelf -h failed on $OUT_DIR/$name.oelf"
    grep -q 'SCE Executable' "$OUT_DIR/$name.oelf-header.txt" \
        || die "$name.oelf header does not report SCE Executable"
    grep -q 'EM_X86_64' "$OUT_DIR/$name.oelf-header.txt" \
        || die "$name.oelf header does not report EM_X86_64"
done

COMPAT_LIBDIR="${PS4_COMPAT_LIBDIR:-}"
if [[ -z "$COMPAT_LIBDIR" && "$PLATFORM" == linux ]]; then
    default_compat=/opt/pacbrew/ps4/libssl1.1/usr/lib/x86_64-linux-gnu
    if [[ -f "$default_compat/libssl.so.1.1" && -f "$default_compat/libcrypto.so.1.1" ]]; then
        COMPAT_LIBDIR="$default_compat"
    fi
fi

pkg_ok_checks_total=0
if [[ "$SKIP_PKG" != "1" ]]; then
    if [[ -n "$COMPAT_LIBDIR" ]]; then
        [[ -f "$COMPAT_LIBDIR/libssl.so.1.1" && -f "$COMPAT_LIBDIR/libcrypto.so.1.1" ]] \
            || die "PS4_COMPAT_LIBDIR=$COMPAT_LIBDIR must contain libssl.so.1.1 and libcrypto.so.1.1"
        log "PkgTool.Core libssl1.1 compat dir: $COMPAT_LIBDIR"
    fi
    for spec in \
        "dg_ps4_firstlight:DGOD00002:Drunken Goddess PS4 Firstlight" \
        "dg_ps4_ui2d:DGOD00003:Drunken Goddess PS4 UI2D" \
        "dg_ps4_video_smoke:DGOD00004:Drunken Goddess PS4 Video Smoke"; do
        IFS=':' read -r name title_id title <<<"$spec"
        content_id="IV0000-${title_id}_00-DRUNKENGODDESS00"
        stage="$BUILD_ROOT/stage-$name"
        mkdir -p "$stage/sce_sys/about" "$stage/sce_module" "$stage/assets/shaders"
        cp "$OUT_DIR/$name.eboot.bin" "$stage/eboot.bin"
        cp "$TOOLCHAIN/samples/hello_world/sce_sys/about/right.sprx" "$stage/sce_sys/about/right.sprx"
        cp "$TOOLCHAIN/samples/hello_world/sce_module/libc.prx" "$stage/sce_module/libc.prx"
        cp "$TOOLCHAIN/samples/hello_world/sce_module/libSceFios2.prx" "$stage/sce_module/libSceFios2.prx"
        "$PYTHON_BIN" "$REPO_ROOT/scripts/ps4/ci/make_ps4_icon.py" \
            --out "$(native "$stage/sce_sys/icon0.png")" > "$OUT_DIR/$name.icon.log"
        cp "$SHADER_SB"/*.sb "$stage/assets/shaders/"
        if [[ "$name" == dg_ps4_video_smoke && -n "${PS4_VIDEO_SMOKE_MOVIE:-}" ]]; then
            [[ -s "$PS4_VIDEO_SMOKE_MOVIE" ]] \
                || die "PS4_VIDEO_SMOKE_MOVIE does not exist or is empty: $PS4_VIDEO_SMOKE_MOVIE"
            mkdir -p "$stage/assets/video" "$OUT_DIR/app0/assets/video"
            cp "$PS4_VIDEO_SMOKE_MOVIE" "$stage/assets/video/movie_00.mp4"
            cp "$PS4_VIDEO_SMOKE_MOVIE" "$OUT_DIR/app0/assets/video/movie_00.mp4"
            log "staged sample movie assets/video/movie_00.mp4 -> /app0/assets/video/movie_00.mp4"
        fi
        pkg_out="$BUILD_ROOT/pkg-out-$name"
        mkdir -p "$pkg_out"
        pkg_log="$OUT_DIR/$name.pkg-build.txt"
        log "packaging fake PKG $content_id ($name, shaders under /app0/assets/shaders)"
        set +e
        if [[ -n "$COMPAT_LIBDIR" ]]; then
            LD_LIBRARY_PATH="$COMPAT_LIBDIR${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}" \
                "$PYTHON_BIN" "$REPO_ROOT/scripts/ps4/build_pkg.py" package \
                --staging "$(native "$stage")" \
                --out "$(native "$pkg_out")" \
                --toolchain "$TOOLCHAIN_NATIVE" \
                --title-id "$title_id" \
                --content-id "$content_id" \
                --title "$title" \
                --version "1.00" 2>&1 | tee "$pkg_log"
            pkg_rc=${PIPESTATUS[0]}
        else
            "$PYTHON_BIN" "$REPO_ROOT/scripts/ps4/build_pkg.py" package \
                --staging "$(native "$stage")" \
                --out "$(native "$pkg_out")" \
                --toolchain "$TOOLCHAIN_NATIVE" \
                --title-id "$title_id" \
                --content-id "$content_id" \
                --title "$title" \
                --version "1.00" 2>&1 | tee "$pkg_log"
            pkg_rc=${PIPESTATUS[0]}
        fi
        set -e
        [[ "$pkg_rc" -eq 0 ]] || die "fake PKG packaging failed for $name (exit $pkg_rc; log: $pkg_log)"
        pkg_file="$pkg_out/$content_id.pkg"
        [[ -s "$pkg_file" ]] || die "fake PKG missing for $name: $pkg_file"
        [[ "$(magic_of "$pkg_file")" == "7f434e54" ]] || die "$pkg_file does not have fake-PKG magic 7f434e54"
        ok_count="$(grep -c '\[OK\]' "$pkg_log" || true)"
        [[ "$ok_count" == "28" ]] || die "$name pkg_validate expected 28 [OK] checks, got $ok_count"
        if grep -q '\[FAIL\]' "$pkg_log"; then
            die "$name pkg_validate reported [FAIL]"
        fi
        cp "$pkg_file" "$OUT_DIR/$content_id.pkg"
        pkg_ok_checks_total=$((pkg_ok_checks_total + ok_count))
    done
fi

# ---------------------------------------------------------------------------
# 6. Build info + checksums
# ---------------------------------------------------------------------------
compiler_line="$("$CXX_BIN" --version | sed -n '1p')"
linker_line="$("$LD_BIN" --version | sed -n '1p')"
cmake_line="$("$CMAKE_BIN" --version | sed -n '1p')"
glslang_line="$("$GLSLANG_BIN" --version 2>&1 | sed -n '1p')"
{
    printf 'status=ok\n'
    if [[ -f "$TOOLCHAIN/.dgps4-openorbis-ci" ]]; then
        cat "$TOOLCHAIN/.dgps4-openorbis-ci"
    else
        printf 'openorbis_root=%s\n' "$TOOLCHAIN"
    fi
    printf 'host=%s\n' "$(uname -srm)"
    printf 'compiler=%s\n' "$compiler_line"
    printf 'linker=%s\n' "$linker_line"
    printf 'cmake=%s\n' "$cmake_line"
    printf 'cmake_generator=%s\n' "$GENERATOR_LABEL"
    printf 'glslang=%s\n' "$glslang_line"
    printf 'shader_target=%s\n' "$SHADER_TARGET"
    printf 'psbc_binary=opengnm-psbc\n'
    printf 'psbc_bytes=%s\n' "$(size_of "$PSBC_BIN")"
    printf 'psbc_sha256=%s\n' "$(sha256sum "$PSBC_BIN" | awk '{print $1}')"
    printf 'libopengnm_bytes=%s\n' "$(size_of "$LIBOPENGNM")"
    printf 'libopengnm_sha256=%s\n' "$(sha256sum "$LIBOPENGNM" | awk '{print $1}')"
    printf 'libdg_openh264_orbis_bytes=%s\n' "$(size_of "$LIBOPENH264")"
    printf 'libdg_openh264_orbis_sha256=%s\n' "$(sha256sum "$LIBOPENH264" | awk '{print $1}')"
    printf 'video_decoder_backend=ps4-openh264-software-decode\n'
    if [[ -n "${PS4_VIDEO_SMOKE_MOVIE:-}" ]]; then
        printf 'video_smoke_staged_movie=assets/video/movie_00.mp4\n'
        printf 'video_smoke_staged_movie_sha256=%s\n' \
            "$(sha256sum "$OUT_DIR/app0/assets/video/movie_00.mp4" | awk '{print $1}')"
    fi
    for name in dg_ps4_firstlight dg_ps4_ui2d dg_ps4_video_smoke; do
        printf '%s_elf_bytes=%s\n' "$name" "$(size_of "$OUT_DIR/$name.elf")"
        printf '%s_elf_sha256=%s\n' "$name" "$(sha256sum "$OUT_DIR/$name.elf" | awk '{print $1}')"
        printf '%s_eboot_bytes=%s\n' "$name" "$(size_of "$OUT_DIR/$name.eboot.bin")"
        printf '%s_imports=%s\n' "$name" "$(wc -l < "$OUT_DIR/$name.imports.txt" | tr -d ' \r\n')"
        printf '%s_sce_imports=%s\n' "$name" "$(grep -c '^sce' "$OUT_DIR/$name.imports.txt" || true)"
    done
    for sb in clear.frag.sb dg_2d.frag.sb dg_2d.vert.sb tri_static.frag.sb tri_static.vert.sb; do
        printf 'shader_%s_bytes=%s\n' "${sb%.sb}" "$(size_of "$OUT_DIR/app0/assets/shaders/$sb")"
    done
    printf 'shader_manifest=shader-manifest.json (%s shaders)\n' \
        "$(grep -c '"file":' "$OUT_DIR/shader-manifest.json" || true)"
    printf 'shaders_console_path=/app0/assets/shaders\n'
    if [[ "$SKIP_PKG" != "1" ]]; then
        printf 'fake_pkg_validate_ok_checks_total=%s\n' "$pkg_ok_checks_total"
        printf 'dg_ps4_firstlight_pkg=IV0000-DGOD00002_00-DRUNKENGODDESS00.pkg\n'
        printf 'dg_ps4_ui2d_pkg=IV0000-DGOD00003_00-DRUNKENGODDESS00.pkg\n'
        printf 'dg_ps4_video_smoke_pkg=IV0000-DGOD00004_00-DRUNKENGODDESS00.pkg\n'
        for pkg_name in IV0000-DGOD00002_00-DRUNKENGODDESS00.pkg IV0000-DGOD00003_00-DRUNKENGODDESS00.pkg IV0000-DGOD00004_00-DRUNKENGODDESS00.pkg; do
            printf '%s_bytes=%s\n' "$pkg_name" "$(size_of "$OUT_DIR/$pkg_name")"
        done
    else
        printf 'fake_pkg_skipped=1\n'
    fi
    printf 'hardware_run=pending (no PS4 console in CI; ELFs are static-link verified only)\n'
} > "$OUT_DIR/build-info.txt"
STATUS_WRITTEN=1
write_checksums

log "artifacts in $OUT_DIR:"
ls -l "$OUT_DIR"
log "shader manifest:"
cat "$OUT_DIR/shader-manifest.json"
log "SHA256SUMS:"
cat "$OUT_DIR/SHA256SUMS.txt"
log "PS4 GNM build complete (shaders validated, ELFs linked, fake PKGs packaged; console run pending)"
