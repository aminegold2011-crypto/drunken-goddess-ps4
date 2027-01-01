#!/usr/bin/env bash
# Build PS4 hello_world / graphics (first-frame) samples from the verified
# OpenOrbis toolchain for CI and collect ELF/OELF artifacts.
#
# Environment:
#   OO_PS4_TOOLCHAIN  installed OpenOrbis root (default: $OPENORBIS_ROOT or /opt/pacbrew/ps4/openorbis)
#   PS4_OUT_DIR       artifact output directory (default: ./artifacts)
#   PS4_SAMPLES       space-separated samples (default: "hello_world graphics")
#   PS4_CLANG         C compiler (default: clang-18)
#   PS4_CXX           C++ compiler (default: clang++-18)
#   PS4_LD            linker (default: ld.lld-18)
#   PS4_JOBS          parallel make jobs (default: nproc)
#   PS4_BUILD_ROOT    scratch build root (default: $RUNNER_TEMP/dgps4-ps4-samples)
#
# The Makefile target eboot.bin is built instead of the default PKG target, so
# PkgTool.Core (.NET/ICU) is not required. It still runs ld.lld and create-fself
# and yields <sample>.elf, <sample>.oelf and eboot.bin (fake SELF wrapper).
# Samples are copied into a scratch directory together with a sibling _common/
# because each Makefile expects the project directory basename to match its
# PROJDIR and main.cpp includes ../../_common/*.h relative to the sample tree.
set -euo pipefail

TOOLCHAIN="${OO_PS4_TOOLCHAIN:-${OPENORBIS_ROOT:-/opt/pacbrew/ps4/openorbis}}"
TOOLCHAIN="${TOOLCHAIN%/}"
# The upstream sample Makefiles read OO_PS4_TOOLCHAIN, not a make override.
export OO_PS4_TOOLCHAIN="$TOOLCHAIN"
OUT_DIR="${PS4_OUT_DIR:-$PWD/artifacts}"
SAMPLES="${PS4_SAMPLES:-hello_world graphics}"
CLANG_BIN="${PS4_CLANG:-clang-18}"
CXX_BIN="${PS4_CXX:-clang++-18}"
LD_BIN="${PS4_LD:-ld.lld-18}"
JOBS="${PS4_JOBS:-$(nproc 2>/dev/null || printf '2')}"
BUILD_ROOT="${PS4_BUILD_ROOT:-${RUNNER_TEMP:-/tmp}/dgps4-ps4-samples}"

log() { printf '[ps4-samples] %s\n' "$*"; }
die() {
    printf '[ps4-samples] ERROR: %s\n' "$*" >&2
    exit 1
}

[[ -d "$TOOLCHAIN" ]] \
    || die "OpenOrbis toolchain not found at '$TOOLCHAIN'. Run scripts/ps4/ci/install-openorbis-ci.sh first or set OO_PS4_TOOLCHAIN."
for rel in \
    "link.x" \
    "lib/crt1.o" \
    "lib/libc.a" \
    "lib/libc++.a" \
    "bin/linux/create-fself" \
    "bin/linux/readoelf" \
    "samples/_common/log.h"; do
    [[ -s "$TOOLCHAIN/$rel" ]] || die "OpenOrbis toolchain is missing '$rel' under $TOOLCHAIN"
done

for tool in "$CLANG_BIN" "$CXX_BIN" "$LD_BIN" make readelf; do
    command -v "$tool" >/dev/null 2>&1 \
        || die "required host tool not found on PATH: $tool (Ubuntu setup: sudo apt-get install -y clang-18 lld-18; readelf is in binutils)"
done

[[ -n "$OUT_DIR" && "$OUT_DIR" != "/" ]] \
    || die "PS4_OUT_DIR must be a non-root directory (got '$OUT_DIR')"
[[ -n "$BUILD_ROOT" && "$BUILD_ROOT" != "/" ]] \
    || die "PS4_BUILD_ROOT must be a non-root directory (got '$BUILD_ROOT')"
[[ -n "${SAMPLES// /}" ]] || die "PS4_SAMPLES is empty"
for sample in $SAMPLES; do
    case "$sample" in
        hello_world | graphics) ;;
        *) die "unsupported sample '$sample' (allowed: hello_world graphics)" ;;
    esac
