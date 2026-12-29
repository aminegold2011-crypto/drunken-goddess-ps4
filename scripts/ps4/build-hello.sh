#!/usr/bin/env bash
# build-hello.sh - build the upstream OpenOrbis samples/hello_world PS4 ELF.
#
# Copies samples/hello_world and samples/_common out of the installed toolchain
# into a scratch work directory, builds the `eboot.bin` target (which links the
# PS4 ELF/OELF and wraps it with create-fself), then verifies the resulting ELF
# using the toolchain's readoelf. Outputs land in --out-dir.
set -euo pipefail

DEFAULT_PREFIX="/opt/pacbrew/ps4/openorbis"
TOOLCHAIN="${OO_PS4_TOOLCHAIN:-${OPENORBIS_PREFIX:-$DEFAULT_PREFIX}}"
OUT_DIR="${PWD}/build/ps4-hello"
CLANG_BIN="${OPENORBIS_CLANG:-}"
CLANGXX_BIN="${OPENORBIS_CLANGXX:-}"
LDLLD_BIN="${OPENORBIS_LDLLD:-}"
ALLOW_LLVM_MISMATCH="${OPENORBIS_ALLOW_LLVM_MISMATCH:-0}"
KEEP_WORK=0

log() { printf '[openorbis-hello] %s\n' "$*"; }
die() { printf '[openorbis-hello] ERROR: %s\n' "$*" >&2; exit 1; }

usage() {
    cat <<'EOF'
Usage: build-hello.sh [options]

Builds the upstream OpenOrbis samples/hello_world sample as a PS4 ELF (OELF)
plus eboot.bin using the installed toolchain.

Options:
  --toolchain DIR   OpenOrbis toolchain root (default: $OO_PS4_TOOLCHAIN,
                    $OPENORBIS_PREFIX, or /opt/pacbrew/ps4/openorbis)
  --out-dir DIR     Directory for built artifacts (default: ./build/ps4-hello)
  --clang PATH      clang binary to use (default: auto-detect matching major version)
  --clangxx PATH    clang++ binary to use
  --ldlld PATH      ld.lld binary to use
  --keep-work       Keep the copied sample/build work directory after success
  -h, --help        Show this help

Environment variables:
  OO_PS4_TOOLCHAIN, OPENORBIS_PREFIX, OPENORBIS_CLANG, OPENORBIS_CLANGXX,
  OPENORBIS_LDLLD, OPENORBIS_ALLOW_LLVM_MISMATCH (set to 1 to permit a
  different clang/lld major version than the toolchain's llvm variant)

Outputs in --out-dir:
  hello_world.elf (linker ELF), hello_world.oelf (Orbis ELF), eboot.bin (FSElf),
  readoelf-headers.txt, readoelf-elf-headers.txt, readoelf-all.txt, file.txt
  (if `file` exists), build.log, SHA256SUMS
EOF
}

while [ "$#" -gt 0 ]; do
    case "$1" in
        --toolchain) [ "$#" -ge 2 ] || die "--toolchain needs a value"; TOOLCHAIN="$2"; shift 2 ;;
        --toolchain=*) TOOLCHAIN="${1#*=}"; shift ;;
        --out-dir) [ "$#" -ge 2 ] || die "--out-dir needs a value"; OUT_DIR="$2"; shift 2 ;;
        --out-dir=*) OUT_DIR="${1#*=}"; shift ;;
        --clang) [ "$#" -ge 2 ] || die "--clang needs a value"; CLANG_BIN="$2"; shift 2 ;;
        --clang=*) CLANG_BIN="${1#*=}"; shift ;;
        --clangxx) [ "$#" -ge 2 ] || die "--clangxx needs a value"; CLANGXX_BIN="$2"; shift 2 ;;
        --clangxx=*) CLANGXX_BIN="${1#*=}"; shift ;;
        --ldlld) [ "$#" -ge 2 ] || die "--ldlld needs a value"; LDLLD_BIN="$2"; shift 2 ;;
        --ldlld=*) LDLLD_BIN="${1#*=}"; shift ;;
        --keep-work) KEEP_WORK=1; shift ;;
        -h|--help) usage; exit 0 ;;
        *) die "unknown argument: $1 (use --help)" ;;
    esac
done

[ -d "$TOOLCHAIN" ] || die "toolchain directory not found: $TOOLCHAIN (run scripts/ps4/install-openorbis.sh first)"
TOOLCHAIN="$(cd "$TOOLCHAIN" && pwd)"
[[ "$TOOLCHAIN" != *[[:space:]]* ]] || die "toolchain path must not contain whitespace: '$TOOLCHAIN'"

for rel in \
    bin/linux/create-fself \
    bin/linux/readoelf \
    include/orbis/libkernel.h \
    lib/crt1.o \
    lib/libc.a \
    lib/libc++.a \
    link.x \
    samples/hello_world/Makefile \
    samples/hello_world/hello_world/main.cpp \
    samples/_common/log.h; do
    [ -e "$TOOLCHAIN/$rel" ] || die "toolchain is missing $rel under $TOOLCHAIN (incomplete install?)"
