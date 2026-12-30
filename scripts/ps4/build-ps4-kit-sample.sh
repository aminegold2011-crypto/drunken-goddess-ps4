#!/usr/bin/env bash
# Build and package an upstream ps4-kit sample on a clean, non-seeded sysroot.
#
#   scripts/ps4/build-ps4-kit-sample.sh kit-test            # RADV/Vulkan self-test + benchmarks
#   scripts/ps4/build-ps4-kit-sample.sh mic-test            # CPU-drawn mic test, no GPU stack
#   scripts/ps4/build-ps4-kit-sample.sh d3d9-test           # D3D9-on-Vulkan client
#
# Defaults to PS4_KIT_NETFS=OFF because upstream's default (ON) links libsmb2.a/libnfs.a which are
# only present in the author's seeded sysroot (not published and not built by ps4-kit scripts).
# Use --netfs on only when $PS4_SYSROOT/lib/{libsmb2,libnfs}.a exist.
#
# Options: [--netfs on|off] [--version XX.YY] [--clean] [--out-dir DIR] [--no-package]
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=ps4-kit-env.sh
source "$HERE/ps4-kit-env.sh"

SAMPLE="kit-test"
NETFS="${PS4_KIT_NETFS:-OFF}"
VERSION="00.01"
CLEAN=0
PACKAGE=1
OUTDIR="$PSB/out"

usage() { awk 'NR > 1 && /^#/ { sub(/^# ?/, ""); print; next } NR > 1 { exit }' "$0"; }

while [ $# -gt 0 ]; do
    case "$1" in
        kit-test|mic-test|d3d9-test) SAMPLE="$1"; shift ;;
        --netfs) NETFS="$2"; shift 2 ;;
        --version) VERSION="$2"; shift 2 ;;
        --clean) CLEAN=1; shift ;;
        --out-dir) OUTDIR="$2"; shift 2 ;;
        --no-package) PACKAGE=0; shift ;;
        -h|--help) usage; exit 0 ;;
        *) echo "unknown argument: $1" >&2; usage >&2; exit 2 ;;
    esac
done
case "$NETFS" in on|ON|1) NETFS=ON ;; off|OFF|0) NETFS=OFF ;; *) echo "bad --netfs: $NETFS" >&2; exit 2 ;; esac
case "$VERSION" in [0-9][0-9].[0-9][0-9]) ;; *) echo "--version must look like 00.01" >&2; exit 2 ;; esac

[ -d "$PS4_KIT_DIR/toolchain" ] || { echo "ps4-kit missing at $PS4_KIT_DIR; run scripts/ps4/setup-ps4-kit.sh" >&2; exit 1; }
if [ "$NETFS" = ON ]; then
    for lib in libsmb2.a libnfs.a; do
        [ -f "$PS4_SYSROOT/lib/$lib" ] || {
            echo "--netfs on needs $PS4_SYSROOT/lib/$lib (seeded sysroot only); use --netfs off on a clean runner" >&2
            exit 1
        }
    done
fi

export PS4_KIT="$PS4_KIT_DIR" PSB OPENORBIS PS4_SYSROOT CLANG_VER
# shellcheck disable=SC1091
source "$PS4_KIT_DIR/toolchain/env.sh"
export PATH="$PSB/host-tools/bin:$PATH"
need "clang-$CLANG_VER" cmake ninja python3

case "$SAMPLE" in
    kit-test)
        SAMPLE_DIR="$PS4_KIT_DIR/samples/kit-test"
        TARGET=kit_test
        EXTRA_FLAGS=(-DKIT_TEST_VERSION="$VERSION")
        TITLE_ID=PKIT00001; TITLE="PS4 Kit Test"; LABEL=PS4KITTEST
        PKG_NAME="PS4Kit-Test-v$VERSION.pkg"
        ICON="$SAMPLE_DIR/sce_sys/icon0.png"
        NEED_MESA=1
        ;;
    mic-test)
        SAMPLE_DIR="$PS4_KIT_DIR/samples/mic-test"
        TARGET=mic_test
        EXTRA_FLAGS=(-DMIC_TEST_VERSION="$VERSION")
        TITLE_ID=MICT00001; TITLE="Mic Test"; LABEL=MICTEST000
        PKG_NAME="MicTest-v$VERSION.pkg"
        ICON="$SAMPLE_DIR/sce_sys/icon0.png"
        NEED_MESA=0
        ;;
    d3d9-test)
        SAMPLE_DIR="$PS4_KIT_DIR/samples/d3d9-test"
        TARGET=d3d9_test
        EXTRA_FLAGS=()
        TITLE_ID=DXTD00001; TITLE="D3D9 Test"; LABEL=D3D9TEST
        PKG_NAME="D3D9-Test-v$VERSION.pkg"
        ICON="$PS4_KIT_DIR/samples/kit-test/sce_sys/icon0.png"
        NEED_MESA=1
        ;;
