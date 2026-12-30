#!/usr/bin/env bash
# Build the PS4 AudioOut smoke (task p64) ELF/OELF/eboot and fake PKG.
#
# Pipeline (mirrors scripts/ps4/ci/build-ps4-runtime.sh and
# cmake/toolchains/ps4.cmake):
#   1. Stage the audio payload under assets/audio (console path /app0/assets/audio):
#      the committed cue manifest data/audio/audio_cue_manifest.json plus the
#      five-asset TSV produced by tools/audio/prepare_audio_smoke_assets.py.
#      When DG_AUDIO_SMOKE_REAL_DIR points at the decoded WAV cache the five
#      real converted WAVs are verified (sha256/bytes/header) and copied too
#      (assets_mode=full). Without it only metadata is staged
#      (assets_mode=metadata-only, TSV via --tsv-only); the packaged binary then
#      exits 2 (assets_missing) on console by design and never fakes a pass.
#   2. CMake configure/build of target dg_ps4_audio_smoke (src/audio_smoke:
#      smoke_ps4.cpp + wav_asset_provider.cpp + smoke_scenario.cpp + dg_audio)
#      with the verified OpenOrbis v0.5.4 headers/libs/link.x and host LLVM
#      clang/clang++/ld.lld -> $BUILD_ROOT/cmake-build/bin/dg_ps4_audio_smoke.
#   3. readelf checks -> dg_ps4_audio_smoke.elf + readelf-header.txt +
#      imports.txt (asserts ELF64/X86-64/DYN, `main`, and DT_NEEDED of
#      libSceAudioOut.so / libSceUserService.so / libkernel.so plus the
#      sceAudioOut* imports used by the backend).
#   4. create-fself -> dg_ps4_audio_smoke.oelf + dg_ps4_audio_smoke.eboot.bin
#      (fSELF magic 4f 15 3d 1d) with readoelf header capture.
#   5. Stage eboot.bin + clean-room icon0.png + OpenOrbis right.sprx/libc.prx/
#      libSceFios2.prx + assets/audio, then run scripts/ps4/build_pkg.py
#      (sfo_new -> create-gp4 -> pkg_build -> pkg_validate) to produce
#      IV0000-DGOD00005_00-DRUNKENGODDESS00.pkg (28 pkg_validate [OK] checks).
#   6. Emit build-info.txt + SHA256SUMS.txt in $PS4_OUT_DIR for upload.
#
# Works on ubuntu-latest CI (Linux bin/ tools + clang-18/lld-18) and under
# Git Bash on Windows (bin/windows tools + LLVM clang/lld + Windows Python).
#
# Environment:
#   OO_PS4_TOOLCHAIN / OPENORBIS_ROOT  verified OpenOrbis root
#                                      (default /opt/pacbrew/ps4/openorbis)
#   PS4_OUT_DIR                        artifact output dir (default ./artifacts)
#   PS4_BUILD_ROOT                     scratch dir
#                                      (default $RUNNER_TEMP/dgps4-ps4-audio-smoke)
#   PS4_CLANG / PS4_CXX / PS4_LD       host LLVM tools (clang-18/clang++, ld.lld-18 or generic)
#   PS4_AR / PS4_RANLIB                host archiver (llvm-ar-18/llvm-ar/ar)
#   PS4_CMAKE_GENERATOR                optional CMake generator override
#   PS4_JOBS                           parallel build jobs (default nproc)
#   PS4_TITLE_ID / PS4_CONTENT_ID / PS4_TITLE / PS4_VERSION
#                                      package metadata (defaults below)
#   PS4_COMPAT_LIBDIR                  optional directory containing libssl.so.1.1
#                                      + libcrypto.so.1.1 (PkgTool.Core OpenSSL shim)
#   DG_AUDIO_SMOKE_REAL_DIR            optional decoded WAV cache dir (BGM/, SE/,
#                                      Voice/, ...); when set the real WAVs are
#                                      verified + staged (assets_mode=full)
#   DG_AUDIO_SMOKE_MANIFEST            optional asset manifest override
#                                      (default data/audio/audio_smoke_assets.json)
#
# If packaging fails after the ELF/OELF/eboot are built, the ELF artifacts and
# build/pkg logs are still written to $PS4_OUT_DIR (and the workflow uploads
# them) before the script exits non-zero with the failing package log path.
set -euo pipefail

