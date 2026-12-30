#!/usr/bin/env bash
# Build the PS4 video decode smoke deliverable for task p63:
#   1. Cross-build FFmpeg 6.1.6 static decode libs for Orbis
#      (scripts/ps4/ci/build-ffmpeg-orbis.sh) unless FFMPEG_ORBIS_PREFIX is
#      supplied pointing at an existing verified install.
#   2. Configure + build dg_ps4_video_decode_smoke (real H.264/AAC -> BT.709
#      RGBA8 -> sceVideoOut triple-buffer ELF) through cmake/toolchains/ps4.cmake.
#   3. Verify ELF header/imports/markers, wrap with create-fself
#      (.oelf + eboot.bin), package an unsigned fake PKG (DGOD00005).
#   4. Optionally stage a prepared sample as /app0/sample.mp4 when
#      PS4_VIDEO_SMOKE_SAMPLE points at one (never committed to git).
#   5. Write build-info.txt + SHA256SUMS.txt in $PS4_OUT_DIR for upload.
#
# No console hardware is executed here; running the fake PKG on a PS4 and
# capturing DG_VIDEO_SMOKE_PASS + VideoOut output is a manual console step
# (docs/ps4/video_smoke.md).
#
# Environment:
#   OO_PS4_TOOLCHAIN / OPENORBIS_ROOT  OpenOrbis root (default /opt/pacbrew/ps4/openorbis)
#   PS4_OUT_DIR                        artifact output dir (default ./artifacts)
#   PS4_BUILD_ROOT                     scratch dir (default $RUNNER_TEMP/dgps4-ps4-video)
#   PS4_JOBS                           parallel jobs (default nproc)
#   PS4_CLANG / PS4_CXX / PS4_LD / PS4_AR / PS4_NM / PS4_RANLIB / PS4_STRIP
#                                      host LLVM tools (default clang-18 etc.)
#   FFMPEG_ORBIS_PREFIX                existing FFmpeg Orbis install (optional)
#   PS4_VIDEO_SMOKE_SAMPLE             optional uniform720 MP4 to stage as
#                                      app0/sample.mp4 in the fake PKG
#   PS4_VIDEO_SMOKE_SKIP_PKG=1         skip fake-PKG packaging (debug only)
#   PS4_COMPAT_LIBDIR                  optional libssl1.1 dir for PkgTool.Core
set -euo pipefail

log() { printf '[ps4-video-smoke] %s\n' "$*"; }
die() {
    printf '[ps4-video-smoke] ERROR: %s\n' "$*" >&2
    exit 1
}

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../../.." && pwd)"

TOOLCHAIN="${OO_PS4_TOOLCHAIN:-${OPENORBIS_ROOT:-/opt/pacbrew/ps4/openorbis}}"
TOOLCHAIN="${TOOLCHAIN%/}"
OUT_DIR="${PS4_OUT_DIR:-$PWD/artifacts}"
JOBS="${PS4_JOBS:-$(nproc 2>/dev/null || printf '2')}"
BUILD_ROOT="${PS4_BUILD_ROOT:-${RUNNER_TEMP:-/tmp}/dgps4-ps4-video}"
SKIP_PKG="${PS4_VIDEO_SMOKE_SKIP_PKG:-0}"
SAMPLE_PATH="${PS4_VIDEO_SMOKE_SAMPLE:-}"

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
CMAKE_BIN="$(choose_tool "${CMAKE:-}" cmake)"
CLANG_BIN="$(choose_tool "${PS4_CLANG:-}" clang-18 clang)"
LLVM_DIR="$(cd "$(dirname "$CLANG_BIN")" && pwd)"
export PATH="$LLVM_DIR:$PATH"
CXX_BIN="$(choose_tool "${PS4_CXX:-}" clang++-18 clang++)"
LD_BIN="$(choose_tool "${PS4_LD:-}" ld.lld-18 ld.lld)"
AR_BIN="$(choose_tool "${PS4_AR:-}" llvm-ar-18 llvm-ar ar)"
NM_BIN="$(choose_tool "${PS4_NM:-}" llvm-nm-18 llvm-nm nm)"
RANLIB_BIN="$(choose_tool "${PS4_RANLIB:-}" llvm-ranlib-18 llvm-ranlib ranlib)"
STRIP_BIN="$(choose_tool "${PS4_STRIP:-}" llvm-strip-18 llvm-strip strip)"
READOBJ_BIN="$(pick_tool llvm-readobj-18 llvm-readobj llvm-readobj.exe readelf readelf.exe || true)"
SHA256_BIN="$(pick_tool sha256sum sha256sum.exe || true)"
[[ -n "$SHA256_BIN" ]] || die "sha256sum not found on PATH"
[[ -n "$READOBJ_BIN" ]] || die "neither llvm-readobj nor readelf found on PATH"

