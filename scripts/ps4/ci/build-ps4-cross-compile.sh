#!/usr/bin/env bash
# Cross-compile every PS4-relevant C++ library/executable in the root CMake
# project with the pinned OpenOrbis v0.5.4 clang/lld toolchain (task s09).
#
# For each target in the matrix below this script:
#   1. builds it with `cmake --build --target <target>` through
#      cmake/toolchains/ps4.cmake, logging to logs/target-<target>.log and
#      recording pass/fail + warning/error counts;
#   2. copies its object files to objects/<target>/ and its archive/ELF to
#      lib/ or bin/ (executables are copied as <name>.elf);
#   3. audits every archive/ELF/object via ps4_cross_compile_audit.py
#      (ELF64 x86-64 PIE/REL checks, DT_NEEDED allow-list, all undefined
#      symbols resolved by the OpenOrbis stub libs, PS4 backend import markers)
#      and writes summary.md / summary.json / symbol-audit.txt /
#      symbol-audit.json / build-info.txt / SHA256SUMS.txt.
#
# Target matrix (target|module|kind|artifact):
#   platform, assets, text, audio, input, save, video, core, core state,
#   boot sequence, story, render, avsync, replay, ui, slice, gameplay data,
#   gameplay rules, bar rules, runtime (drunken_goddess / dg_headless_loop /
#   dg_vertical_slice), replay CLI (dg_replay), telemetry demo and the
#   standalone device validation probe (dg_ps4_probe).
#
# CMake configuration:
#   - CMAKE_TOOLCHAIN_FILE=cmake/toolchains/ps4.cmake, CMAKE_BUILD_TYPE=Release
#   - DG_BUILD_TESTS=OFF (host CTest is covered by .github/workflows/build-host.yml)
#   - DG_RENDER_PS4_GNM=OFF: the real OpenGNM/OpenOrbis GNM backend needs the
#     external OpenGNM headers + Orbis libopengnm.a, which are not part of
#     OpenOrbis v0.5.4. dg_render builds its shared/null/software sources and
#     the PS4 nullptr GCM hook stub; the gap is recorded in summary.md/json.
#     To cover it later pass -DDG_RENDER_PS4_GNM=ON with DG_OPENGNM_INCLUDE_DIR,
#     DG_OPENORBIS_INCLUDE_DIR and DG_OPENGNM_LIBRARY as documented in s06.
#   - DG_VIDEO_PS4_ORBIS=ON with DG_OPENORBIS_INCLUDE_DIR=<toolchain>/include:
#     compiles ps4_videoout_orbis.cpp (sceVideoOut/sceGnmSubmitDone bindings).
#     The option also auto-enables for PS4 targets when PS4_TOOLCHAIN/include
#     contains orbis/VideoOut.h; passing it explicitly keeps the log clear.
#
# Works on ubuntu-latest CI (Linux bin/ tools + clang-18/lld-18 + binutils
# readelf/nm + ninja) and under Git Bash on Windows (bin/windows tools + LLVM
# clang/lld + MinGW readelf/nm), so the same script can be verified locally.
#
# Environment:
#   OO_PS4_TOOLCHAIN / OPENORBIS_ROOT  verified OpenOrbis root
#                                      (default /opt/pacbrew/ps4/openorbis)
#   PS4_OUT_DIR                        artifact output dir (default ./artifacts)
#   PS4_BUILD_ROOT                     scratch dir (default $RUNNER_TEMP/dgps4-ps4-cross)
#   PS4_CLANG / PS4_CXX / PS4_LD       host LLVM tools (default clang-18/clang++, ld.lld-18)
#   PS4_AR / PS4_RANLIB                host archiver (default llvm-ar-18/llvm-ar/ar)
#   PS4_READELF / PS4_NM               ELF audit tools (default readelf/nm)
#   PS4_CMAKE_GENERATOR                optional CMake generator override
#   PS4_JOBS                           parallel build jobs (default nproc)
set -euo pipefail

log() { printf '[ps4-cross] %s\n' "$*"; }
die() {
    printf '[ps4-cross] ERROR: %s\n' "$*" >&2
    exit 1
}

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../../.." && pwd)"