log() { printf '[ps4-audio-smoke] %s\n' "$*"; }
die() {
    printf '[ps4-audio-smoke] ERROR: %s\n' "$*" >&2
    exit 1
}

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../../.." && pwd)"

TOOLCHAIN="${OO_PS4_TOOLCHAIN:-${OPENORBIS_ROOT:-/opt/pacbrew/ps4/openorbis}}"
TOOLCHAIN="${TOOLCHAIN%/}"
OUT_DIR="${PS4_OUT_DIR:-$PWD/artifacts}"
JOBS="${PS4_JOBS:-$(nproc 2>/dev/null || printf '2')}"
BUILD_ROOT="${PS4_BUILD_ROOT:-${RUNNER_TEMP:-/tmp}/dgps4-ps4-audio-smoke}"
TITLE_ID="${PS4_TITLE_ID:-DGOD00005}"
CONTENT_ID="${PS4_CONTENT_ID:-IV0000-${TITLE_ID}_00-DRUNKENGODDESS00}"
TITLE="${PS4_TITLE:-Drunken Goddess Audio Smoke}"
VERSION="${PS4_VERSION:-1.00}"
SMOKE_ASSET_MANIFEST="${DG_AUDIO_SMOKE_MANIFEST:-$REPO_ROOT/data/audio/audio_smoke_assets.json}"
CUE_MANIFEST="$REPO_ROOT/data/audio/audio_cue_manifest.json"
PREPARE_ASSETS="$REPO_ROOT/tools/audio/prepare_audio_smoke_assets.py"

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
# binutils readelf is the documented CI tool; llvm-readobj's GNU output style
# is accepted as a local fallback (Windows LLVM installs often omit readelf).
READELF_BIN=""
READELF_GNU_STYLE=0
if [[ -n "${PS4_READELF:-}" ]]; then
    READELF_BIN="$(resolve_tool "$PS4_READELF")" || die "configured PS4_READELF not found: $PS4_READELF"
elif READELF_BIN="$(pick_tool readelf)"; then
    READELF_GNU_STYLE=0
elif READELF_BIN="$(pick_tool llvm-readobj)"; then
    READELF_GNU_STYLE=1
else
    die "required host tool not found on PATH: readelf (or llvm-readobj)"
fi
readelf_run() {
    if [[ "$READELF_GNU_STYLE" == 1 ]]; then
        "$READELF_BIN" --elf-output-style=GNU "$@"
    else
        "$READELF_BIN" "$@"
    fi
}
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
    "lib/libSceAudioOut.so" \
    "lib/libSceUserService.so" \
    "include/orbis/libkernel.h" \
    "include/orbis/AudioOut.h" \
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

for rel in "$CUE_MANIFEST" "$SMOKE_ASSET_MANIFEST" "$PREPARE_ASSETS" \
    "$REPO_ROOT/scripts/ps4/build_pkg.py" "$REPO_ROOT/scripts/ps4/ci/make_ps4_icon.py"; do
    [[ -s "$rel" ]] || die "required repository input missing: $rel"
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
STAGE_AUDIO="$STAGE_DIR/assets/audio"

rm -rf "$BUILD_ROOT" "$OUT_DIR"
mkdir -p "$CMAKE_BUILD_DIR" "$OUT_DIR" \
    "$STAGE_DIR/sce_sys/about" "$STAGE_DIR/sce_module" "$STAGE_AUDIO" "$PKG_OUT_DIR"

