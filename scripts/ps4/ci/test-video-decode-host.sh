#!/usr/bin/env bash
# Host-side real H.264/AAC decode test for task p63.
#
# Builds (or reuses) the same pinned FFmpeg 6.1.6 decode subset used by the
# Orbis smoke ELF, compiles tools/ps4/video_smoke/video_smoke_host_test.cpp
# against the exact dg_video smoke decode core (src/video/ps4/
# video_smoke_decode.cpp + video_convert + Ps4AudioOutClock), and runs it on:
#   * PS4_VIDEO_SMOKE_SAMPLES_DIR: every *.mp4 in a directory of prepared
#     uniform720 samples (1280x720 expected). A case whose only failure is
#     stage=audio_silence (source AAC track is silent, e.g. movie_00) is
#     rerun with --allow-silent-audio and reported in the log.
#   * PS4_VIDEO_SMOKE_SAMPLE: one MP4; PS4_VIDEO_SMOKE_SAMPLE_ARGS may pass
#     extra verifier flags (for example "--expect-width 1320 --expect-height
#     600 --allow-silent-audio" for an original extracted movie).
#   * neither set: synthesize a short H.264 High + AAC stereo 48 kHz MP4 with
#     the host ffmpeg CLI (needs libx264 + aac; installed in CI) and run the
#     verifier on it (640x360, --expect-audio). This is a decode-path smoke
#     only; original-game-sample evidence is captured by supplying the
#     prepared samples directory (never committed to git).
#
# Environment:
#   FFMPEG_HOST_PREFIX        existing host FFmpeg 6.1.6 static prefix (include/ + lib/)
#   FFMPEG_HOST_TARBALL       optional pre-downloaded ffmpeg-6.1.6.tar.xz
#   FFMPEG_VERSION/SHA256/URL pinned source tarball (defaults below)
#   PS4_VIDEO_SMOKE_OUT_DIR   log output dir (default ./artifacts/video-host)
#   PS4_VIDEO_SMOKE_BUILD_ROOT scratch dir (default $RUNNER_TEMP/dgps4-video-host)
#   PS4_VIDEO_SMOKE_SAMPLE / PS4_VIDEO_SMOKE_SAMPLES_DIR / PS4_VIDEO_SMOKE_SAMPLE_ARGS
#   FFMPEG_CLI                host ffmpeg binary for the synthetic clip (default ffmpeg)
#   CC / CXX / AR / NM / RANLIB / STRIP host compiler tools (default gcc/g++ ...)
#   JOBS                      parallel make jobs
#
# Exit code 0 when every case prints DG_VIDEO_HOST_DECODE_PASS; 1 otherwise.
set -euo pipefail

log() { printf '[video-host] %s\n' "$*"; }
die() {
    printf '[video-host] ERROR: %s\n' "$*" >&2
    exit 1
}

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../../.." && pwd)"

FFMPEG_VERSION="${FFMPEG_VERSION:-6.1.6}"
FFMPEG_SHA256="${FFMPEG_SHA256:-d4fcb164028dd3beee5d92c0ac72e46aac6973c75ea12dc14de07bf8f407370a}"
FFMPEG_URL="${FFMPEG_URL:-https://ffmpeg.org/releases/ffmpeg-${FFMPEG_VERSION}.tar.xz}"

BUILD_ROOT="${PS4_VIDEO_SMOKE_BUILD_ROOT:-${RUNNER_TEMP:-/tmp}/dgps4-video-host}"
OUT_DIR="${PS4_VIDEO_SMOKE_OUT_DIR:-$PWD/artifacts/video-host}"
JOBS="${JOBS:-$(nproc 2>/dev/null || printf '2')}"
SAMPLE="${PS4_VIDEO_SMOKE_SAMPLE:-}"
SAMPLES_DIR="${PS4_VIDEO_SMOKE_SAMPLES_DIR:-}"
SAMPLE_ARGS="${PS4_VIDEO_SMOKE_SAMPLE_ARGS:-}"
FFMPEG_HOST_PREFIX="${FFMPEG_HOST_PREFIX:-}"
FFMPEG_HOST_TARBALL="${FFMPEG_HOST_TARBALL:-}"
FFMPEG_CLI="${FFMPEG_CLI:-ffmpeg}"

