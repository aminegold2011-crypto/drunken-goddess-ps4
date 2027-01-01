#!/usr/bin/env bash
# Shared PS4 GNM build prerequisites for the runtime / full-package CI scripts.
#
# Sourced by build-ps4-runtime.sh and build-ps4-full-package.sh when
# DG_RENDER_PS4_GNM=ON. It builds and validates the same pinned artifacts as
# build-ps4-gnm.sh:
#   1. opengnm-psbc from pinned upstream sources (scripts/ps4/opengnm/build_psbc.py)
#   2. the seven GNM shader binaries (five renderer shaders + dg_scene3d
#      vert/frag for the p23 3D bar scene) via glslang + opengnm-psbc and
#      scripts/ps4/opengnm/validate_sb.py -> shader-manifest.json
#   3. libopengnm.a from the pinned OpenGNM checkout
#
# Callers must define REPO_ROOT, TOOLCHAIN, OUT_DIR, BUILD_ROOT, JOBS,
# PLATFORM, EXE, PYTHON_BIN, CLANG_BIN, AR_BIN, native(), resolve_tool(),
# pick_tool(), log() and die().
#
# Inputs (optional):
#   GLSLANG_VALIDATOR / GLSLANG_ROOT  glslang CLI or its install prefix
#   PS4_PSBC_WORK / PS4_PSBC_DIST     persistent caches for the PSBC checkout
#                                     and binary (default under $BUILD_ROOT)
#
# Outputs (globals):
#   GNM_GLSLANG_BIN GNM_PSBC_WORK GNM_PSBC_DIST GNM_PSBC_BIN GNM_LIBOPENGNM
#   GNM_SHADER_SB_DIR GNM_CMAKE_ARGS[]
# Also copies shader-manifest.json + app0/assets/shaders/*.sb into OUT_DIR.

GNM_SHADER_SET=(clear.frag.sb dg_2d.vert.sb dg_2d.frag.sb tri_static.vert.sb tri_static.frag.sb dg_scene3d.vert.sb dg_scene3d.frag.sb)