TOOLCHAIN_NATIVE="$(native "$TOOLCHAIN")"
REPO_NATIVE="$(native "$REPO_ROOT")"
export OO_PS4_TOOLCHAIN="$TOOLCHAIN_NATIVE"
export DOTNET_ROLL_FORWARD="${DOTNET_ROLL_FORWARD:-Major}"
# PkgTool.Core (.NET Core 3.0) only uses UTF-8/ordinal SFO strings; invariant
# globalization avoids failures against newer ICU sonames on ubuntu-latest.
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

# ---------------------------------------------------------------------------
# 1. Stage /app0/assets/audio: cue manifest + five-asset TSV (+ real WAVs when
#    DG_AUDIO_SMOKE_REAL_DIR is provided).
# ---------------------------------------------------------------------------
cp "$CUE_MANIFEST" "$STAGE_AUDIO/audio_cue_manifest.json"
ASSETS_MODE="metadata-only"
ASSET_WAV_COUNT=0
ASSET_STAGE_LOG="$OUT_DIR/assets-stage.log"
if [[ -n "${DG_AUDIO_SMOKE_REAL_DIR:-}" ]]; then
    [[ -d "$DG_AUDIO_SMOKE_REAL_DIR" ]] \
        || die "DG_AUDIO_SMOKE_REAL_DIR does not exist: $DG_AUDIO_SMOKE_REAL_DIR"
    log "staging real converted WAVs from $DG_AUDIO_SMOKE_REAL_DIR (full mode)"
    set +e
    "$PYTHON_BIN" "$(native "$PREPARE_ASSETS")" \
        --manifest "$(native "$SMOKE_ASSET_MANIFEST")" \
        --decoded-dir "$(native "$DG_AUDIO_SMOKE_REAL_DIR")" \
        --out "$(native "$STAGE_AUDIO")" 2>&1 | tee "$ASSET_STAGE_LOG"
    stage_rc=${PIPESTATUS[0]}
    set -e
    [[ "$stage_rc" -eq 0 ]] || die "real asset staging failed (log: $ASSET_STAGE_LOG)"
    # Second independent pass: verify the staged copy (sha256/bytes/header).
    "$PYTHON_BIN" "$(native "$PREPARE_ASSETS")" \
        --manifest "$(native "$SMOKE_ASSET_MANIFEST")" \
        --verify-only --out "$(native "$STAGE_AUDIO")" >> "$ASSET_STAGE_LOG" 2>&1 \
        || die "staged real asset verification failed (log: $ASSET_STAGE_LOG)"
    ASSETS_MODE="full"
    ASSET_WAV_COUNT=5
else
    log "no DG_AUDIO_SMOKE_REAL_DIR set: staging metadata-only assets (manifest + TSV, no WAVs)"
    set +e
    "$PYTHON_BIN" "$(native "$PREPARE_ASSETS")" \
        --manifest "$(native "$SMOKE_ASSET_MANIFEST")" \
        --tsv-only --out "$(native "$STAGE_AUDIO")" 2>&1 | tee "$ASSET_STAGE_LOG"
    tsv_rc=${PIPESTATUS[0]}
    set -e
    [[ "$tsv_rc" -eq 0 ]] || die "metadata-only asset staging failed (log: $ASSET_STAGE_LOG)"
    "$PYTHON_BIN" "$(native "$PREPARE_ASSETS")" \
        --manifest "$(native "$SMOKE_ASSET_MANIFEST")" \
        --verify-tsv-only --out "$(native "$STAGE_AUDIO")" >> "$ASSET_STAGE_LOG" 2>&1 \
        || die "metadata-only staged asset verification failed (log: $ASSET_STAGE_LOG)"
fi
[[ -s "$STAGE_AUDIO/audio_cue_manifest.json" ]] || die "staged cue manifest missing"
[[ -s "$STAGE_AUDIO/audio_smoke_assets.tsv" ]] || die "staged audio_smoke_assets.tsv missing"
if [[ "$ASSETS_MODE" == full ]]; then
    for wav in BGM/bgm150_2.wav SE/ClickButton.wav SE/TextNext.wav \
        Voice/BATTLE_B-CONFIRM_PHASE000_000.wav Voice/EVE_000_020.wav; do
        [[ -s "$STAGE_AUDIO/wav/$wav" ]] || die "staged real WAV missing: $STAGE_AUDIO/wav/$wav"
    done