[[ -d "$TOOLCHAIN" ]] \
    || die "OpenOrbis toolchain not found at '$TOOLCHAIN'. Run scripts/ps4/ci/install-openorbis-ci.sh or set OO_PS4_TOOLCHAIN/OPENORBIS_ROOT."
for rel in \
    "link.x" "lib/crt1.o" "lib/libc.a" "lib/libc++.a" "lib/libkernel.so" \
    "include/orbis/libkernel.h" "include/orbis/VideoOut.h" "include/c++/v1/iostream" \
    "samples/hello_world/sce_sys/about/right.sprx" \
    "samples/hello_world/sce_module/libc.prx" \
    "samples/hello_world/sce_module/libSceFios2.prx" \
    "bin/$CDIR/create-fself$EXE" "bin/$CDIR/PkgTool.Core$EXE" "bin/$CDIR/readoelf$EXE"; do
    [[ -s "$TOOLCHAIN/$rel" ]] || die "OpenOrbis toolchain is missing '$rel' under $TOOLCHAIN"
done

[[ -n "$OUT_DIR" && "$OUT_DIR" != "/" ]] || die "PS4_OUT_DIR must be a non-root directory"
[[ -n "$BUILD_ROOT" && "$BUILD_ROOT" != "/" ]] || die "PS4_BUILD_ROOT must be a non-root directory"
rm -rf "$BUILD_ROOT" "$OUT_DIR"
mkdir -p "$BUILD_ROOT" "$OUT_DIR"

if [[ -n "$SAMPLE_PATH" ]]; then
    [[ -s "$SAMPLE_PATH" ]] || die "PS4_VIDEO_SMOKE_SAMPLE not found/empty: $SAMPLE_PATH"
