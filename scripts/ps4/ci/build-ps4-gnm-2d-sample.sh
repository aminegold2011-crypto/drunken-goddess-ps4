#!/usr/bin/env bash
# Build the p60 PS4 GNM 2D sample: a minimal real PS4 homebrew app that uploads
# real converted game assets (BC7 sRGB UI button, BC3 sRGB help icon, R8 font
# atlas page from oswald_medium) and renders textured quads + glyphs with
# OpenGNM shaders compiled to PS4 .sb by opengnm-psbc.
#
# Pipeline:
#   1. Build pinned opengnm-psbc (scripts/ps4/opengnm/build_psbc.py).
#   2. Build pinned Orbis libopengnm.a (scripts/ps4/opengnm/build_opengnm_ps4.py).
#   3. Obtain the real asset packs:
#        - from PS4_GNM_2D_BUNDLE_DIR / PS4_BUNDLE_DIR when provided, or
#        - downloaded from the public GitHub release bundle-uniform720-v1
#          (manifest.json, ui.dgpack, fonts.dgpack, core.dgpack; all pinned by
#          SHA-256 in tools/ps4/gnm_2d_sample/assets.lock.json), unless both
#          PS4_GNM_2D_FONT_ATLAS_DIR and PS4_GNM_2D_UI_RAW_DIR are supplied
#          from a local cache.
#   4. Run tools/ps4/gnm_2d_sample/build.py, which:
#        - generates sample_glyphs.h from analysis/fonts/font_atlas_manifest.json,
#        - compiles 4 GLSL shaders -> SPIR-V -> .sb and validates them,
#        - verifies the real assets (sha256 + FNV-1a 64) and stages them,
#        - bakes the R8 font atlas deterministically when no pre-baked pages
#          dir is given (needs PYTHON with freetype-py==2.5.1, fonttools==4.69.1),
#        - cross-compiles + links gnm_2d_sample.elf, verifies ELF headers,
#          DT_NEEDED, imports and embedded markers,
#        - wraps it with create-fself (.oelf + eboot.bin) and builds a
#          byte-reproducible unsigned fake PKG (DGOD00005) with the assets
#          under /app0/assets, validated by PkgTool.Core (28 [OK] checks),
#        - writes build-info.txt, run-manifest.json, shader-manifest.json,
#          glyph-summary.json, per-tool logs and SHA256SUMS.txt into
#          PS4_OUT_DIR.
#   5. Copies the psbc/opengnm/build logs into PS4_OUT_DIR, recomputes
#      SHA256SUMS.txt over every artifact and verifies the checksums.
#
# No PS4 hardware is available here: the ELF is static-link/package verified
# only. Console execution uses docs/ps4/gnm_2d_spike.md.
#
# Environment:
#   OO_PS4_TOOLCHAIN / OPENORBIS_ROOT  verified OpenOrbis root
#                                      (default /opt/pacbrew/ps4/openorbis)
#   PS4_OUT_DIR                        artifact output dir (default ./artifacts)
#   PS4_BUILD_ROOT                     scratch dir (default $RUNNER_TEMP/dgps4-ps4-gnm-2d-sample)
#   PS4_JOBS                           parallel jobs (default nproc)
#   PS4_SHADER_TARGET                  base (default, GFX7) or neo (GFX8)
#   GLSLANG_VALIDATOR / GLSLANG_ROOT   glslang CLI
#   PS4_CLANG / PS4_CXX / PS4_LD / PS4_AR / PS4_READELF
#                                      host LLVM/binutils tools
#   PYTHON                             interpreter with freetype-py + fonttools
#                                      (needed when baking the font atlas)
#   PS4_GNM_2D_BUNDLE_DIR / PS4_BUNDLE_DIR
#                                      local bundle-uniform720-v1 dir
#   PS4_GNM_2D_BUNDLE_TAG              release tag (default bundle-uniform720-v1)
#   PS4_GNM_2D_BUNDLE_REPO             GitHub repo for asset download
#                                      (default aminegold2011-crypto/drunken-goddess-ps4)
#   PS4_GNM_2D_FONT_ATLAS_DIR          pre-baked R8 atlas pages dir (skips bake)
#   PS4_GNM_2D_UI_RAW_DIR              pre-extracted UI texture tree
#   PS4_COMPAT_LIBDIR                  optional libssl1.1 compat dir for
#                                      PkgTool.Core (same as build-ps4-gnm.sh)
#   PS4_GNM_2D_SKIP_PKG=1              skip fake-PKG packaging (debug only)
set -euo pipefail