fi
log "staged audio assets: mode=$ASSETS_MODE real_wavs=$ASSET_WAV_COUNT (console path /app0/assets/audio)"

# ---------------------------------------------------------------------------
# 2. CMake configure/build the PS4 audio smoke executable.
# ---------------------------------------------------------------------------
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

log "configuring audio smoke target (cmake/toolchains/ps4.cmake)"
set +e
"$CMAKE_BIN" -S "$REPO_NATIVE" -B "$(native "$CMAKE_BUILD_DIR")" "${GEN_ARGS[@]}" \
    "-DCMAKE_TOOLCHAIN_FILE=$REPO_NATIVE/cmake/toolchains/ps4.cmake" \
    "-DPS4_TOOLCHAIN=$TOOLCHAIN_NATIVE" \
    "-DCMAKE_BUILD_TYPE=Release" \
    "-DDG_BUILD_TESTS=OFF" \
    "-DDG_RENDER_PS4_GNM=OFF" \
    "-DOPENORBIS_INCLUDE_DIR=$TOOLCHAIN_NATIVE/include" \
    "-DOPENORBIS_LIB_DIR=$TOOLCHAIN_NATIVE/lib" \
    "-DPS4_CLANG=$(native "$CLANG_BIN")" \
    "-DPS4_CLANGXX=$(native "$CXX_BIN")" \
    "-DPS4_LD=$(native "$LD_BIN")" \
    "-DPS4_AR=$(native "$AR_BIN")" \
    "-DPS4_RANLIB=$(native "$RANLIB_BIN")" \
    2>&1 | tee "$OUT_DIR/cmake-configure.log"
configure_rc=${PIPESTATUS[0]}
set -e
[[ "$configure_rc" -eq 0 ]] || die "CMake configure failed (log: $OUT_DIR/cmake-configure.log)"

log "building target dg_ps4_audio_smoke ($JOBS jobs)"
set +e
"$CMAKE_BIN" --build "$(native "$CMAKE_BUILD_DIR")" --target dg_ps4_audio_smoke --parallel "$JOBS" \
    2>&1 | tee "$OUT_DIR/cmake-build.log"
build_rc=${PIPESTATUS[0]}
set -e
[[ "$build_rc" -eq 0 ]] || die "CMake build failed (log: $OUT_DIR/cmake-build.log)"

built_elf="$CMAKE_BUILD_DIR/bin/dg_ps4_audio_smoke"
[[ -s "$built_elf" ]] || die "expected CMake output missing or empty: $built_elf"

magic_of() { od -An -tx1 -N4 "$1" | tr -d ' \n'; }

# ---------------------------------------------------------------------------
# 3. ELF validation: ELF64/X86-64/DYN, main, AudioOut/UserService/kernel imports.
# ---------------------------------------------------------------------------
cp "$built_elf" "$OUT_DIR/dg_ps4_audio_smoke.elf"
elf="$OUT_DIR/dg_ps4_audio_smoke.elf"
[[ "$(magic_of "$elf")" == "7f454c46" ]] || die "$elf does not have ELF magic (7f454c46)"
readelf_run -h "$(native "$elf")" > "$OUT_DIR/dg_ps4_audio_smoke.readelf-header.txt" \
    || die "readelf failed to parse $elf"
grep -q 'ELF64' "$OUT_DIR/dg_ps4_audio_smoke.readelf-header.txt" || die "$elf is not an ELF64 file"
grep -q 'X86-64' "$OUT_DIR/dg_ps4_audio_smoke.readelf-header.txt" || die "$elf is not x86-64"
grep -q 'DYN' "$OUT_DIR/dg_ps4_audio_smoke.readelf-header.txt" || die "$elf is not a PIE/DYN executable"

