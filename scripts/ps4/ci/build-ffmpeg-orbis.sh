#!/usr/bin/env bash
# Cross-build the pinned FFmpeg 6.1.6 static decode subset for OpenOrbis PS4
# (x86_64-pc-freebsd12-elf) -> libavformat/libavcodec/libswscale/libswresample/
# libavutil. Used by the p63 video decode smoke ELF.
#
# Pinned inputs:
#   FFmpeg 6.1.6  https://ffmpeg.org/releases/ffmpeg-6.1.6.tar.xz
#   SHA-256       d4fcb164028dd3beee5d92c0ac72e46aac6973c75ea12dc14de07bf8f407370a
#   OpenOrbis v0.5.4 toolchain (see install-openorbis-ci.sh)
#
# Environment:
#   OO_PS4_TOOLCHAIN / OPENORBIS_ROOT / PS4_TOOLCHAIN
#                               OpenOrbis root (default /opt/pacbrew/ps4/openorbis)
#   PS4_CLANG, PS4_CXX, PS4_AR, PS4_NM, PS4_RANLIB, PS4_STRIP
#                               host LLVM tools (default clang-18/clang etc.)
#   FFMPEG_ORBIS_PREFIX         install prefix (default $BUILD_ROOT/prefix)
#   FFMPEG_ORBIS_BUILD_ROOT     scratch dir (default $RUNNER_TEMP/dgps4-ffmpeg-orbis)
#   FFMPEG_ORBIS_TARBALL        optional pre-downloaded tarball (still hash-checked)
#   FFMPEG_ORBIS_FORCE=1        rebuild even if a matching install marker exists
#   JOBS                        parallel make jobs
#   NASM                        x86 assembler path (default: nasm on PATH)
#
# Enabled components are deliberately minimal: decoders h264/aac, parsers
# h264/aac, demuxer mov, protocol file, bsf h264_mp4toannexb, swscale and
# swresample. No network, no programs, no shared libraries.
set -euo pipefail

log() { printf '[ffmpeg-orbis] %s\n' "$*"; }
die() {
    printf '[ffmpeg-orbis] ERROR: %s\n' "$*" >&2
    exit 1
}

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../../.." && pwd)"

FFMPEG_VERSION="${FFMPEG_VERSION:-6.1.6}"
FFMPEG_SHA256="${FFMPEG_SHA256:-d4fcb164028dd3beee5d92c0ac72e46aac6973c75ea12dc14de07bf8f407370a}"
FFMPEG_URL="${FFMPEG_URL:-https://ffmpeg.org/releases/ffmpeg-${FFMPEG_VERSION}.tar.xz}"

TOOLCHAIN="${OO_PS4_TOOLCHAIN:-${OPENORBIS_ROOT:-${PS4_TOOLCHAIN:-/opt/pacbrew/ps4/openorbis}}}"
TOOLCHAIN="${TOOLCHAIN%/}"
BUILD_ROOT="${FFMPEG_ORBIS_BUILD_ROOT:-${RUNNER_TEMP:-/tmp}/dgps4-ffmpeg-orbis}"
PREFIX="${FFMPEG_ORBIS_PREFIX:-$BUILD_ROOT/prefix}"
TARBALL="${FFMPEG_ORBIS_TARBALL:-$BUILD_ROOT/ffmpeg-${FFMPEG_VERSION}.tar.xz}"
JOBS="${JOBS:-$(nproc 2>/dev/null || printf '2')}"
FORCE="${FFMPEG_ORBIS_FORCE:-0}"
COMPAT_DIR="$REPO_ROOT/tools/ps4/video_smoke/ffmpeg_compat"

is_msys() {
    case "$(uname -s)" in
        MINGW* | MSYS* | CYGWIN*) return 0 ;;
        *) return 1 ;;
    esac
}

to_posix() {
    if is_msys && command -v cygpath >/dev/null 2>&1; then
        cygpath -u "$1"
    else
        printf '%s\n' "$1"
    fi
}