log() { printf '[ps4-gnm-2d-sample] %s\n' "$*"; }
die() {
    printf '[ps4-gnm-2d-sample] ERROR: %s\n' "$*" >&2
    exit 1
}

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../../.." && pwd)"

TOOLCHAIN="${OO_PS4_TOOLCHAIN:-${OPENORBIS_ROOT:-/opt/pacbrew/ps4/openorbis}}"
TOOLCHAIN="${TOOLCHAIN%/}"
OUT_DIR="${PS4_OUT_DIR:-$PWD/artifacts}"
JOBS="${PS4_JOBS:-$(nproc 2>/dev/null || printf '2')}"
BUILD_ROOT="${PS4_BUILD_ROOT:-${RUNNER_TEMP:-/tmp}/dgps4-ps4-gnm-2d-sample}"
SHADER_TARGET="${PS4_SHADER_TARGET:-base}"
SKIP_PKG="${PS4_GNM_2D_SKIP_PKG:-0}"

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
CLANG_BIN="$(choose_tool "${PS4_CLANG:-}" clang-18 clang)"
CXX_BIN="$(choose_tool "${PS4_CXX:-}" clang++-18 clang++)"
LD_BIN="$(choose_tool "${PS4_LD:-}" ld.lld-18 ld.lld)"
AR_BIN="$(choose_tool "${PS4_AR:-}" llvm-ar-18 llvm-ar ar)"
READELF_BIN="$(choose_tool "${PS4_READELF:-}" readelf)"
pick_tool curl >/dev/null || die "required host tool not found on PATH: curl"
pick_tool sha256sum >/dev/null || die "required host tool not found on PATH: sha256sum"
pick_tool od >/dev/null || die "required host tool not found on PATH: od"
pick_tool tee >/dev/null || die "required host tool not found on PATH: tee"

if [[ -n "${GLSLANG_VALIDATOR:-}" ]]; then
    GLSLANG_BIN="$(resolve_tool "$GLSLANG_VALIDATOR")" \
        || die "GLSLANG_VALIDATOR not found: $GLSLANG_VALIDATOR"
elif [[ -n "${GLSLANG_ROOT:-}" && -x "${GLSLANG_ROOT%/}/bin/glslang" ]]; then
    GLSLANG_BIN="${GLSLANG_ROOT%/}/bin/glslang"
elif [[ -x "/opt/pacbrew/ps4/glslang-16.7.0/bin/glslang" ]]; then
    GLSLANG_BIN="/opt/pacbrew/ps4/glslang-16.7.0/bin/glslang"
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
    "lib/libSceGnmDriver.so" \
    "lib/libSceVideoOut.so" \
    "include/orbis/libkernel.h" \
    "include/orbis/VideoOut.h" \
    "include/c++/v1/iostream" \
    "samples/hello_world/sce_sys/about/right.sprx" \
    "samples/hello_world/sce_module/libc.prx" \
    "samples/hello_world/sce_module/libSceFios2.prx" \
    "bin/$CDIR/create-fself$EXE" \
    "bin/$CDIR/readoelf$EXE"; do
    [[ -s "$TOOLCHAIN/$rel" ]] || die "OpenOrbis toolchain is missing '$rel' under $TOOLCHAIN"
done
if [[ "$SKIP_PKG" != "1" ]]; then
    [[ -s "$TOOLCHAIN/bin/$CDIR/PkgTool.Core$EXE" && -s "$TOOLCHAIN/bin/$CDIR/create-gp4$EXE" ]] \
        || die "OpenOrbis toolchain is missing PkgTool.Core/create-gp4 under $TOOLCHAIN/bin/$CDIR"
fi

[[ -n "$OUT_DIR" && "$OUT_DIR" != "/" ]] \
    || die "PS4_OUT_DIR must be a non-root directory (got '$OUT_DIR')"