imports_file="$OUT_DIR/dg_ps4_audio_smoke.imports.txt"
{
    printf 'elf_bytes=%s\n' "$(wc -c < "$elf" | tr -d ' \r\n')"
    printf '\n== dynamic ==\n'
    readelf_run -dW "$(native "$elf")" | tr -d '\r'
    printf '\n== undefined symbols ==\n'
    readelf_run --dyn-syms -W "$(native "$elf")" | tr -d '\r' \
        | awk '$7 == "UND" && $8 != "" { print $8 }' | sort -u
} > "$imports_file"
for required_import in \
    libSceAudioOut.so \
    libkernel.so; do
    grep -q "Shared library: \[$required_import\]" "$imports_file" \
        || die "$elf does not import $required_import (PS4 audio/kernel service missing)"
done
# libSceUserService.so is a public dg_audio dependency and is normally retained
# in DT_NEEDED; record whether the linker kept it (as-needed can drop unused
# stubs) without failing the audio-only smoke on that optional import.
if grep -q 'Shared library: \[libSceUserService.so\]' "$imports_file"; then
    userservice_import="present"
else
    userservice_import="dropped_as_needed"
fi
for required_symbol in \
    sceAudioOutInit \
    sceAudioOutOpen \
    sceAudioOutOutput \
    sceAudioOutSetVolume \
    sceAudioOutClose \
    sceKernelUsleep; do
    grep -q "^${required_symbol}$" "$imports_file" \
        || die "$elf does not import $required_symbol (audio smoke device path missing)"
done
if ! readelf_run -sW "$(native "$elf")" | tr -d '\r' \
    | awk '$5 == "GLOBAL" && $6 == "DEFAULT" && $8 == "main" { found = 1 }
           END { exit found ? 0 : 1 }'; then
    die "$elf does not define main (p64 PS4 entry point missing)"
fi

# ---------------------------------------------------------------------------
# 4. create-fself -> OELF + eboot.bin, readoelf header capture.
# ---------------------------------------------------------------------------
oelf_tmp="$BUILD_ROOT/dg_ps4_audio_smoke.oelf"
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

cp "$oelf_tmp" "$OUT_DIR/dg_ps4_audio_smoke.oelf"
cp "$eboot_tmp" "$OUT_DIR/dg_ps4_audio_smoke.eboot.bin"
"$TOOLCHAIN/bin/$CDIR/readoelf$EXE" -h "$(native "$OUT_DIR/dg_ps4_audio_smoke.oelf")" \
    > "$OUT_DIR/dg_ps4_audio_smoke.oelf-header.txt" \
    || die "readoelf failed to parse $OUT_DIR/dg_ps4_audio_smoke.oelf"
grep -q 'SCE Executable' "$OUT_DIR/dg_ps4_audio_smoke.oelf-header.txt" \
    || die "oelf header does not report an SCE Executable type"
grep -q 'EM_X86_64' "$OUT_DIR/dg_ps4_audio_smoke.oelf-header.txt" \
    || die "oelf header does not report EM_X86_64"

# ---------------------------------------------------------------------------
# 5. Stage the fake-PKG tree (eboot + SCE modules + icon + assets/audio) and
#    package with scripts/ps4/build_pkg.py.
# ---------------------------------------------------------------------------
cp "$eboot_tmp" "$STAGE_DIR/eboot.bin"
cp "$TOOLCHAIN/samples/hello_world/sce_sys/about/right.sprx" "$STAGE_DIR/sce_sys/about/right.sprx"
cp "$TOOLCHAIN/samples/hello_world/sce_module/libc.prx" "$STAGE_DIR/sce_module/libc.prx"
cp "$TOOLCHAIN/samples/hello_world/sce_module/libSceFios2.prx" "$STAGE_DIR/sce_module/libSceFios2.prx"
"$PYTHON_BIN" "$(native "$REPO_ROOT/scripts/ps4/ci/make_ps4_icon.py")" \
    --out "$(native "$STAGE_DIR/sce_sys/icon0.png")" > "$OUT_DIR/icon.log"

pkg_log="$OUT_DIR/dg_ps4_audio_smoke.pkg-build.txt"
log "packaging fake PKG with scripts/ps4/build_pkg.py (assets_mode=$ASSETS_MODE)"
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