case "$(uname -s)" in
    MINGW* | MSYS* | CYGWIN*) PLATFORM=windows ;;
    Darwin) PLATFORM=macos ;;
    *) PLATFORM=linux ;;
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
    local name="$1"
    local candidate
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
    local configured="$1"
    shift
    if [[ -n "$configured" ]]; then
        resolve_tool "$configured" || die "configured host tool not found: $configured"
    else
        pick_tool "$@" || die "required host tool not found on PATH: $*"
    fi
}

CC_BIN="$(choose_tool "${CC:-}" gcc clang)"
CXX_BIN="$(choose_tool "${CXX:-}" g++ clang++ c++)"
AR_BIN="$(choose_tool "${AR:-}" ar llvm-ar)"
NM_BIN="$(choose_tool "${NM:-}" nm llvm-nm)"
RANLIB_BIN="$(choose_tool "${RANLIB:-}" ranlib llvm-ranlib)"
STRIP_BIN="$(choose_tool "${STRIP:-}" strip llvm-strip)"
# Make sibling compiler tools (as/ld) discoverable when CC/CXX are configured
# with absolute paths outside PATH (e.g. MinGW rtools under MSYS bash).
for _tool in "$CC_BIN" "$CXX_BIN" "$AR_BIN" "$NM_BIN" "$RANLIB_BIN" "$STRIP_BIN"; do
    _dir="$(cd "$(dirname "$_tool")" && pwd)"
    case ":$PATH:" in
        *":$_dir:"*) ;;
        *) PATH="$_dir:$PATH" ;;
    esac
done
export PATH
MAKE_BIN="$(choose_tool "${MAKE:-}" make)"
TAR_BIN="$(choose_tool "${TAR:-}" tar)"
SHA_BIN="$(choose_tool "${SHA256SUM:-}" sha256sum shasum)" || die "sha256sum/shasum not found"
if [[ "$(basename "$SHA_BIN")" == shasum* ]]; then
    sha_of() { "$SHA_BIN" -a 256 "$1" | awk '{print $1}'; }
else
    sha_of() { "$SHA_BIN" "$1" | awk '{print $1}' | tr -d '\r'; }
fi
CURL_BIN="$(pick_tool curl wget || true)"

[[ -n "$BUILD_ROOT" && "$BUILD_ROOT" != "/" ]] || die "PS4_VIDEO_SMOKE_BUILD_ROOT must be a non-root directory"
[[ -n "$OUT_DIR" && "$OUT_DIR" != "/" ]] || die "PS4_VIDEO_SMOKE_OUT_DIR must be a non-root directory"
rm -rf "$OUT_DIR"
mkdir -p "$BUILD_ROOT" "$OUT_DIR"

# 1. Host FFmpeg 6.1.6 static decode subset --------------------------------
if [[ -z "$FFMPEG_HOST_PREFIX" ]]; then
    FFMPEG_HOST_PREFIX="$BUILD_ROOT/ffmpeg-host/prefix"
    FFMPEG_BUILD="$BUILD_ROOT/ffmpeg-host"
    HOST_MARKER="$FFMPEG_HOST_PREFIX/.dgps4-ffmpeg-host-ok"
    HOST_MARKER_CONTENT="version=$FFMPEG_VERSION