fi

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
    sums_tmp="$(mktemp "${TMPDIR:-/tmp}/dgps4-video-sums.XXXXXX")"
    (
        cd "$OUT_DIR"
        find . -type f ! -name 'SHA256SUMS.txt' -printf '%P\n' 2>/dev/null | LC_ALL=C sort > "$sums_tmp"
        if [[ -s "$sums_tmp" ]]; then
            # shellcheck disable=SC2046
            "$SHA256_BIN" $(cat "$sums_tmp") > SHA256SUMS.txt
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

magic_of() {
    od -An -tx1 -N4 "$1" 2>/dev/null | tr -d ' \n\r'
}
size_of() {
    wc -c < "$1" | tr -d ' \r\n'
}
sha_of() {
    "$SHA256_BIN" "$1" | awk '{print $1}' | tr -d '\r'
}

# 1. FFmpeg 6.1.6 Orbis static libs -----------------------------------------
FFMPEG_PREFIX="${FFMPEG_ORBIS_PREFIX:-$BUILD_ROOT/ffmpeg-orbis/prefix}"
if [[ ! -s "$FFMPEG_PREFIX/lib/libavcodec.a" || ! -s "$FFMPEG_PREFIX/lib/libavformat.a" ]]; then
    log "cross-building FFmpeg 6.1.6 for Orbis (scripts/ps4/ci/build-ffmpeg-orbis.sh)"
    FFMPEG_ORBIS_PREFIX="$FFMPEG_PREFIX" \
    FFMPEG_ORBIS_BUILD_ROOT="$BUILD_ROOT/ffmpeg-orbis" \
    PS4_CLANG="$CLANG_BIN" PS4_CXX="$CXX_BIN" PS4_AR="$AR_BIN" PS4_NM="$NM_BIN" \
    PS4_RANLIB="$RANLIB_BIN" PS4_STRIP="$STRIP_BIN" \
        bash "$REPO_ROOT/scripts/ps4/ci/build-ffmpeg-orbis.sh" \
        > "$OUT_DIR/ffmpeg-orbis-build.log" 2>&1 \
        || { tail -40 "$OUT_DIR/ffmpeg-orbis-build.log" >&2 || true; die "FFmpeg Orbis build failed (log: $OUT_DIR/ffmpeg-orbis-build.log)"; }
else
    log "using supplied FFmpeg Orbis prefix: $FFMPEG_PREFIX"
fi
for lib in libavformat.a libavcodec.a libswscale.a libswresample.a libavutil.a; do
    [[ -s "$FFMPEG_PREFIX/lib/$lib" ]] || die "FFmpeg Orbis library missing: $FFMPEG_PREFIX/lib/$lib"
done
[[ -s "$FFMPEG_PREFIX/include/libavcodec/avcodec.h" ]] || die "FFmpeg Orbis headers missing under $FFMPEG_PREFIX/include"
if [[ -s "$FFMPEG_PREFIX/build-info.txt" ]]; then
    cp "$FFMPEG_PREFIX/build-info.txt" "$OUT_DIR/ffmpeg-orbis-build-info.txt"
fi
log "FFmpeg Orbis prefix: $FFMPEG_PREFIX"

# 2. CMake configure + build dg_ps4_video_decode_smoke ----------------------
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
log "configuring PS4 video decode smoke with cmake/toolchains/ps4.cmake [generator: $GENERATOR_LABEL]"
if ! run_logged "$OUT_DIR/cmake-configure.log" \
    "$CMAKE_BIN" -S "$REPO_NATIVE" -B "$(native "$CMAKE_BUILD")" "${GEN_ARGS[@]}" \
    "-DCMAKE_TOOLCHAIN_FILE=$REPO_NATIVE/cmake/toolchains/ps4.cmake" \
    "-DPS4_TOOLCHAIN=$TOOLCHAIN_NATIVE" \
    "-DCMAKE_BUILD_TYPE=Release" \
    "-DPS4_CLANG=$(native "$CLANG_BIN")" \
    "-DPS4_CLANGXX=$(native "$CXX_BIN")" \
    "-DPS4_LD=$(native "$LD_BIN")" \
    "-DPS4_AR=$(native "$AR_BIN")" \
    "-DPS4_RANLIB=$(native "$RANLIB_BIN")" \
    "-DDG_RENDER_PS4_GNM=OFF" \
    "-DDG_BUILD_TESTS=OFF" \
    "-DDG_VIDEO_PS4_ORBIS=ON" \
    "-DDG_OPENORBIS_INCLUDE_DIR=$TOOLCHAIN_NATIVE/include" \
    "-DDG_VIDEO_ENABLE_FFMPEG=ON" \
    "-DDG_FFMPEG_INCLUDE_DIR=$(native "$FFMPEG_PREFIX/include")" \
    "-DDG_FFMPEG_LIBRARY_DIR=$(native "$FFMPEG_PREFIX/lib")" \
    "-DDG_BUILD_PS4_VIDEO_DECODE_SMOKE=ON"; then
    die "CMake configure failed (log: $OUT_DIR/cmake-configure.log)"
fi

log "building dg_ps4_video_decode_smoke ($JOBS jobs)"
if ! run_logged "$OUT_DIR/cmake-build.log" \
    "$CMAKE_BIN" --build "$(native "$CMAKE_BUILD")" \
    --target dg_ps4_video_decode_smoke --parallel "$JOBS"; then
    die "CMake build failed (log: $OUT_DIR/cmake-build.log)"
fi

# 3. Verify ELF + wrap with create-fself -----------------------------------
export OO_PS4_TOOLCHAIN="$TOOLCHAIN_NATIVE"
CREATE_FSELF="$TOOLCHAIN/bin/$CDIR/create-fself$EXE"
READOELF="$TOOLCHAIN/bin/$CDIR/readoelf$EXE"

built="$CMAKE_BUILD/bin/dg_ps4_video_decode_smoke"
[[ -s "$built" ]] || die "expected CMake output missing or empty: $built"
name="dg_ps4_video_decode_smoke"
cp "$built" "$OUT_DIR/$name.elf"
elf="$OUT_DIR/$name.elf"
[[ "$(magic_of "$elf")" == "7f454c46" ]] || die "$elf does not have ELF magic (7f454c46)"

if [[ "$(basename "$READOBJ_BIN")" == readelf* ]]; then
    "$READOBJ_BIN" -h "$(native "$elf")" > "$OUT_DIR/$name.readelf-header.txt" \
        || die "readelf -h failed on $elf"
    "$READOBJ_BIN" -d "$(native "$elf")" > "$OUT_DIR/$name.readelf-dynamic.txt" \
        || die "readelf -d failed on $elf"
    "$READOBJ_BIN" --dyn-syms -W "$(native "$elf")" > "$OUT_DIR/$name.readelf-dynsyms.txt" \
        || die "readelf --dyn-syms failed on $elf"
else
    "$READOBJ_BIN" --file-headers "$(native "$elf")" > "$OUT_DIR/$name.readelf-header.txt" \
        || die "llvm-readobj --file-headers failed on $elf"
    "$READOBJ_BIN" --dynamic-table "$(native "$elf")" > "$OUT_DIR/$name.readelf-dynamic.txt" \
        || die "llvm-readobj --dynamic-table failed on $elf"
    "$READOBJ_BIN" --dyn-symbols "$(native "$elf")" > "$OUT_DIR/$name.readelf-dynsyms.txt" \
        || die "llvm-readobj --dyn-symbols failed on $elf"
fi
grep -Eqi 'ELF64|elf64|Class:.*64-bit' "$OUT_DIR/$name.readelf-header.txt" || die "$name is not ELF64"
grep -Eq 'X86-64|EM_X86_64' "$OUT_DIR/$name.readelf-header.txt" || die "$name is not x86-64"
grep -Eq 'DYN|SharedObject' "$OUT_DIR/$name.readelf-header.txt" || die "$name is not a PIE/DYN executable"
for soname in libkernel.so libSceGnmDriver.so libSceVideoOut.so; do
    grep -q "$soname" "$OUT_DIR/$name.readelf-dynamic.txt" \
        || die "$name DT_NEEDED is missing $soname"
done
if [[ "$(basename "$READOBJ_BIN")" == readelf* ]]; then
    grep ' UND ' "$OUT_DIR/$name.readelf-dynsyms.txt" | awk '$NF != "UND" {print $NF}' \
        | sed 's/@.*//' | LC_ALL=C sort -u > "$OUT_DIR/$name.imports.txt"
else
    "$NM_BIN" -u "$(native "$elf")" | awk '{print $NF}' | sed 's/@.*//' \
        | LC_ALL=C sort -u > "$OUT_DIR/$name.imports.txt"
fi
sce_count="$(grep -c '^sce' "$OUT_DIR/$name.imports.txt" || true)"
[[ "$sce_count" -ge 14 ]] || die "$name has only $sce_count sce* imports (expected >= 14)"
# Every undefined symbol must be exported by the DT_NEEDED stub libraries
# (libkernel, libSceVideoOut, libSceGnmDriver), otherwise the PS4 loader
# rejects the ELF at load time.
NEEDED_LIBS=(libkernel.so libSceVideoOut.so libSceGnmDriver.so)
exports_file="$BUILD_ROOT/$name.available-exports.txt"
: > "$exports_file"
for so in "${NEEDED_LIBS[@]}"; do
    "$NM_BIN" -D --defined-only "$(native "$TOOLCHAIN/lib/$so")" 2>/dev/null \
        | awk '{print $NF}' | sed 's/@.*//' >> "$exports_file" \
        || die "nm failed while reading exports of $so"
done
LC_ALL=C sort -u -o "$exports_file" "$exports_file"
missing_imports="$(LC_ALL=C comm -23 "$OUT_DIR/$name.imports.txt" "$exports_file" || true)"
if [[ -n "$missing_imports" ]]; then
    printf '%s\n' "$missing_imports" >&2
    die "$name has imports not exported by its DT_NEEDED stub libraries"
fi
{
    printf 'needed_libs=%s\n' "${NEEDED_LIBS[*]}"
    printf 'imports_total=%s\n' "$(wc -l < "$OUT_DIR/$name.imports.txt" | tr -d ' \r\n')"
    printf 'sce_imports=%s\n' "$sce_count"
    printf 'unresolved_imports=0\n'
} > "$OUT_DIR/$name.import-audit.txt"
for sym in \
    sceVideoOutOpen sceVideoOutClose sceVideoOutSetBufferAttribute \
    sceVideoOutRegisterBuffers sceVideoOutUnregisterBuffers \
    sceVideoOutSubmitFlip sceVideoOutSetFlipRate sceVideoOutGetFlipStatus \
    sceVideoOutIsFlipPending sceGnmSubmitDone \
    sceKernelAllocateDirectMemory sceKernelMapDirectMemory \
    sceKernelReleaseDirectMemory sceKernelGetDirectMemorySize \
    sceKernelGetProcessTime sceKernelUsleep; do
    grep -qx "$sym" "$OUT_DIR/$name.imports.txt" \
        || die "$name is missing expected import $sym"
done
# The decoder must be statically linked, not a stub or unresolved symbol.
if grep -q 'avcodec_send_packet' "$OUT_DIR/$name.imports.txt"; then
    die "$name has unresolved avcodec_send_packet import (FFmpeg not statically linked)"
fi
for marker in DG_VIDEO_SMOKE_PASS DG_VIDEO_SMOKE_FAIL 'video-decode-smoke'; do
    grep -aq "$marker" "$elf" || die "$name ELF is missing marker string: $marker"
done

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

# 4. Fake PKG --------------------------------------------------------------
COMPAT_LIBDIR="${PS4_COMPAT_LIBDIR:-}"
if [[ -z "$COMPAT_LIBDIR" && "$PLATFORM" == linux ]]; then
    default_compat=/opt/pacbrew/ps4/libssl1.1/usr/lib/x86_64-linux-gnu
    if [[ -f "$default_compat/libssl.so.1.1" && -f "$default_compat/libcrypto.so.1.1" ]]; then
        COMPAT_LIBDIR="$default_compat"
    fi
fi
pkg_ok_checks_total=0
pkg_file_name=""
if [[ "$SKIP_PKG" != "1" ]]; then
    if [[ -n "$COMPAT_LIBDIR" ]]; then
        [[ -f "$COMPAT_LIBDIR/libssl.so.1.1" && -f "$COMPAT_LIBDIR/libcrypto.so.1.1" ]] \
            || die "PS4_COMPAT_LIBDIR=$COMPAT_LIBDIR must contain libssl.so.1.1 and libcrypto.so.1.1"
    fi
    title_id="DGOD00005"
    content_id="IV0000-${title_id}_00-DRUNKENGODDESS00"
    title="Drunken Goddess PS4 Video Decode"
    stage="$BUILD_ROOT/stage-$name"
    mkdir -p "$stage/sce_sys/about" "$stage/sce_module"
    cp "$OUT_DIR/$name.eboot.bin" "$stage/eboot.bin"
    cp "$TOOLCHAIN/samples/hello_world/sce_sys/about/right.sprx" "$stage/sce_sys/about/right.sprx"
    cp "$TOOLCHAIN/samples/hello_world/sce_module/libc.prx" "$stage/sce_module/libc.prx"
    cp "$TOOLCHAIN/samples/hello_world/sce_module/libSceFios2.prx" "$stage/sce_module/libSceFios2.prx"
    "$PYTHON_BIN" "$REPO_ROOT/scripts/ps4/ci/make_ps4_icon.py" \
        --out "$(native "$stage/sce_sys/icon0.png")" > "$OUT_DIR/$name.icon.log"
    cat > "$stage/README.txt" <<'EOF'
dg_ps4_video_decode_smoke (p63)
Run: /app0/sample.mp4 is used by default; or pass --video <path>.
Markers: DG_VIDEO_SMOKE_PASS / DG_VIDEO_SMOKE_FAIL.
Console run remains pending device execution; see docs/ps4/video_smoke.md.
EOF
    sample_staged=no
    sample_sha=""
    if [[ -n "$SAMPLE_PATH" ]]; then
        cp "$SAMPLE_PATH" "$stage/sample.mp4"
        sample_staged=yes
        sample_sha="$(sha_of "$SAMPLE_PATH")"
    fi
    pkg_out="$BUILD_ROOT/pkg-out-$name"
    mkdir -p "$pkg_out"
    pkg_log="$OUT_DIR/$name.pkg-build.txt"
    log "packaging fake PKG $content_id ($name; sample staged: $sample_staged)"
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
    [[ "$pkg_rc" -eq 0 ]] || die "fake PKG packaging failed (exit $pkg_rc; log: $pkg_log)"
    pkg_file="$pkg_out/$content_id.pkg"
    [[ -s "$pkg_file" ]] || die "fake PKG missing: $pkg_file"
    [[ "$(magic_of "$pkg_file")" == "7f434e54" ]] || die "$pkg_file does not have fake-PKG magic 7f434e54"
    ok_count="$(grep -c '\[OK\]' "$pkg_log" || true)"
    [[ "$ok_count" == "28" ]] || die "pkg_validate expected 28 [OK] checks, got $ok_count"
    if grep -q '\[FAIL\]' "$pkg_log"; then
        die "pkg_validate reported [FAIL]"
    fi
    cp "$pkg_file" "$OUT_DIR/$content_id.pkg"
    pkg_ok_checks_total="$ok_count"
    pkg_file_name="$content_id.pkg"
fi

# 5. Build info + checksums ------------------------------------------------
compiler_line="$("$CXX_BIN" --version | sed -n '1p')"
linker_line="$("$LD_BIN" --version | sed -n '1p')"
cmake_line="$("$CMAKE_BIN" --version | sed -n '1p')"
{
    printf 'status=ok\n'
    printf 'build_utc=%s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ 2>/dev/null || printf 'unknown')"
    printf 'run_id=%s\n' "${GITHUB_RUN_ID:-local}"
    printf 'run_attempt=%s\n' "${GITHUB_RUN_ATTEMPT:-0}"
    printf 'git_commit=%s\n' "$(git -C "$REPO_ROOT" rev-parse HEAD 2>/dev/null || printf 'unknown')"
    printf 'git_state=%s\n' "$(git -C "$REPO_ROOT" describe --always --dirty 2>/dev/null || printf 'unknown')"
    if [[ -f "$TOOLCHAIN/.dgps4-openorbis-ci" ]]; then
        cat "$TOOLCHAIN/.dgps4-openorbis-ci"
    else
        printf 'openorbis_root=%s\n' "$TOOLCHAIN"
    fi
    printf 'openorbis_version=%s\n' "${OPENORBIS_VERSION:-v0.5.4}"
    printf 'host=%s\n' "$(uname -srm)"
    printf 'platform=%s\n' "$PLATFORM"
    printf 'compiler=%s\n' "$compiler_line"
    printf 'linker=%s\n' "$linker_line"
    printf 'cmake=%s\n' "$cmake_line"
    printf 'cmake_generator=%s\n' "$GENERATOR_LABEL"
    printf 'ffmpeg_version=%s\n' "${FFMPEG_VERSION:-6.1.6}"
    printf 'ffmpeg_tarball_sha256=%s\n' "${FFMPEG_SHA256:-d4fcb164028dd3beee5d92c0ac72e46aac6973c75ea12dc14de07bf8f407370a}"
    printf 'ffmpeg_prefix=%s\n' "$(native "$FFMPEG_PREFIX")"
    for lib in libavformat.a libavcodec.a libswscale.a libswresample.a libavutil.a; do
        printf 'ffmpeg_%s_bytes=%s\n' "$lib" "$(size_of "$FFMPEG_PREFIX/lib/$lib")"
        printf 'ffmpeg_%s_sha256=%s\n' "$lib" "$(sha_of "$FFMPEG_PREFIX/lib/$lib")"
    done
    printf '%s_elf_bytes=%s\n' "$name" "$(size_of "$OUT_DIR/$name.elf")"
    printf '%s_elf_sha256=%s\n' "$name" "$(sha_of "$OUT_DIR/$name.elf")"
    printf '%s_oelf_bytes=%s\n' "$name" "$(size_of "$OUT_DIR/$name.oelf")"
    printf '%s_eboot_bytes=%s\n' "$name" "$(size_of "$OUT_DIR/$name.eboot.bin")"
    printf '%s_imports=%s\n' "$name" "$(wc -l < "$OUT_DIR/$name.imports.txt" | tr -d ' \r\n')"
    printf '%s_sce_imports=%s\n' "$name" "$(grep -c '^sce' "$OUT_DIR/$name.imports.txt" || true)"
    printf 'sample_staged=%s\n' "${sample_staged:-no}"
    if [[ -n "${sample_sha:-}" ]]; then
        printf 'sample_sha256=%s\n' "$sample_sha"
    fi
    if [[ "$SKIP_PKG" != "1" ]]; then
        printf 'fake_pkg_validate_ok_checks_total=%s\n' "$pkg_ok_checks_total"
        printf 'fake_pkg=%s\n' "$pkg_file_name"
        printf 'fake_pkg_bytes=%s\n' "$(size_of "$OUT_DIR/$pkg_file_name")"
        printf 'fake_pkg_sha256=%s\n' "$(sha_of "$OUT_DIR/$pkg_file_name")"
        printf 'title_id=DGOD00005\n'
        printf 'content_id=IV0000-DGOD00005_00-DRUNKENGODDESS00\n'
    else
        printf 'fake_pkg_skipped=1\n'
    fi
    printf 'hardware_run=pending (no PS4 console in CI; ELF static link/fake PKG only)\n'
} > "$OUT_DIR/build-info.txt"
STATUS_WRITTEN=1
write_checksums

log "artifacts in $OUT_DIR:"
ls -l "$OUT_DIR"
log "build-info:"
cat "$OUT_DIR/build-info.txt"
log "SHA256SUMS:"
cat "$OUT_DIR/SHA256SUMS.txt"
log "PS4 video decode smoke build complete (console run pending)"