TOOLCHAIN="${OO_PS4_TOOLCHAIN:-${OPENORBIS_ROOT:-/opt/pacbrew/ps4/openorbis}}"
TOOLCHAIN="${TOOLCHAIN%/}"
OUT_DIR="${PS4_OUT_DIR:-$PWD/artifacts}"
JOBS="${PS4_JOBS:-$(nproc 2>/dev/null || printf '2')}"
BUILD_ROOT="${PS4_BUILD_ROOT:-${RUNNER_TEMP:-/tmp}/dgps4-ps4-cross}"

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
NM_BIN="$(choose_tool "${PS4_NM:-}" nm)"
pick_tool sha256sum >/dev/null || die "required host tool not found on PATH: sha256sum"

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
    "lib/libScePad.so" \
    "lib/libSceVideoOut.so" \
    "lib/libSceGnmDriver.so" \
    "include/orbis/libkernel.h" \
    "include/orbis/AudioOut.h" \
    "include/orbis/UserService.h" \
    "include/orbis/Pad.h" \
    "include/orbis/VideoOut.h" \
    "include/orbis/GnmDriver.h" \
    "bin/$CDIR/create-fself$EXE"; do
    [[ -s "$TOOLCHAIN/$rel" ]] || die "OpenOrbis toolchain is missing '$rel' under $TOOLCHAIN"
done

[[ -n "$OUT_DIR" && "$OUT_DIR" != "/" ]] \
    || die "PS4_OUT_DIR must be a non-root directory (got '$OUT_DIR')"
[[ -n "$BUILD_ROOT" && "$BUILD_ROOT" != "/" ]] \
    || die "PS4_BUILD_ROOT must be a non-root directory (got '$BUILD_ROOT')"

CMAKE_BUILD_DIR="$BUILD_ROOT/cmake-build"
RESULTS_TSV="$OUT_DIR/results.tsv"

rm -rf "$BUILD_ROOT" "$OUT_DIR"
mkdir -p "$CMAKE_BUILD_DIR" "$OUT_DIR/logs" "$OUT_DIR/lib" "$OUT_DIR/bin" "$OUT_DIR/objects"

TOOLCHAIN_NATIVE="$(native "$TOOLCHAIN")"
REPO_NATIVE="$(native "$REPO_ROOT")"
export OO_PS4_TOOLCHAIN="$TOOLCHAIN_NATIVE"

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

compiler_line="$("$CXX_BIN" --version | sed -n '1p')"
linker_line="$("$LD_BIN" --version | sed -n '1p')"
cmake_line="$("$CMAKE_BIN" --version | sed -n '1p')"

log "host: $(uname -srm) (+$PLATFORM, tools bin/$CDIR)"
log "OpenOrbis: $TOOLCHAIN"
log "compiler: $CXX_BIN ($compiler_line)"
log "linker:   $LD_BIN ($linker_line)"
log "CMake:    $cmake_line [generator: $GENERATOR_LABEL]"

log "configuring PS4 cross-compile build via cmake/toolchains/ps4.cmake"
set +e
"$CMAKE_BIN" -S "$REPO_NATIVE" -B "$(native "$CMAKE_BUILD_DIR")" "${GEN_ARGS[@]}" \
    "-DCMAKE_TOOLCHAIN_FILE=$REPO_NATIVE/cmake/toolchains/ps4.cmake" \
    "-DPS4_TOOLCHAIN=$TOOLCHAIN_NATIVE" \
    "-DCMAKE_BUILD_TYPE=Release" \
    "-DDG_BUILD_TESTS=OFF" \
    "-DDG_RENDER_PS4_GNM=OFF" \
    "-DDG_VIDEO_PS4_ORBIS=ON" \
    "-DDG_OPENORBIS_INCLUDE_DIR=$TOOLCHAIN_NATIVE/include" \
    "-DPS4_CLANG=$(native "$CLANG_BIN")" \
    "-DPS4_CLANGXX=$(native "$CXX_BIN")" \
    "-DPS4_LD=$(native "$LD_BIN")" \
    "-DPS4_AR=$(native "$AR_BIN")" \
    "-DPS4_RANLIB=$(native "$RANLIB_BIN")" \
    2>&1 | tee "$OUT_DIR/logs/configure.log"