esac

mkdir -p "$PSB/logs" "$OUTDIR" "$PSB/oelf"
B="$PSB/build/$SAMPLE"
[ "$CLEAN" = 1 ] && rm -rf "$B"

if [ "$NEED_MESA" = 1 ] && [ ! -f "$PS4_MESA_BUILD/src/amd/vulkan/libvulkan_radeon.a" ]; then
    echo "-- RADV libraries missing in $PS4_MESA_BUILD; running gpu/build-mesa.sh (this can take ~15 min)"
    bash "$PS4_KIT_DIR/gpu/build-mesa.sh" > "$PSB/logs/mesa-build.log" 2>&1 \
        || { tail -40 "$PSB/logs/mesa-build.log" >&2; exit 1; }
fi

echo "-- configure $SAMPLE (PS4_KIT_NETFS=$NETFS)"
if ! ps4_cmake -S "$SAMPLE_DIR" -B "$B" -G Ninja -DPS4_KIT_NETFS="$NETFS" "${EXTRA_FLAGS[@]}" \
        > "$PSB/logs/$SAMPLE-configure.log" 2>&1; then
    tail -30 "$PSB/logs/$SAMPLE-configure.log" >&2
    exit 1
fi

echo "-- build $SAMPLE"
if ! ninja -C "$B" -j"$JOBS" > "$PSB/logs/$SAMPLE-build.log" 2>&1; then
    grep -E "FAILED|error:|undefined reference|Failed to build FSELF|missing module" \
        "$PSB/logs/$SAMPLE-build.log" | head -30 >&2
    exit 1
fi
[ -x "$B/$TARGET" ] || { echo "missing binary $B/$TARGET" >&2; exit 1; }
[ -f "$B/${TARGET}_eboot/eboot.bin" ] || { echo "missing $B/${TARGET}_eboot/eboot.bin" >&2; exit 1; }
echo "-- built $B/$TARGET and $B/${TARGET}_eboot/eboot.bin"

if [ "$PACKAGE" = 1 ]; then
    STAGE="$B/stage"
    rm -rf "$STAGE"
    mkdir -p "$STAGE/sce_sys"
    cp "$B/${TARGET}_eboot/eboot.bin" "$STAGE/eboot.bin"
    cp "$ICON" "$STAGE/sce_sys/icon0.png"
    PKG="$(NO_RIGHT_SPRX=1 bash "$PS4_KIT_DIR/scripts/make-pkg.sh" \
        "$STAGE" "$TITLE_ID" "$TITLE" "$VERSION" "$LABEL" "$OUTDIR" \
        2> "$PSB/logs/$SAMPLE-pkg.log" | tail -1)"
    [ -f "$PKG" ] || { echo "make-pkg produced no package" >&2; cat "$PSB/logs/$SAMPLE-pkg.log" >&2; exit 1; }
    cp -f "$PKG" "$OUTDIR/$PKG_NAME"
    echo "-- package: $PKG"
    echo "-- copied : $OUTDIR/$PKG_NAME"
fi

cp -f "$B/${TARGET}_eboot/${TARGET}.oelf" "$PSB/oelf/$SAMPLE-v$VERSION.oelf"
cp -f "$B/$TARGET" "$PSB/oelf/$SAMPLE-v$VERSION.elf"
echo "-- sizes/hashes"
ls -l "$B/$TARGET" "$B/${TARGET}_eboot/eboot.bin"
[ "$PACKAGE" = 1 ] && ls -l "$OUTDIR/$PKG_NAME"
sha256sum "$B/$TARGET" "$B/${TARGET}_eboot/eboot.bin" "$OUTDIR/$PKG_NAME" 2>/dev/null || true