sha256=$FFMPEG_SHA256
flags=v1-host-static"
    host_ready=0
    if [[ -s "$FFMPEG_HOST_PREFIX/lib/libavcodec.a" && -s "$FFMPEG_HOST_PREFIX/lib/libavformat.a" \
        && -s "$FFMPEG_HOST_PREFIX/lib/libswscale.a" && -s "$FFMPEG_HOST_PREFIX/lib/libswresample.a" \
        && -s "$FFMPEG_HOST_PREFIX/lib/libavutil.a" && -s "$FFMPEG_HOST_PREFIX/include/libavcodec/avcodec.h" \
        && -f "$HOST_MARKER" && "$(cat "$HOST_MARKER")" == "$HOST_MARKER_CONTENT" ]]; then
        host_ready=1
        log "reusing verified host FFmpeg $FFMPEG_VERSION at $FFMPEG_HOST_PREFIX"
    fi
    if [[ "$host_ready" != 1 ]]; then
        TARBALL="${FFMPEG_HOST_TARBALL:-$FFMPEG_BUILD/ffmpeg-${FFMPEG_VERSION}.tar.xz}"
        mkdir -p "$(dirname "$TARBALL")"
        if [[ ! -s "$TARBALL" ]]; then
            [[ -n "$CURL_BIN" ]] || die "curl/wget not found and tarball missing: $TARBALL"
            log "downloading $FFMPEG_URL"
            if [[ "$(basename "$CURL_BIN")" == wget* ]]; then
                "$CURL_BIN" -O "$TARBALL" "$FFMPEG_URL"
            else
                "$CURL_BIN" -fL --retry 3 -o "$TARBALL" "$FFMPEG_URL"
            fi
        fi
        ACTUAL_SHA="$(sha_of "$TARBALL")"
        [[ "$ACTUAL_SHA" == "$FFMPEG_SHA256" ]] \
            || die "FFmpeg tarball SHA-256 mismatch: got $ACTUAL_SHA expected $FFMPEG_SHA256 ($TARBALL)"
        log "host-building FFmpeg $FFMPEG_VERSION subset (sha256 verified)"
        SRC_PARENT="$FFMPEG_BUILD/src"
        SRC="$SRC_PARENT/ffmpeg-${FFMPEG_VERSION}"
        rm -rf "$SRC"
        mkdir -p "$SRC_PARENT"
        "$TAR_BIN" -xf "$TARBALL" -C "$SRC_PARENT"
        [[ -x "$SRC/configure" ]] || die "FFmpeg configure missing after extract: $SRC"
        mkdir -p "$FFMPEG_BUILD/logs"
        CONFIG_ARGS=(
            --prefix="$FFMPEG_HOST_PREFIX"
            --cc="$CC_BIN" --cxx="$CXX_BIN" --ar="$AR_BIN" --nm="$NM_BIN"
            --ranlib="$RANLIB_BIN" --strip="$STRIP_BIN"
            --pkg-config=false
            --disable-everything --disable-network --disable-autodetect
            --disable-programs --disable-doc --disable-debug
            --disable-shared --enable-static --disable-asm
            --disable-iconv --disable-xlib --disable-zlib --disable-bzlib
            --disable-lzma --disable-sdl2
            --disable-avdevice --disable-avfilter --disable-postproc
            --disable-filters --disable-devices
            --disable-protocols --enable-protocol=file
            --enable-avformat --enable-avcodec --enable-swscale --enable-swresample
            --enable-decoder=h264,aac --enable-parser=h264,aac
            --enable-demuxer=mov --enable-bsf=h264_mp4toannexb
        )
        if [[ "$PLATFORM" == windows ]]; then
            CONFIG_ARGS+=(--enable-cross-compile --arch=x86_64 --target-os=mingw32)
        fi
        (cd "$SRC" && ./configure "${CONFIG_ARGS[@]}") \
            > "$FFMPEG_BUILD/logs/ffmpeg-configure.log" 2>&1 \
            || { tail -40 "$FFMPEG_BUILD/logs/ffmpeg-configure.log" >&2 || true; die "host FFmpeg configure failed"; }
        (cd "$SRC" && "$MAKE_BIN" -j"$JOBS") \
            > "$FFMPEG_BUILD/logs/ffmpeg-build.log" 2>&1 \
            || { tail -60 "$FFMPEG_BUILD/logs/ffmpeg-build.log" >&2 || true; die "host FFmpeg build failed"; }
        (cd "$SRC" && "$MAKE_BIN" install) \
            > "$FFMPEG_BUILD/logs/ffmpeg-install.log" 2>&1 \
            || { tail -40 "$FFMPEG_BUILD/logs/ffmpeg-install.log" >&2 || true; die "host FFmpeg install failed"; }
        for lib in libavformat.a libavcodec.a libswscale.a libswresample.a libavutil.a; do
            [[ -s "$FFMPEG_HOST_PREFIX/lib/$lib" ]] || die "host FFmpeg build missing $lib"
        done
        printf '%s\n' "$HOST_MARKER_CONTENT" > "$HOST_MARKER"
        log "built host FFmpeg $FFMPEG_VERSION at $FFMPEG_HOST_PREFIX"
    fi