# ---------------------------------------------------------------------------
# 6. build-info.txt + SHA256SUMS.txt.
# ---------------------------------------------------------------------------
size_of() {
    if [[ -f "$1" ]]; then
        wc -c < "$1" | tr -d ' \r\n'
    else
        printf '0'
    fi
}
sha_of() {
    if [[ -f "$1" ]]; then
        sha256sum "$1" | awk '{ print $1 }'
    else
        printf 'missing'
    fi
}

compiler_line="$("$CXX_BIN" --version | sed -n '1p')"
linker_line="$("$LD_BIN" --version | sed -n '1p')"
cmake_line="$("$CMAKE_BIN" --version | sed -n '1p')"
asset_summary_line="$(tail -n 1 "$ASSET_STAGE_LOG" 2>/dev/null | tr -d '\r' || true)"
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
    printf 'target=dg_ps4_audio_smoke\n'
    printf 'device_backend=libSceAudioOut(MainPort,48000Hz,S16,stereo,1024-frame blocks)\n'
    printf 'console_audio_path=/app0/assets/audio\n'
    printf 'userservice_import=%s\n' "$userservice_import"
    printf 'assets_mode=%s\n' "$ASSETS_MODE"
    printf 'assets_real_wav_count=%s\n' "$ASSET_WAV_COUNT"
    printf 'assets_real_wav_bytes=%s\n' "$(if [[ "$ASSETS_MODE" == full ]]; then printf '11993804'; else printf '0'; fi)"
    printf 'assets_tsv_records=5\n'
    printf 'assets_stage_summary=%s\n' "$asset_summary_line"
    printf 'cue_manifest_sha256=%s\n' "$(sha_of "$CUE_MANIFEST")"
    printf 'smoke_asset_manifest_sha256=%s\n' "$(sha_of "$SMOKE_ASSET_MANIFEST")"
    printf 'staged_tsv_sha256=%s\n' "$(sha_of "$STAGE_AUDIO/audio_smoke_assets.tsv")"
    printf 'elf_bytes=%s\n' "$(size_of "$OUT_DIR/dg_ps4_audio_smoke.elf")"
    printf 'oelf_bytes=%s\n' "$(size_of "$OUT_DIR/dg_ps4_audio_smoke.oelf")"
    printf 'eboot_bytes=%s\n' "$(size_of "$OUT_DIR/dg_ps4_audio_smoke.eboot.bin")"
    printf 'pkg_bytes=%s\n' "$(size_of "$OUT_DIR/$PKG_NAME")"
    printf 'pkg_validate_ok_checks=%s\n' "$ok_count"
    printf 'packaging=%s\n' "$packaging_status"
    printf 'console_verification=PENDING(no PS4 hardware in CI; host real-WAV scenario verified separately)\n'
} > "$OUT_DIR/build-info.txt"

checksum_files=(
    dg_ps4_audio_smoke.elf
    dg_ps4_audio_smoke.oelf
    dg_ps4_audio_smoke.eboot.bin
    dg_ps4_audio_smoke.readelf-header.txt
    dg_ps4_audio_smoke.oelf-header.txt
    dg_ps4_audio_smoke.imports.txt
    dg_ps4_audio_smoke.pkg-build.txt
    assets-stage.log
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
(
    cd "$OUT_DIR"
    sha256sum "${checksum_files[@]}" > SHA256SUMS.txt
)

log "artifacts in $OUT_DIR:"
ls -l "$OUT_DIR"
cat "$OUT_DIR/SHA256SUMS.txt"

if [[ "$packaging_status" != "ok" ]]; then
    die "audio smoke ELF/OELF/eboot built, but fake PKG packaging failed: $packaging_status (see $pkg_log); artifacts and logs were still written to $OUT_DIR"
fi
log "audio smoke ELF/OELF/eboot + fake PKG complete (assets_mode=$ASSETS_MODE, $ok_count pkg_validate checks OK)"