done
[ -x "$TOOLCHAIN/bin/linux/create-fself" ] || die "not executable: $TOOLCHAIN/bin/linux/create-fself"
[ -x "$TOOLCHAIN/bin/linux/readoelf" ] || die "not executable: $TOOLCHAIN/bin/linux/readoelf"

EXPECTED_LLVM="18"
if [ -f "$TOOLCHAIN/INSTALL_INFO" ]; then
    info_llvm="$(sed -n 's/^llvm=//p' "$TOOLCHAIN/INSTALL_INFO" | head -n1)"
    if [ -n "$info_llvm" ]; then EXPECTED_LLVM="$info_llvm"; fi
fi

tool_major() {
    local bin="$1" out
    out="$("$bin" --version 2>/dev/null || true)"
    printf '%s\n' "$out" | sed -nE 's/[^0-9]*([0-9]+)\.[0-9]+(\.[0-9]+)?.*/\1/p' | head -n1
}

select_tool() {
    local label="$1" explicit="$2"
    shift 2
    local cand path ver
    if [ -n "$explicit" ]; then
        if ! command -v "$explicit" >/dev/null 2>&1 && [ ! -x "$explicit" ]; then
            die "$label not found or not executable: $explicit"
        fi
        ver="$(tool_major "$explicit" || true)"
        if [ -n "$ver" ] && [ "$ver" != "$EXPECTED_LLVM" ]; then
            if [ "$ALLOW_LLVM_MISMATCH" = "1" ]; then
                log "WARNING: $label major version $ver differs from toolchain llvm-$EXPECTED_LLVM (allowed by OPENORBIS_ALLOW_LLVM_MISMATCH=1)"
            else
                die "$label major version $ver does not match toolchain llvm-$EXPECTED_LLVM; set OPENORBIS_ALLOW_LLVM_MISMATCH=1 to override"
            fi
        fi
        command -v "$explicit" 2>/dev/null || printf '%s\n' "$explicit"
        return 0
    fi
    for cand in "$@"; do
        if command -v "$cand" >/dev/null 2>&1; then
            ver="$(tool_major "$cand" || true)"
            if [ -z "$EXPECTED_LLVM" ] || [ "$ver" = "$EXPECTED_LLVM" ]; then
                command -v "$cand"
                return 0
            fi
        fi
    done
    if [ "$ALLOW_LLVM_MISMATCH" = "1" ]; then
        for cand in "$@"; do
            if command -v "$cand" >/dev/null 2>&1; then
                ver="$(tool_major "$cand" || true)"
                log "WARNING: using $cand (major $ver) although toolchain is llvm-$EXPECTED_LLVM (allowed by OPENORBIS_ALLOW_LLVM_MISMATCH=1)"
                command -v "$cand"
                return 0
            fi
        done
    fi
    for cand in "$@"; do
        if command -v "$cand" >/dev/null 2>&1; then
            ver="$(tool_major "$cand" || true)"
            die "$label candidate '$cand' has major version ${ver:-unknown}, expected $EXPECTED_LLVM; install clang-$EXPECTED_LLVM/lld-$EXPECTED_LLVM or pass an explicit path"
        fi
    done
    die "no $label found; install clang/lld (e.g. install-openorbis.sh --install-deps)"
}

CC_BIN="$(select_tool clang "$CLANG_BIN" clang "clang-${EXPECTED_LLVM}")"
CXX_BIN="$(select_tool clang++ "$CLANGXX_BIN" clang++ "clang++-${EXPECTED_LLVM}")"
LD_BIN="$(select_tool ld.lld "$LDLLD_BIN" ld.lld "ld.lld-${EXPECTED_LLVM}")"

command -v make >/dev/null 2>&1 || die "make not found; install make (e.g. install-openorbis.sh --install-deps)"

mkdir -p "$OUT_DIR"
OUT_DIR="$(cd "$OUT_DIR" && pwd)"
WORK="$OUT_DIR/work"
rm -rf -- "$WORK"
mkdir -p "$WORK/samples"
cp -R "$TOOLCHAIN/samples/hello_world" "$WORK/samples/hello_world"
cp -R "$TOOLCHAIN/samples/_common" "$WORK/samples/_common"
rm -rf -- "$WORK/samples/hello_world/hello_world/x64" \
    "$WORK/samples/hello_world/eboot.bin" \
    "$WORK/samples/hello_world/pkg.gp4" \
    "$WORK/samples/hello_world/sce_sys/param.sfo"

JOBS=2
if command -v nproc >/dev/null 2>&1; then JOBS="$(nproc)"; fi