else
    for lib in libavformat.a libavcodec.a libswscale.a libswresample.a libavutil.a; do
        [[ -s "$FFMPEG_HOST_PREFIX/lib/$lib" ]] || die "FFMPEG_HOST_PREFIX missing lib/$lib"
    done
    [[ -s "$FFMPEG_HOST_PREFIX/include/libavcodec/avcodec.h" ]] \
        || die "FFMPEG_HOST_PREFIX missing include/libavcodec/avcodec.h"
    log "using supplied host FFmpeg prefix $FFMPEG_HOST_PREFIX"
fi

# 2. Compile host verifier against the shared decode core ------------------
TEST_BIN="$BUILD_ROOT/video_smoke_host_test"
if [[ "$PLATFORM" == windows ]]; then
    TEST_BIN="${TEST_BIN}.exe"
fi
SOURCES=(
    "$REPO_ROOT/src/video/ps4/video_smoke_decode.cpp"
    "$REPO_ROOT/src/video/video_convert.cpp"
    "$REPO_ROOT/src/video/video_types.cpp"
    "$REPO_ROOT/src/video/ps4_audio_clock.cpp"
    "$REPO_ROOT/src/video/audio_clock.cpp"
    "$REPO_ROOT/tools/ps4/video_smoke/video_smoke_host_test.cpp"
)
LINK_LIBS=(
    "-L$FFMPEG_HOST_PREFIX/lib"
    -lavformat -lavcodec -lswscale -lswresample -lavutil
)
case "$PLATFORM" in
    windows) LINK_LIBS+=(-lbcrypt -lm -lpthread) ;;
    macos) LINK_LIBS+=(-lm -lpthread) ;;
    *) LINK_LIBS+=(-lm -lpthread -ldl) ;;
esac
log "compiling video_smoke_host_test ($("$CXX_BIN" --version | sed -n '1p'))"
"$CXX_BIN" -std=c++17 -O2 -Wall -Wextra \
    -I"$REPO_ROOT/src" -I"$REPO_ROOT/src/video" -I"$FFMPEG_HOST_PREFIX/include" \
    "${SOURCES[@]}" "${LINK_LIBS[@]}" -o "$TEST_BIN" \
    > "$OUT_DIR/compile.log" 2>&1 \
    || { tail -40 "$OUT_DIR/compile.log" >&2 || true; die "host verifier compile failed"; }
[[ -s "$TEST_BIN" ]] || die "host verifier binary missing: $TEST_BIN"

# 3. Run decode cases -------------------------------------------------------
failures=0
passes=0
SUMMARY="$OUT_DIR/host-test-summary.txt"
: > "$SUMMARY"
{
    printf 'host=%s\n' "$(uname -srm)"
    printf 'compiler=%s\n' "$("$CXX_BIN" --version | sed -n '1p')"
    printf 'ffmpeg_version=%s\n' "$FFMPEG_VERSION"
    printf 'ffmpeg_tarball_sha256=%s\n' "$FFMPEG_SHA256"
    printf 'ffmpeg_host_prefix=%s\n' "$(native "$FFMPEG_HOST_PREFIX")"
    for lib in libavcodec.a libavformat.a libswscale.a libswresample.a libavutil.a; do
        printf 'ffmpeg_host_%s_sha256=%s\n' "$lib" "$(sha_of "$FFMPEG_HOST_PREFIX/lib/$lib")"
    done
    printf 'verifier_sha256=%s\n' "$(sha_of "$TEST_BIN")"
    printf 'verifier_bytes=%s\n' "$(wc -c < "$TEST_BIN" | tr -d ' \r\n')"
} >> "$SUMMARY"

safe_name() {
    printf '%s' "$1" | sed 's/[^A-Za-z0-9._-]/_/g'
}