configure_rc=${PIPESTATUS[0]}
set -e
if [[ "$configure_rc" -ne 0 ]]; then
    {
        printf '# PS4 cross-compile matrix and symbol/import audit\n\n'
        printf '**CONFIGURE FAILED** (exit %s). See `logs/configure.log`.\n' "$configure_rc"
    } > "$OUT_DIR/summary.md"
    printf '{"overall":"fail","stage":"configure","exit":%s}\n' "$configure_rc" > "$OUT_DIR/summary.json"
    printf 'symbol_audit=fail\nstage=configure\nconfigure_exit=%s\n' "$configure_rc" > "$OUT_DIR/build-info.txt"
    die "CMake configure failed (log: $OUT_DIR/logs/configure.log)"
fi

# target|module|kind|artifact (libraries: lib<name>.a; executables: <name>.elf)
MATRIX="
dg_platform|platform|library|libdg_platform.a
dgpack|assets|library|libdgpack.a
dg_text|text|library|libdg_text.a
dg_audio|audio|library|libdg_audio.a
dg_input|input|library|libdg_input.a
dg_save|save|library|libdg_save.a
dg_video|video|library|libdg_video.a
dg_core|core|library|libdg_core.a
dg_core_state|boot-state|library|libdg_core_state.a
dg_boot_sequence|boot-state|library|libdg_boot_sequence.a
dg_story|story|library|libdg_story.a
dg_render|render|library|libdg_render.a
dg_avsync|avsync|library|libdg_avsync.a
dg_replay|replay|library|libdg_replay.a
dg_ui|ui|library|libdg_ui.a
dg_slice|slice|library|libdg_slice.a
dg_gameplay_data|gameplay|library|libdg_gameplay_data.a
dg_gameplay_rules|gameplay|library|libdg_gameplay_rules.a
dg_bar_rules|gameplay|library|libdg_bar_rules.a
drunken_goddess|runtime|executable|drunken_goddess.elf
dg_headless_loop|runtime|executable|dg_headless_loop.elf
dg_replay_cli|replay|executable|dg_replay.elf
dg_telemetry_demo|telemetry|executable|dg_telemetry_demo.elf
dg_vertical_slice|runtime|executable|dg_vertical_slice.elf
dg_ps4_probe|probe|executable|dg_ps4_probe.elf
"

printf 'target\tmodule\tkind\toutput\tstatus\trc\twarnings\terrors\tobjects\tbytes\tlog\n' > "$RESULTS_TSV"

failed_targets=()
built_count=0