done

rm -rf "$BUILD_ROOT" "$OUT_DIR"
mkdir -p "$BUILD_ROOT" "$OUT_DIR"
cp -R "$TOOLCHAIN/samples/_common" "$BUILD_ROOT/_common"

built=""
for sample in $SAMPLES; do
    src="$TOOLCHAIN/samples/$sample"
    [[ -f "$src/Makefile" ]] || die "sample Makefile missing: $src/Makefile"
    cp -R "$src" "$BUILD_ROOT/$sample"
    log "building $sample (CC=$CLANG_BIN CXX=$CXX_BIN LD=$LD_BIN JOBS=$JOBS)"
    # eboot.bin target = link .elf + create-fself .oelf/eboot.bin; no PkgTool.Core.
    make -C "$BUILD_ROOT/$sample" -j"$JOBS" \
        CC="$CLANG_BIN" CCX="$CXX_BIN" LD="$LD_BIN" \
        OO_PS4_TOOLCHAIN="$TOOLCHAIN" \
        eboot.bin

    elf="$BUILD_ROOT/$sample/$sample/x64/Debug/$sample.elf"
    oelf="$BUILD_ROOT/$sample/$sample/x64/Debug/$sample.oelf"
    eboot="$BUILD_ROOT/$sample/eboot.bin"
    for f in "$elf" "$oelf" "$eboot"; do
        [[ -s "$f" ]] || die "expected build output missing or empty: $f"
    done

    magic_of() { od -An -tx1 -N4 "$1" | tr -d ' \n'; }
    [[ "$(magic_of "$elf")" == "7f454c46" ]] \
        || die "$elf does not have ELF magic (7f454c46)"
    [[ "$(magic_of "$oelf")" == "7f454c46" ]] \
        || die "$oelf does not have ELF magic (7f454c46)"
    [[ "$(magic_of "$eboot")" == "4f153d1d" ]] \
        || die "$eboot does not have PS4 SELF/FSElf magic (4f153d1d)"

    readelf -h "$elf" > "$OUT_DIR/$sample.readelf-header.txt" \
        || die "readelf failed to parse $elf"
    grep -q 'ELF64' "$OUT_DIR/$sample.readelf-header.txt" \
        || die "$elf is not an ELF64 file"
    "$TOOLCHAIN/bin/linux/readoelf" -h "$oelf" > "$OUT_DIR/$sample.oelf-header.txt" \
        || die "readoelf failed to parse $oelf"
    grep -q 'SCE Executable' "$OUT_DIR/$sample.oelf-header.txt" \
        || die "$oelf header does not report an SCE Executable type"
    grep -q 'EM_X86_64' "$OUT_DIR/$sample.oelf-header.txt" \
        || die "$oelf header does not report EM_X86_64"

    cp "$elf" "$OUT_DIR/$sample.elf"
    cp "$oelf" "$OUT_DIR/$sample.oelf"
    cp "$eboot" "$OUT_DIR/$sample.eboot.bin"
    built="$built $sample"
done
built="${built# }"

compiler_line="$("$CLANG_BIN" --version | sed -n '1p')"
linker_line="$("$LD_BIN" --version | sed -n '1p')"
host_line="$(uname -srm)"

{
    if [[ -f "$TOOLCHAIN/.dgps4-openorbis-ci" ]]; then
        cat "$TOOLCHAIN/.dgps4-openorbis-ci"
    else
        printf 'openorbis_version=%s\n' "${OPENORBIS_VERSION:-unknown}"
        printf 'openorbis_sha256=%s\n' "${OPENORBIS_SHA256:-unknown}"
    fi
    printf 'toolchain_root=%s\n' "$TOOLCHAIN"
    printf 'host=%s\n' "$host_line"
    printf 'compiler=%s\n' "$compiler_line"
    printf 'linker=%s\n' "$linker_line"
    printf 'samples=%s\n' "$built"
} > "$OUT_DIR/build-info.txt"

(
    cd "$OUT_DIR"
    sha256sum ./*.elf ./*.oelf ./*.eboot.bin > SHA256SUMS.txt
)

log "built samples: $built"
ls -l "$OUT_DIR"
cat "$OUT_DIR/SHA256SUMS.txt"