log "Toolchain: $TOOLCHAIN (llvm-$EXPECTED_LLVM)"
log "Compilers: $CC_BIN ($(tool_major "$CC_BIN")), $CXX_BIN, $LD_BIN"
log "Building upstream samples/hello_world (target: eboot.bin)"
BUILD_LOG="$OUT_DIR/build.log"
if ! (
    cd "$WORK/samples/hello_world"
    export OO_PS4_TOOLCHAIN="$TOOLCHAIN"
    make -j"$JOBS" eboot.bin CC="$CC_BIN" CCX="$CXX_BIN" LD="$LD_BIN"
) > "$BUILD_LOG" 2>&1; then
    printf -- '--- build.log (tail) ---\n' >&2
    tail -n 60 "$BUILD_LOG" >&2 || true
    die "hello_world build failed (full log: $BUILD_LOG)"
fi

SAMPLE_DIR="$WORK/samples/hello_world"
BUILD_ELF="$SAMPLE_DIR/hello_world/x64/Debug/hello_world.elf"
BUILD_OELF="$SAMPLE_DIR/hello_world/x64/Debug/hello_world.oelf"
BUILD_EBOOT="$SAMPLE_DIR/eboot.bin"
[ -s "$BUILD_ELF" ] || die "expected ELF not produced: $BUILD_ELF"
[ -s "$BUILD_OELF" ] || die "expected Orbis ELF not produced: $BUILD_OELF"
[ -s "$BUILD_EBOOT" ] || die "expected eboot.bin not produced: $BUILD_EBOOT"

cp -f -- "$BUILD_ELF" "$OUT_DIR/hello_world.elf"
cp -f -- "$BUILD_OELF" "$OUT_DIR/hello_world.oelf"
cp -f -- "$BUILD_EBOOT" "$OUT_DIR/eboot.bin"

magic_of() { od -An -tx1 -N4 "$1" | tr -d ' \n'; }
[ "$(magic_of "$OUT_DIR/hello_world.elf")" = "7f454c46" ] || die "hello_world.elf does not have ELF magic"
[ "$(magic_of "$OUT_DIR/hello_world.oelf")" = "7f454c46" ] || die "hello_world.oelf does not have ELF magic"
[ "$(magic_of "$OUT_DIR/eboot.bin")" = "4f153d1d" ] || die "eboot.bin does not have PS4 SELF/FSElf magic (expected 4f153d1d)"

log "Running readoelf verification"
HEADERS_OELF="$OUT_DIR/readoelf-headers.txt"
HEADERS_ELF="$OUT_DIR/readoelf-elf-headers.txt"
ALL_OELF="$OUT_DIR/readoelf-all.txt"
"$TOOLCHAIN/bin/linux/readoelf" --headers "$OUT_DIR/hello_world.oelf" > "$HEADERS_OELF" \
    || die "readoelf --headers failed on hello_world.oelf"
"$TOOLCHAIN/bin/linux/readoelf" --headers "$OUT_DIR/hello_world.elf" > "$HEADERS_ELF" \
    || die "readoelf --headers failed on hello_world.elf"
"$TOOLCHAIN/bin/linux/readoelf" --all "$OUT_DIR/hello_world.oelf" > "$ALL_OELF" \
    || die "readoelf --all failed on hello_world.oelf"
[ -s "$HEADERS_OELF" ] || die "readoelf produced empty Orbis ELF header output"
grep -q 'SCE Executable' "$HEADERS_OELF" \
    || die "hello_world.oelf header does not report an SCE Executable type"
grep -q 'EM_X86_64' "$HEADERS_OELF" \
    || die "hello_world.oelf header does not report EM_X86_64"

if command -v file >/dev/null 2>&1; then
    file "$OUT_DIR/hello_world.elf" "$OUT_DIR/hello_world.oelf" "$OUT_DIR/eboot.bin" > "$OUT_DIR/file.txt" || true
fi

(
    cd "$OUT_DIR"
    sha256sum hello_world.elf hello_world.oelf eboot.bin > SHA256SUMS
)

if [ "$KEEP_WORK" != "1" ]; then
    rm -rf -- "$WORK"
fi

log "Built PS4 sample ELF successfully"
printf '  out dir:     %s\n' "$OUT_DIR"
printf '  clang:       %s\n' "$("$CC_BIN" --version 2>/dev/null | sed -n '1p')"
printf '  ld.lld:      %s\n' "$("$LD_BIN" --version 2>/dev/null | sed -n '1p')"
printf '  elf size:    %s bytes\n' "$(wc -c < "$OUT_DIR/hello_world.elf" | tr -d ' ')"
printf '  oelf size:   %s bytes\n' "$(wc -c < "$OUT_DIR/hello_world.oelf" | tr -d ' ')"
printf '  eboot size:  %s bytes\n' "$(wc -c < "$OUT_DIR/eboot.bin" | tr -d ' ')"
log "Artifacts:"
sed 's/^/  /' "$OUT_DIR/SHA256SUMS"
log "readoelf --headers hello_world.oelf (first 25 lines):"
sed -n '1,25p' "$HEADERS_OELF" | sed 's/^/  /'
if [ -f "$OUT_DIR/file.txt" ]; then
    log "file(1):"
    sed 's/^/  /' "$OUT_DIR/file.txt"
fi
log "Done"