while IFS='|' read -r target module kind output; do
    [[ -n "$target" ]] || continue
    log "building $target ($module, $kind)"
    log_file="$OUT_DIR/logs/target-${target}.log"
    set +e
    "$CMAKE_BIN" --build "$(native "$CMAKE_BUILD_DIR")" --target "$target" --parallel "$JOBS" \
        2>&1 | tee "$log_file"
    build_rc=${PIPESTATUS[0]}
    set -e

    warnings="$(grep -c 'warning:' "$log_file" 2>/dev/null || true)"
    errors="$(grep -c 'error:' "$log_file" 2>/dev/null || true)"
    warnings="${warnings:-0}"
    errors="${errors:-0}"
    status="pass"
    if [[ "$build_rc" -ne 0 ]]; then
        status="fail"
    fi

    # Collect this target's compiled objects (ELF64 relocatable .o/.obj).
    obj_dest_dir="$OUT_DIR/objects/$target"
    obj_count=0
    obj_src_dir="$(find "$CMAKE_BUILD_DIR" -type d -path "*/CMakeFiles/${target}.dir" 2>/dev/null | head -n 1 || true)"
    if [[ -n "$obj_src_dir" && -d "$obj_src_dir" ]]; then
        mkdir -p "$obj_dest_dir"
        while IFS= read -r obj; do
            [[ -n "$obj" ]] || continue
            rel="${obj#"$obj_src_dir"/}"
            mkdir -p "$obj_dest_dir/$(dirname "$rel")"
            cp "$obj" "$obj_dest_dir/$rel"
        done < <(find "$obj_src_dir" -type f \( -name '*.o' -o -name '*.obj' \) | LC_ALL=C sort)
        obj_count="$(find "$obj_dest_dir" -type f \( -name '*.o' -o -name '*.obj' \) | wc -l | tr -d ' \r\n')"
    fi

    # Copy the built archive/ELF into the artifact directory.
    artifact_path=""
    if [[ "$kind" == "library" ]]; then
        built="$CMAKE_BUILD_DIR/lib/$output"
        if [[ -s "$built" ]]; then
            cp "$built" "$OUT_DIR/lib/$output"
            artifact_path="$OUT_DIR/lib/$output"
        fi
    else
        base="${output%.elf}"
        built="$CMAKE_BUILD_DIR/bin/$base"
        if [[ -s "$built" ]]; then
            cp "$built" "$OUT_DIR/bin/$output"
            artifact_path="$OUT_DIR/bin/$output"
        fi
    fi
    bytes=0
    if [[ -n "$artifact_path" && -f "$artifact_path" ]]; then
        bytes="$(wc -c < "$artifact_path" | tr -d ' \r\n')"
    fi
    if [[ "$status" == "pass" && -z "$artifact_path" ]]; then
        status="fail"
    fi

    printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\n' \
        "$target" "$module" "$kind" "$output" "$status" "$build_rc" \
        "$warnings" "$errors" "$obj_count" "$bytes" "logs/target-${target}.log" >> "$RESULTS_TSV"

    if [[ "$status" == "pass" ]]; then
        built_count=$((built_count + 1))
        log "  PASS $target (warnings=$warnings, objects=$obj_count, bytes=$bytes)"
    else
        failed_targets+=("$target")
        log "  FAIL $target (exit=$build_rc, errors=$errors; log: $log_file)"
    fi
done <<< "$MATRIX"

# dg_render's real GNM backend, dg_ps4_firstlight and the s10 video smoke
# driver need external OpenGNM headers + libopengnm.a (not shipped in OpenOrbis
# v0.5.4). Record the gap as skipped matrix rows so the summary states it
# explicitly per target; the ps4-gnm job builds them with pinned OpenGNM.
printf 'dg_ps4_firstlight\trender-gnm\texecutable\tdg_ps4_firstlight.elf\tskipped\t-1\t0\t0\t0\t0\t\n' >> "$RESULTS_TSV"
printf 'dg_ps4_video_smoke\trender-gnm\texecutable\tdg_ps4_video_smoke.elf\tskipped\t-1\t0\t0\t0\t0\t\n' >> "$RESULTS_TSV"

log "running symbol/import audit and writing summaries"
set +e
"$PYTHON_BIN" "$(native "$REPO_ROOT/scripts/ps4/ci/ps4_cross_compile_audit.py")" \
    --out-dir "$(native "$OUT_DIR")" \
    --toolchain "$(native "$TOOLCHAIN")" \
    --results "$(native "$RESULTS_TSV")" \
    --readelf "$(native "$READELF_BIN")" \
    --nm "$(native "$NM_BIN")" \
    --host "$(uname -srm)" \
    --platform-tools "$CDIR" \
    --compiler "$compiler_line" \
    --linker "$linker_line" \
    --cmake "$cmake_line" \
    --generator "$GENERATOR_LABEL" \
    --render-gnm OFF \
    --video-orbis ON
audit_rc=$?
set -e

# Deterministic checksum manifest over everything in the artifact directory.
(
    cd "$OUT_DIR"
    find . -type f ! -name 'SHA256SUMS.txt' -print | LC_ALL=C sort | sed 's|^\./||' |
        while IFS= read -r rel; do
            sha256sum "$rel"
        done > SHA256SUMS.txt
)

log "artifacts in $OUT_DIR:"
ls -l "$OUT_DIR"
log "targets built=$built_count failed=${#failed_targets[@]} skipped=2 (dg_ps4_firstlight, dg_ps4_video_smoke; see summary.md)"

if [[ "$audit_rc" -ne 0 ]]; then
    die "one or more PS4 targets failed build/audit; artifacts, logs and summaries were still written to $OUT_DIR"
fi
log "all PS4 cross-compile targets passed build and symbol/import audit"