[[ -n "$BUILD_ROOT" && "$BUILD_ROOT" != "/" ]] \
    || die "PS4_BUILD_ROOT must be a non-root directory (got '$BUILD_ROOT')"

rm -rf "$BUILD_ROOT"
mkdir -p "$BUILD_ROOT/logs" "$OUT_DIR"

TOOLCHAIN_NATIVE="$(native "$TOOLCHAIN")"
OUT_NATIVE="$(native "$OUT_DIR")"
BUILD_NATIVE="$(native "$BUILD_ROOT")"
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
    export LD_LIBRARY_PATH="$COMPAT_LIBDIR${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
fi

LOG_DIR="$BUILD_ROOT/logs"
STATUS_WRITTEN=0

write_checksums() {
    local sums_tmp
    sums_tmp="$(mktemp "${TMPDIR:-/tmp}/dgps4-p60-sums.XXXXXX")"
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
        if [[ -d "$OUT_DIR" && ! -f "$OUT_DIR/build-info.txt" ]]; then
            {
                printf 'status=failed(exit=%s)\n' "$rc"
                printf 'host=%s\n' "$(uname -srm)"
            } > "$OUT_DIR/build-info.txt"
            write_checksums
        fi
    fi
    trap - EXIT
    exit "$rc"
}
trap on_exit EXIT

run_logged() {
    local logfile="$1"
    shift
    local rc=0
    set +e
    "$@" 2>&1 | tee "$logfile"
    rc=${PIPESTATUS[0]}
    set -e
    return "$rc"
}

magic_of() { od -An -tx1 -N4 "$1" | tr -d ' \n'; }

log "host: $(uname -srm) (+$PLATFORM, tools bin/$CDIR)"
log "OpenOrbis: $TOOLCHAIN"
log "glslang: $GLSLANG_BIN ($("$GLSLANG_BIN" --version 2>&1 | head -n 1 || true))"
log "python: $PYTHON_BIN ($("$PYTHON_BIN" --version 2>&1 | head -n 1 || true))"
log "compiler: $CXX_BIN ($("$CXX_BIN" --version | sed -n '1p'))"
log "linker:   $LD_BIN ($("$LD_BIN" --version | sed -n '1p'))"
log "shader target: $SHADER_TARGET"

# ---------------------------------------------------------------------------
# 1. Build opengnm-psbc (pinned upstream repositories)
# ---------------------------------------------------------------------------
PSBC_WORK="$BUILD_ROOT/psbc-work"
PSBC_DIST="$BUILD_ROOT/psbc-dist"
mkdir -p "$PSBC_DIST"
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
if ! run_logged "$LOG_DIR/psbc-build.log" "$PYTHON_BIN" "${PSBC_ARGS[@]}"; then
    die "opengnm-psbc build failed (log: $LOG_DIR/psbc-build.log)"
fi
PSBC_BIN="$PSBC_DIST/opengnm-psbc$EXE"
[[ -s "$PSBC_BIN" ]] || die "built opengnm-psbc missing: $PSBC_BIN"
cp "$PSBC_DIST/psbc-build-info.txt" "$BUILD_ROOT/psbc-build-info.txt"
log "opengnm-psbc built: $(tr '\n' ' ' < "$PSBC_DIST/psbc-build-info.txt" | cut -c1-200)"

# ---------------------------------------------------------------------------
# 2. Build Orbis libopengnm.a from the pinned OpenGNM checkout
# ---------------------------------------------------------------------------
OPENGNM_PS4="$BUILD_ROOT/opengnm-ps4"
log "building OpenGNM Orbis libopengnm.a (scripts/ps4/opengnm/build_opengnm_ps4.py)"
if ! run_logged "$LOG_DIR/opengnm-ps4-build.log" \
    "$PYTHON_BIN" "$REPO_ROOT/scripts/ps4/opengnm/build_opengnm_ps4.py" \
    --opengnm-dir "$(native "$PSBC_WORK/opengnm")" \
    --toolchain "$TOOLCHAIN_NATIVE" \
    --out-dir "$(native "$OPENGNM_PS4")" \
    --cc "$(native "$CLANG_BIN")" \
    --ar "$(native "$AR_BIN")" \
    --jobs "$JOBS"; then
    die "OpenGNM Orbis library build failed (log: $LOG_DIR/opengnm-ps4-build.log)"