resolve_tool() {
    local configured="$1"
    shift
    local candidate
    if [[ -n "$configured" ]]; then
        if [[ "$configured" == */* ]]; then
            candidate="$(to_posix "$configured")"
        else
            candidate="$(command -v "$configured" 2>/dev/null || true)"
        fi
        if [[ -n "$candidate" && ! -f "$candidate" && -f "${candidate}.exe" ]]; then
            candidate="${candidate}.exe"
        fi
        [[ -n "$candidate" && -f "$candidate" ]] || die "configured tool not found: $configured"
        printf '%s\n' "$candidate"
        return 0
    fi
    for candidate in "$@"; do
        if candidate="$(command -v "$candidate" 2>/dev/null || true)" && [[ -n "$candidate" ]]; then
            if [[ ! -f "$candidate" && -f "${candidate}.exe" ]]; then
                candidate="${candidate}.exe"
            fi
            printf '%s\n' "$candidate"
            return 0
        fi
    done
    return 1
}

CLANG_BIN="$(resolve_tool "${PS4_CLANG:-}" clang-18 clang)" \
    || die "clang not found (set PS4_CLANG or install clang-18)"
CXX_BIN="$(resolve_tool "${PS4_CXX:-}" clang++-18 clang++)" \
    || die "clang++ not found (set PS4_CXX or install clang++-18)"
AR_BIN="$(resolve_tool "${PS4_AR:-}" llvm-ar-18 llvm-ar ar)" \
    || die "llvm-ar not found (set PS4_AR)"
NM_BIN="$(resolve_tool "${PS4_NM:-}" llvm-nm-18 llvm-nm nm)" \
    || die "llvm-nm not found (set PS4_NM)"
RANLIB_BIN="$(resolve_tool "${PS4_RANLIB:-}" llvm-ranlib-18 llvm-ranlib ranlib)" \
    || die "llvm-ranlib not found (set PS4_RANLIB)"
STRIP_BIN="$(resolve_tool "${PS4_STRIP:-}" llvm-strip-18 llvm-strip strip)" \
    || die "llvm-strip not found (set PS4_STRIP)"
NASM_BIN="$(resolve_tool "${NASM:-}" nasm)" \
    || die "nasm not found (install nasm: apt-get install nasm / pacman -S nasm)"
MAKE_BIN="$(resolve_tool "${MAKE:-}" make)" || die "make not found"
TAR_BIN="$(resolve_tool "${TAR:-}" tar)" || die "tar not found"
CURL_BIN="$(resolve_tool "${CURL:-}" curl wget)" || true
SHA_BIN="$(resolve_tool "${SHA256SUM:-}" sha256sum)" || die "sha256sum not found"

# Make sibling LLVM tools (ld.lld) discoverable for clang -fuse-ld=lld.
LLVM_DIR="$(cd "$(dirname "$CLANG_BIN")" && pwd)"
export PATH="$LLVM_DIR:$PATH"

TOOLCHAIN_POSIX="$(to_posix "$TOOLCHAIN")"
PREFIX_POSIX="$(to_posix "$PREFIX")"
BUILD_ROOT_POSIX="$(to_posix "$BUILD_ROOT")"
TARBALL_POSIX="$(to_posix "$TARBALL")"
COMPAT_POSIX="$(to_posix "$COMPAT_DIR")"

[[ -d "$TOOLCHAIN_POSIX" ]] \
    || die "OpenOrbis toolchain not found at '$TOOLCHAIN'. Run scripts/ps4/ci/install-openorbis-ci.sh or set OO_PS4_TOOLCHAIN/OPENORBIS_ROOT."
for rel in link.x lib/crt1.o lib/libc.a lib/libc++.a lib/libkernel.so include/orbis/libkernel.h; do
    [[ -e "$TOOLCHAIN_POSIX/$rel" ]] || die "OpenOrbis toolchain is missing $rel"
done
[[ -f "$COMPAT_POSIX/sys/sysctl.h" ]] \
    || die "missing committed compat header: $COMPAT_DIR/sys/sysctl.h"

mkdir -p "$BUILD_ROOT_POSIX" "$(dirname "$PREFIX_POSIX")"
LOG_DIR="$BUILD_ROOT_POSIX/logs"
mkdir -p "$LOG_DIR"

have_installed() {
    local lib
    for lib in libavformat.a libavcodec.a libswscale.a libswresample.a libavutil.a; do
        [[ -s "$PREFIX_POSIX/lib/$lib" ]] || return 1
    done
    [[ -s "$PREFIX_POSIX/include/libavcodec/avcodec.h" ]] || return 1
    [[ -s "$PREFIX_POSIX/.dgps4-ffmpeg-orbis-ok" ]] || return 1
}

MARKER_CONTENT="version=${FFMPEG_VERSION}
sha256=${FFMPEG_SHA256}
flags=v1-orbis-freebsd12-static"
if [[ "$FORCE" != "1" ]] && have_installed; then
    if [[ "$(cat "$PREFIX_POSIX/.dgps4-ffmpeg-orbis-ok")" == "$MARKER_CONTENT" ]]; then
        log "reusing verified FFmpeg $FFMPEG_VERSION Orbis build at $PREFIX_POSIX"
        log "FFMPEG_ORBIS_PREFIX=$PREFIX"
        exit 0
    fi
    log "existing prefix marker does not match pinned build; rebuilding"
fi

mkdir -p "$(dirname "$TARBALL_POSIX")"
if [[ ! -s "$TARBALL_POSIX" ]]; then
    [[ -n "$CURL_BIN" ]] || die "curl/wget not found and tarball missing: $TARBALL"
    log "downloading $FFMPEG_URL"
    if [[ "$(basename "$CURL_BIN")" == wget* ]]; then
        "$CURL_BIN" -O "$TARBALL_POSIX" "$FFMPEG_URL"
    else
        "$CURL_BIN" -fL --retry 3 -o "$TARBALL_POSIX" "$FFMPEG_URL"
    fi
else
    log "using existing tarball $TARBALL"
fi

ACTUAL_SHA="$("$SHA_BIN" "$TARBALL_POSIX" | awk '{print $1}')"
if [[ "$ACTUAL_SHA" != "$FFMPEG_SHA256" ]]; then
    die "FFmpeg tarball SHA-256 mismatch: got $ACTUAL_SHA, expected $FFMPEG_SHA256 ($TARBALL)"
fi
log "verified FFmpeg $FFMPEG_VERSION tarball sha256=$ACTUAL_SHA"

SRC_PARENT="$BUILD_ROOT_POSIX/src"
SRC="$SRC_PARENT/ffmpeg-${FFMPEG_VERSION}"
rm -rf "$SRC"
mkdir -p "$SRC_PARENT"
log "extracting $TARBALL"
"$TAR_BIN" -xf "$TARBALL_POSIX" -C "$SRC_PARENT"
[[ -x "$SRC/configure" ]] || die "FFmpeg configure script missing after extract: $SRC"

TARGET="x86_64-pc-freebsd12-elf"
SYSFLAGS="--target=$TARGET -I$COMPAT_POSIX -isysroot $TOOLCHAIN_POSIX -isystem $TOOLCHAIN_POSIX/include -fPIC -D_GNU_SOURCE -O2 -ffunction-sections -fdata-sections"
LDFLAGS="--target=$TARGET -fuse-ld=lld -nostdlib -Wl,--script=$TOOLCHAIN_POSIX/link.x -Wl,-pie -L$TOOLCHAIN_POSIX/lib $TOOLCHAIN_POSIX/lib/crt1.o -lc -lkernel -lc++"

log "configuring FFmpeg $FFMPEG_VERSION ($TARGET) with $CLANG_BIN"
cd "$SRC"
if ! "$SRC/configure" \
    --prefix="$PREFIX_POSIX" \
    --cc="$CLANG_BIN" \
    --cxx="$CXX_BIN" \
    --ar="$AR_BIN" \
    --nm="$NM_BIN" \
    --ranlib="$RANLIB_BIN" \
    --strip="$STRIP_BIN" \
    --enable-cross-compile \
    --arch=x86_64 \
    --target-os=freebsd \
    --extra-cflags="$SYSFLAGS" \
    --extra-cxxflags="$SYSFLAGS" \
    --extra-ldflags="$LDFLAGS" \
    --pkg-config=false \
    --disable-everything \
    --disable-network \
    --disable-autodetect \
    --disable-programs \
    --disable-doc \
    --disable-debug \
    --disable-shared \
    --enable-static \
    --enable-asm \
    --enable-x86asm \
    --x86asmexe="$NASM_BIN" \
    --enable-pthreads \
    --disable-iconv \
    --disable-xlib \
    --disable-zlib \
    --disable-bzlib \
    --disable-lzma \
    --disable-sdl2 \
    --disable-avdevice \
    --disable-avfilter \
    --disable-postproc \
    --disable-filters \
    --disable-devices \
    --disable-protocols \
    --enable-protocol=file \
    --enable-avformat \
    --enable-avcodec \
    --enable-swscale \
    --enable-swresample \
    --enable-decoder=h264,aac \
    --enable-parser=h264,aac \
    --enable-demuxer=mov \
    --enable-bsf=h264_mp4toannexb \
    > "$LOG_DIR/ffmpeg-configure.log" 2>&1; then
    tail -40 "$LOG_DIR/ffmpeg-configure.log" >&2 || true
    die "FFmpeg configure failed (log: $LOG_DIR/ffmpeg-configure.log)"
fi
log "configure OK; building with $JOBS jobs"
if ! "$MAKE_BIN" -j"$JOBS" > "$LOG_DIR/ffmpeg-build.log" 2>&1; then
    tail -60 "$LOG_DIR/ffmpeg-build.log" >&2 || true
    die "FFmpeg build failed (log: $LOG_DIR/ffmpeg-build.log)"
fi
if ! "$MAKE_BIN" install > "$LOG_DIR/ffmpeg-install.log" 2>&1; then
    tail -40 "$LOG_DIR/ffmpeg-install.log" >&2 || true
    die "FFmpeg install failed (log: $LOG_DIR/ffmpeg-install.log)"
fi

# Component and symbol verification against the configured headers and libs.
for needle in \
    "CONFIG_H264_DECODER 1" \
    "CONFIG_AAC_DECODER 1" \
    "CONFIG_H264_PARSER 1" \
    "CONFIG_AAC_PARSER 1" \
    "CONFIG_MOV_DEMUXER 1" \
    "CONFIG_FILE_PROTOCOL 1" \
    "CONFIG_H264_MP4TOANNEXB_BSF 1"; do
    grep -q "^#define $needle$" config_components.h \
        || die "FFmpeg config_components.h is missing '$needle'"
done
for needle in "CONFIG_SWRESAMPLE 1" "CONFIG_SWSCALE 1"; do
    grep -q "^#define $needle$" config.h \
        || die "FFmpeg config.h is missing '$needle'"
done
# Note: consume all nm output (no grep -q) so pipefail does not trip on
# SIGPIPE when the matching symbol appears early in a large archive.
"$NM_BIN" "$PREFIX_POSIX/lib/libavcodec.a" 2>/dev/null > "$LOG_DIR/libavcodec.nm.txt"
"$NM_BIN" "$PREFIX_POSIX/lib/libavformat.a" 2>/dev/null > "$LOG_DIR/libavformat.nm.txt"
for sym in ff_h264_decoder ff_aac_decoder avcodec_send_packet; do
    grep -E " ${sym}\$" "$LOG_DIR/libavcodec.nm.txt" > /dev/null \
        || die "libavcodec.a is missing expected symbol $sym"
done
for sym in ff_h264_parser ff_aac_parser; do
    grep -E " ${sym}\$" "$LOG_DIR/libavcodec.nm.txt" > /dev/null \
        || die "libavcodec.a is missing expected parser symbol $sym"
done
grep -E ' ff_mov_demuxer$' "$LOG_DIR/libavformat.nm.txt" > /dev/null \
    || die "libavformat.a is missing ff_mov_demuxer"
grep -E ' ff_h264_mp4toannexb_bsf$' "$LOG_DIR/libavcodec.nm.txt" > /dev/null \
    || die "libavcodec.a is missing ff_h264_mp4toannexb_bsf"

for lib in libavformat.a libavcodec.a libswscale.a libswresample.a libavutil.a; do
    [[ -s "$PREFIX_POSIX/lib/$lib" ]] || die "missing built library $PREFIX/lib/$lib"
done

{
    printf 'ffmpeg_version=%s\n' "$FFMPEG_VERSION"
    printf 'ffmpeg_url=%s\n' "$FFMPEG_URL"
    printf 'ffmpeg_tarball_sha256=%s\n' "$ACTUAL_SHA"
    printf 'target=%s\n' "$TARGET"
    printf 'toolchain=%s\n' "$TOOLCHAIN"
    printf 'openorbis_version=%s\n' "${OPENORBIS_VERSION:-v0.5.4}"
    printf 'compiler=%s\n' "$("$CLANG_BIN" --version | sed -n '1p')"
    printf 'assembler=%s\n' "$("$NASM_BIN" -v | sed -n '1p')"
    printf 'enabled_decoders=h264,aac\n'
    printf 'enabled_parsers=h264,aac\n'
    printf 'enabled_demuxers=mov\n'
    printf 'enabled_protocols=file\n'
    printf 'enabled_bsfs=h264_mp4toannexb\n'
    printf 'configure_flags=--disable-everything --disable-network --disable-autodetect --disable-programs --disable-doc --disable-debug --disable-shared --enable-static --enable-asm --enable-x86asm --enable-pthreads --disable-avdevice --disable-avfilter --disable-postproc --disable-filters --disable-devices --disable-protocols --enable-protocol=file --enable-avformat --enable-avcodec --enable-swscale --enable-swresample --enable-decoder=h264,aac --enable-parser=h264,aac --enable-demuxer=mov --enable-bsf=h264_mp4toannexb\n'
    for lib in libavformat.a libavcodec.a libswscale.a libswresample.a libavutil.a; do
        printf '%s_bytes=%s\n' "$lib" "$(wc -c < "$PREFIX_POSIX/lib/$lib" | tr -d ' \r\n')"
        printf '%s_sha256=%s\n' "$lib" "$("$SHA_BIN" "$PREFIX_POSIX/lib/$lib" | awk '{print $1}')"
    done
} > "$PREFIX_POSIX/build-info.txt"
printf '%s\n' "$MARKER_CONTENT" > "$PREFIX_POSIX/.dgps4-ffmpeg-orbis-ok"
cp "$PREFIX_POSIX/build-info.txt" "$LOG_DIR/../ffmpeg-orbis-build-info.txt" 2>/dev/null || true
log "installed Orbis FFmpeg static libs under $PREFIX"
log "FFMPEG_ORBIS_PREFIX=$PREFIX"
cat "$PREFIX_POSIX/build-info.txt"