run_case() {
    local label="$1"
    local allow_silent_retry="$2"
    local video_path="$3"
    shift 3
    local base safe logfile rc=0
    base="$(basename "$video_path")"
    safe="$(safe_name "${base%.*}")"
    logfile="$OUT_DIR/case-${safe}.log"
    log "case $label: $base $*"
    set +e
    "$TEST_BIN" --video "$video_path" "$@" 2>&1 | tee "$logfile"
    rc=${PIPESTATUS[0]}
    set -e
    if [[ "$rc" -ne 0 && "$allow_silent_retry" == 1 ]] && grep -q 'stage=audio_silence' "$logfile"; then
        log "case $label: source AAC track is silent; retrying with --allow-silent-audio"
        {
            printf '\n# retry: source AAC track is silent, rerun with --allow-silent-audio\n'
        } >> "$logfile"
        set +e
        "$TEST_BIN" --video "$video_path" "$@" --allow-silent-audio 2>&1 | tee -a "$logfile"
        rc=${PIPESTATUS[0]}
        set -e
    fi
    local status=fail
    if [[ "$rc" -eq 0 ]] && grep -q '^DG_VIDEO_HOST_DECODE_PASS ' "$logfile"; then
        status=pass
        passes=$((passes + 1))
    else
        failures=$((failures + 1))
    fi
    {
        printf 'case=%s status=%s video=%s sha256=%s log=%s rc=%s\n' \
            "$label" "$status" "$video_path" "$(sha_of "$video_path")" "$(basename "$logfile")" "$rc"
        grep -E '^(DG_VIDEO_HOST_DECODE_(OPEN|FRAME|VIDEO|AUDIO|NOTE|PASS|FAIL) )' "$logfile" || true
    } >> "$SUMMARY"
    [[ "$status" == pass ]]
}

if [[ -n "$SAMPLES_DIR" ]]; then
    [[ -d "$SAMPLES_DIR" ]] || die "PS4_VIDEO_SMOKE_SAMPLES_DIR not found: $SAMPLES_DIR"
    mapfile -t SAMPLE_FILES < <(find "$SAMPLES_DIR" -maxdepth 1 -type f -name '*.mp4' | LC_ALL=C sort)
    [[ "${#SAMPLE_FILES[@]}" -gt 0 ]] || die "no *.mp4 samples in $SAMPLES_DIR"
    for f in "${SAMPLE_FILES[@]}"; do
        run_case "sample" 1 "$f" || true
    done
elif [[ -n "$SAMPLE" ]]; then
    [[ -s "$SAMPLE" ]] || die "PS4_VIDEO_SMOKE_SAMPLE not found or empty: $SAMPLE"
    # shellcheck disable=SC2086
    run_case "sample" 0 "$SAMPLE" $SAMPLE_ARGS || true
else
    FFMPEG_BIN="$(resolve_tool "$FFMPEG_CLI" || true)"
    [[ -n "$FFMPEG_BIN" ]] \
        || die "no sample supplied and host ffmpeg CLI not found; set PS4_VIDEO_SMOKE_SAMPLE(S_DIR) or install ffmpeg (libx264+aac)"
    SYNTH="$BUILD_ROOT/synthetic_smoke.mp4"
    log "no sample supplied; synthesizing 640x360 H.264 High + AAC 48 kHz test clip with $FFMPEG_BIN"
    "$FFMPEG_BIN" -hide_banner -loglevel error -y \
        -f lavfi -i "testsrc2=size=640x360:rate=24:duration=1" \
        -f lavfi -i "sine=frequency=440:sample_rate=48000:duration=1" \
        -c:v libx264 -preset veryfast -pix_fmt yuv420p -profile:v high -g 24 -bf 2 \
        -c:a aac -b:a 128k -ar 48000 -ac 2 -movflags +faststart "$SYNTH" \
        > "$OUT_DIR/synthetic-clip.log" 2>&1 \
        || { tail -20 "$OUT_DIR/synthetic-clip.log" >&2 || true; die "failed to synthesize test clip (need ffmpeg with libx264+aac)"; }
    run_case "synthetic" 0 "$SYNTH" --expect-width 640 --expect-height 360 --expect-audio || true
fi

printf 'cases_pass=%s\n' "$passes" >> "$SUMMARY"
printf 'cases_fail=%s\n' "$failures" >> "$SUMMARY"

# Checksums for the logs + summary keep artifacts auditable when uploaded.
(
    cd "$OUT_DIR"
    : > SHA256SUMS.txt
    while IFS= read -r rel; do
        printf '%s *%s\n' "$(sha_of "$rel")" "$rel" >> SHA256SUMS.txt
    done < <(find . -maxdepth 1 -type f ! -name 'SHA256SUMS.txt' -printf '%f\n' | LC_ALL=C sort)
)

log "cases passed=$passes failed=$failures; summary: $OUT_DIR/host-test-summary.txt"
cat "$SUMMARY"
if [[ "$failures" -ne 0 || "$passes" -eq 0 ]]; then
    die "one or more host decode cases failed"
fi
log "DG_VIDEO_HOST_TEST_PASS cases=$passes"