prepare_gnm_toolchain() {
    local cand
    GNM_GLSLANG_BIN=""
    if [[ -n "${GLSLANG_VALIDATOR:-}" ]]; then
        GNM_GLSLANG_BIN="$(resolve_tool "$GLSLANG_VALIDATOR")" \
            || die "GLSLANG_VALIDATOR not found: $GLSLANG_VALIDATOR"
    elif [[ -n "${GLSLANG_ROOT:-}" ]]; then
        for cand in "${GLSLANG_ROOT%/}/bin/glslang${EXE}" "${GLSLANG_ROOT%/}/bin/glslang"; do
            if [[ -f "$cand" ]]; then
                GNM_GLSLANG_BIN="$cand"
                break
            fi
        done
    fi
    if [[ -z "$GNM_GLSLANG_BIN" && -f "/opt/pacbrew/ps4/glslang-16.7.0/bin/glslang${EXE}" ]]; then
        GNM_GLSLANG_BIN="/opt/pacbrew/ps4/glslang-16.7.0/bin/glslang${EXE}"
    fi
    if [[ -z "$GNM_GLSLANG_BIN" ]]; then
        GNM_GLSLANG_BIN="$(pick_tool glslang glslangValidator glslang.exe glslangValidator.exe)" \
            || die "glslang not found; run scripts/ps4/ci/install-glslang-ci.sh or set GLSLANG_VALIDATOR/GLSLANG_ROOT"
    fi

    GNM_PSBC_WORK="${PS4_PSBC_WORK:-$BUILD_ROOT/psbc-work}"
    GNM_PSBC_DIST="${PS4_PSBC_DIST:-$BUILD_ROOT/psbc-dist}"
    GNM_SHADER_SB_DIR="$BUILD_ROOT/shaders/sb"
    local shader_spv="$BUILD_ROOT/shaders/spv"
    mkdir -p "$GNM_PSBC_WORK" "$GNM_PSBC_DIST" "$GNM_SHADER_SB_DIR" "$shader_spv"

    log "building opengnm-psbc from pinned upstream sources (scripts/ps4/opengnm/build_psbc.py)"
    local psbc_args=(
        "$REPO_ROOT/scripts/ps4/opengnm/build_psbc.py"
        --work-dir "$(native "$GNM_PSBC_WORK")"
        --out-dir "$(native "$GNM_PSBC_DIST")"
        --jobs "$JOBS"
    )
    if [[ "$PLATFORM" == linux ]]; then
        psbc_args+=(--cc clang-18 --cxx clang++-18 --ld clang++-18 --ar ar)
    elif [[ "$PLATFORM" == windows ]]; then
        psbc_args+=(--cc gcc --cxx g++ --ld g++ --ar ar)
    fi
    set +e
    "$PYTHON_BIN" "${psbc_args[@]}" 2>&1 | tee "$OUT_DIR/psbc-build.log"
    local psbc_rc=${PIPESTATUS[0]}
    set -e
    [[ "$psbc_rc" -eq 0 ]] || die "opengnm-psbc build failed (log: $OUT_DIR/psbc-build.log)"
    GNM_PSBC_BIN="$GNM_PSBC_DIST/opengnm-psbc$EXE"
    [[ -s "$GNM_PSBC_BIN" ]] || die "built opengnm-psbc missing: $GNM_PSBC_BIN"
    cp "$GNM_PSBC_DIST/psbc-build-info.txt" "$OUT_DIR/psbc-build-info.txt"
    log "opengnm-psbc built: $(sha256sum "$GNM_PSBC_BIN" | awk '{print $1}') ($(wc -c < "$GNM_PSBC_BIN" | tr -d ' \r\n') bytes)"

    log "compiling GLSL -> SPIR-V -> GNM .sb (--require-psbc --ps4-target base)"
    set +e
    "$PYTHON_BIN" "$REPO_ROOT/src/render/ps4/scripts/compile_shaders.py" \
        --require-psbc \
        --ps4-target base \
        --glslang "$(native "$GNM_GLSLANG_BIN")" \
        --psbc "$(native "$GNM_PSBC_BIN")" \
        --spirv-out "$(native "$shader_spv")" \
        --sb-out "$(native "$GNM_SHADER_SB_DIR")" \
        2>&1 | tee "$OUT_DIR/shader-compile.log"
    local shader_rc=${PIPESTATUS[0]}
    set -e
    [[ "$shader_rc" -eq 0 ]] || die "shader compilation failed (log: $OUT_DIR/shader-compile.log)"
    local sb
    for sb in "${GNM_SHADER_SET[@]}"; do
        [[ -s "$GNM_SHADER_SB_DIR/$sb" ]] || die "expected shader output missing or empty: $GNM_SHADER_SB_DIR/$sb"
    done

    log "validating .sb container headers, GPU target, stage, shader hash and PS4 CRC32"
    set +e
    "$PYTHON_BIN" "$REPO_ROOT/scripts/ps4/opengnm/validate_sb.py" \
        --sb-dir "$(native "$GNM_SHADER_SB_DIR")" \
        --target base \
        --manifest "$(native "$OUT_DIR/shader-manifest.json")" \
        2>&1 | tee "$OUT_DIR/shader-validate.log"
    local validate_rc=${PIPESTATUS[0]}
    set -e
    [[ "$validate_rc" -eq 0 ]] || die "shader validation failed (log: $OUT_DIR/shader-validate.log)"
    mkdir -p "$OUT_DIR/app0/assets/shaders"
    cp "$GNM_SHADER_SB_DIR"/*.sb "$OUT_DIR/app0/assets/shaders/"

    local opengnm_out="$BUILD_ROOT/opengnm-ps4"
    log "building OpenGNM Orbis libopengnm.a (scripts/ps4/opengnm/build_opengnm_ps4.py)"
    set +e
    "$PYTHON_BIN" "$REPO_ROOT/scripts/ps4/opengnm/build_opengnm_ps4.py" \
        --opengnm-dir "$(native "$GNM_PSBC_WORK/opengnm")" \
        --toolchain "$(native "$TOOLCHAIN")" \
        --out-dir "$(native "$opengnm_out")" \
        --cc "$(native "$CLANG_BIN")" \
        --ar "$(native "$AR_BIN")" \
        --jobs "$JOBS" 2>&1 | tee "$OUT_DIR/opengnm-ps4-build.log"
    local opengnm_rc=${PIPESTATUS[0]}
    set -e
    [[ "$opengnm_rc" -eq 0 ]] || die "OpenGNM Orbis library build failed (log: $OUT_DIR/opengnm-ps4-build.log)"
    GNM_LIBOPENGNM="$opengnm_out/libopengnm.a"
    [[ -s "$GNM_LIBOPENGNM" ]] || die "libopengnm.a missing: $GNM_LIBOPENGNM"
    cp "$opengnm_out/opengnm-ps4-build-info.txt" "$OUT_DIR/opengnm-ps4-build-info.txt"

    GNM_CMAKE_ARGS=(
        "-DDG_OPENGNM_INCLUDE_DIR=$(native "$GNM_PSBC_WORK/opengnm/include")"
        "-DDG_OPENORBIS_INCLUDE_DIR=$(native "$TOOLCHAIN/include")"
        "-DDG_OPENGNM_LIBRARY=$(native "$GNM_LIBOPENGNM")"
        "-DDG_PS4_SHADER_DIR=/app0/assets/shaders"
    )
    log "GNM prerequisites ready: psbc=$(basename "$GNM_PSBC_BIN") libopengnm=$(wc -c < "$GNM_LIBOPENGNM" | tr -d ' \r\n') bytes shaders=${#GNM_SHADER_SET[@]}"
}