fi
LIBOPENGNM="$OPENGNM_PS4/libopengnm.a"
[[ -s "$LIBOPENGNM" ]] || die "libopengnm.a missing: $LIBOPENGNM"
cp "$OPENGNM_PS4/opengnm-ps4-build-info.txt" "$BUILD_ROOT/opengnm-ps4-build-info.txt"

# ---------------------------------------------------------------------------
# 3. Real asset packs (pinned by assets.lock.json)
# ---------------------------------------------------------------------------
BUNDLE_DIR="${PS4_GNM_2D_BUNDLE_DIR:-${PS4_BUNDLE_DIR:-}}"
ATLAS_DIR="${PS4_GNM_2D_FONT_ATLAS_DIR:-}"
UI_RAW_DIR="${PS4_GNM_2D_UI_RAW_DIR:-}"
BUNDLE_TAG="${PS4_GNM_2D_BUNDLE_TAG:-bundle-uniform720-v1}"
BUNDLE_REPO="${PS4_GNM_2D_BUNDLE_REPO:-aminegold2011-crypto/drunken-goddess-ps4}"

if [[ -z "$ATLAS_DIR" ]]; then
    "$PYTHON_BIN" -c 'import freetype, fontTools' 2>/dev/null \
        || die "PYTHON ($PYTHON_BIN) lacks freetype-py/fontTools, required to bake the R8 font atlas (install freetype-py==2.5.1 fonttools==4.69.1 or pass PS4_GNM_2D_FONT_ATLAS_DIR)"
fi

SAMPLE_ARGS=(
    "$REPO_ROOT/tools/ps4/gnm_2d_sample/build.py"
    --out-dir "$OUT_NATIVE"
    --scratch-dir "$(native "$BUILD_ROOT/sample-scratch")"
    --openorbis "$TOOLCHAIN_NATIVE"
    --glslang "$(native "$GLSLANG_BIN")"
    --psbc "$(native "$PSBC_BIN")"
    --opengnm-include "$(native "$PSBC_WORK/opengnm/include")"
    --libopengnm "$(native "$LIBOPENGNM")"
    --clangxx "$(native "$CXX_BIN")"
    --ld "$(native "$LD_BIN")"
    --readelf "$(native "$READELF_BIN")"
    --shader-target "$SHADER_TARGET"
)
if [[ "$SKIP_PKG" == "1" ]]; then
    SAMPLE_ARGS+=(--skip-pkg)
fi
if [[ -n "$ATLAS_DIR" ]]; then
    SAMPLE_ARGS+=(--font-atlas-dir "$(native "$ATLAS_DIR")")
fi
if [[ -n "$UI_RAW_DIR" ]]; then
    SAMPLE_ARGS+=(--ui-raw-dir "$(native "$UI_RAW_DIR")")
fi
if [[ -n "$BUNDLE_DIR" ]]; then
    [[ -d "$BUNDLE_DIR" ]] || die "PS4_GNM_2D_BUNDLE_DIR/PS4_BUNDLE_DIR is not a directory: $BUNDLE_DIR"
    SAMPLE_ARGS+=(--bundle-dir "$(native "$BUNDLE_DIR")")
elif [[ -z "$ATLAS_DIR" || -z "$UI_RAW_DIR" ]]; then
    BUNDLE_DIR="$BUILD_ROOT/bundle-$BUNDLE_TAG"
    mkdir -p "$BUNDLE_DIR"
    log "downloading pinned real asset packs from release $BUNDLE_TAG ($BUNDLE_REPO)"
    for asset in manifest.json ui.dgpack fonts.dgpack core.dgpack; do
        curl -fsSL --retry 3 --retry-delay 2 \
            -o "$BUNDLE_DIR/$asset" \
            "https://github.com/$BUNDLE_REPO/releases/download/$BUNDLE_TAG/$asset" \
            || die "failed to download release asset $BUNDLE_TAG/$asset"
        log "downloaded $asset ($(wc -c < "$BUNDLE_DIR/$asset" | tr -d ' \r\n') bytes)"
    done
    SAMPLE_ARGS+=(--bundle-dir "$(native "$BUNDLE_DIR")")
fi

# ---------------------------------------------------------------------------
# 4. Build the sample (shaders, real assets, ELF, fSELF, reproducible fake PKG)
# ---------------------------------------------------------------------------
log "running tools/ps4/gnm_2d_sample/build.py"
if ! run_logged "$LOG_DIR/build.log" "$PYTHON_BIN" "${SAMPLE_ARGS[@]}"; then
    die "p60 GNM 2D sample build failed (log: $LOG_DIR/build.log)"
fi

# build.py owns OUT_DIR and recreates it; add the toolchain build logs and
# recompute SHA256SUMS.txt over the complete artifact set.
cp "$LOG_DIR/build.log" "$OUT_DIR/build.log"
cp "$LOG_DIR/psbc-build.log" "$OUT_DIR/psbc-build.log"
cp "$LOG_DIR/opengnm-ps4-build.log" "$OUT_DIR/opengnm-ps4-build.log"
cp "$BUILD_ROOT/psbc-build-info.txt" "$OUT_DIR/psbc-build-info.txt"
cp "$BUILD_ROOT/opengnm-ps4-build-info.txt" "$OUT_DIR/opengnm-ps4-build-info.txt"

# ---------------------------------------------------------------------------
# 5. Verify the produced artifacts
# ---------------------------------------------------------------------------
[[ -s "$OUT_DIR/gnm_2d_sample.elf" ]] || die "missing gnm_2d_sample.elf"
[[ -s "$OUT_DIR/gnm_2d_sample.oelf" ]] || die "missing gnm_2d_sample.oelf"
[[ -s "$OUT_DIR/gnm_2d_sample.eboot.bin" ]] || die "missing gnm_2d_sample.eboot.bin"
[[ "$(magic_of "$OUT_DIR/gnm_2d_sample.eboot.bin")" == "4f153d1d" ]] \
    || die "gnm_2d_sample.eboot.bin is not fSELF (4f153d1d)"
grep -aq 'RESULT PASS' "$OUT_DIR/gnm_2d_sample.elf" \
    || die "gnm_2d_sample.elf is missing the RESULT PASS marker"
for sb in clear.frag.sb sample_2d.vert.sb sample_2d.frag.sb sample_text.frag.sb; do
    [[ -s "$OUT_DIR/app0/assets/shaders/$sb" ]] || die "missing staged shader $sb"
done
for asset in \
    "textures/base_button_normal_.bc7" \
    "textures/help_icon.bc3" \
    "fonts/font_atlas_039.r8"; do
    [[ -s "$OUT_DIR/app0/assets/$asset" ]] || die "missing staged real asset $asset"
done
if [[ "$SKIP_PKG" != "1" ]]; then
    pkg="$OUT_DIR/IV0000-DGOD00005_00-DRUNKENGODDESS00.pkg"
    [[ -s "$pkg" ]] || die "missing fake PKG: $pkg"
    [[ "$(magic_of "$pkg")" == "7f434e54" ]] || die "$pkg does not have fake-PKG magic 7f434e54"
    ok_count="$(grep -c '\[OK\]' "$OUT_DIR/pkg-build.txt" || true)"
    [[ "$ok_count" == "28" ]] || die "pkg_validate expected 28 [OK] checks, got $ok_count"
    if grep -q '\[FAIL\]' "$OUT_DIR/pkg-build.txt"; then
        die "pkg_validate reported [FAIL]"
    fi
fi

write_checksums
( cd "$OUT_DIR" && sha256sum -c SHA256SUMS.txt >/dev/null ) \
    || die "SHA256SUMS.txt self-verification failed"

STATUS_WRITTEN=1
log "artifacts in $OUT_DIR:"
ls -l "$OUT_DIR"
log "SHA256SUMS:"
cat "$OUT_DIR/SHA256SUMS.txt"
log "p60 PS4 GNM 2D sample build complete (shaders validated, real assets staged, ELF + fake PKG built; console run pending)"
