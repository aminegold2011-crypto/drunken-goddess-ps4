# fix05 (helper agent-41) — Fail-closed GNM/runtime closure for the full-package build

## Summary

Fixed the `build-ps4-full-package.sh` GNM hole confirmed on the fix05 base: the
full-package wrapper defaulted `PS4_RENDER_PS4_GNM=OFF`, never sourced
`gnm_prepare.sh`, never passed `GNM_CMAKE_ARGS`, never auto-staged the seven
`.sb` shaders and had no GNM/renderer/runtime ELF closure gate or `gnm-closure.txt`
evidence. The `ps4-full-package` CI job did not install glslang (or
`python3-yaml`/`python3-mako` needed by `build_psbc.py`) and pinned no GNM value.
With GNM=OFF the PS4 runtime's `prepareTitle()` fails fast at start (and clang
folds away the presenter/movie-audio wiring), so the previous default could
never produce a bootable release package.

The full-package path now defaults to `DG_RENDER_PS4_GNM=ON`, runs the shared
`gnm_prepare.sh` toolchain step (PSBC + 7 validated `.sb` shaders +
`libopengnm.a`), auto-stages the shaders, and fail-closed verifies the ELF
GNM/runtime closure before packaging. `PS4_ALLOW_GNM_OFF=1` is a recorded
diagnostic-only override; a GNM-OFF ELF is rejected in release mode. Work is on
`agent-41/help-fix05` based on `origin/agent-2/help-fix05` @ `50a60f91`.

## Findings

- Base `scripts/ps4/ci/build-ps4-full-package.sh`:
  - `RENDER_GNM="${PS4_RENDER_PS4_GNM:-OFF}"` (default OFF, no ON|OFF validation).
  - Header claimed `gnm_prepare.sh` was shared but the script never sourced it;
    no `prepare_gnm_toolchain`, no `"${GNM_CMAKE_ARGS[@]}"` in the CMake call.
  - Shaders were staged only via optional `PS4_SHADER_DIR` (never auto-compiled),
    and no shader completeness check existed.
  - ELF checks covered OpenH264/FDK-AAC and generic PS4 imports (`libkernel`,
    `libSceAudioOut`, `libScePad`, `libSceUserService`, `libSceVideoOut`) but not
    `libSceGnmDriver.so`, `sceGnmSubmitAndFlipCommandBuffers`, GNM shader
    markers, the GNM-OFF fail-fast diagnostic, or the runtime presenter/movie
    audio wiring. `build-info.txt` had no GNM/PSBC/OpenGNM/shader fields.
- `.github/workflows/build-ps4.yml` `ps4-full-package` (base): apt install lacked
  `python3-yaml python3-mako`; no `install-glslang-ci.sh`; no
  `PS4_RENDER_PS4_GNM: "ON"` env on the build step.
- `scripts/ps4/ci/write_reproduce.py`: did not record/re-export
  `PS4_RENDER_PS4_GNM`, `PS4_ALLOW_GNM_OFF`, glslang or PSBC inputs, so a
  replayed build could silently fall back to the wrapper default and lose the
  original shader/PSBC inputs.
- Real GNM=ON Windows/Orbis build (below) confirms the required closure markers
  actually exist in a built ELF: `libSceGnmDriver.so` DT_NEEDED,
  `sceGnmSubmitAndFlipCommandBuffers` UND import, `clear.frag.sb`,
  `dg_2d.vert.sb`, `dg_2d.frag.sb` strings, defined `openWithCallback` and
  `mixMovieAudio` symbols, and absence of the GNM-OFF fail-fast string.

## Changes

- `scripts/ps4/ci/build-ps4-full-package.sh`
  - Default `PS4_RENDER_PS4_GNM=ON`; strict `ON|OFF` validation; rejects `OFF`
    unless `PS4_ALLOW_GNM_OFF=1` (clear die message naming the `prepareTitle()`
    fail-fast).
  - Sources `scripts/ps4/ci/gnm_prepare.sh`; with GNM=ON calls
    `prepare_gnm_toolchain` before CMake (in a built-ELF run), passes
    `"${GNM_CMAKE_ARGS[@]}"`, and auto-stages the 7 `.sb` shaders via
    `--shader-dir` unless `PS4_SHADER_DIR` is user-supplied
    (`shader_dir_source=auto-compiled|user-supplied`). A prebuilt
    `PS4_ELF`/`PS4_EBOOT` with GNM=ON requires an explicit `PS4_SHADER_DIR`.
  - Fail-closed shader-set gate: all 7 `GNM_SHADER_SET` `.sb` files must exist
    and be non-empty; copies them to `OUT_DIR/app0/assets/shaders`.
  - Fail-closed ELF GNM/runtime gate when GNM=ON: `libSceGnmDriver.so` import;
    `sceGnmSubmitAndFlipCommandBuffers` undefined import (from the same
    `readelf -dW`/`--dyn-syms -W` imports dump as the existing checks);
    `clear.frag.sb`, `dg_2d.vert.sb`, `dg_2d.frag.sb` markers; absence of
    `PS4 GNM renderer required but this build was configured with`; unified
    presenter marker `unified PS4 presenter active (single VideoOut owner = GNM device)`;
    movie-audio marker `movie audio path enabled: Mp4Demuxer + AAC-LC -> MovieAudioGrainFeeder -> Ps4AudioOutClock`;
    defined `openWithCallback` and `mixMovieAudio` symbols.
  - New `gnm-closure.txt` evidence (backend, status, shader dir source, 7 shader
    hashes, imports/markers/symbols, ELF hash, shader manifest/PSBC/libopengnm
    hashes when built). `build-info.txt` adds `gnm_backend`, `gnm_closure_status`,
    `psbc_{bytes,sha256}`, `libopengnm_{bytes,sha256}`, `shader_manifest_sha256`,
    `shader_sb_count`, `shaders_console_path=/app0/assets/shaders`,
    `shader_dir_source`; `reproduce.sh` args add `--render-ps4-gnm`,
    `--allow-gnm-off` (when set), `--glslang-root`, `--glslang-validator`,
    `--psbc-work`, `--psbc-dist` (and keep `--shader-dir` only for user-supplied
    dirs so auto-compiled shaders are re-derived on replay).
  - `SHA256SUMS.txt` now also covers staged `app0/assets/shaders/*.sb`.
  - No changes to existing a50 OpenH264/FDK-AAC checks or the AAC/OpenH264
    gates; a GNM-OFF diagnostic override still runs them.
- `.github/workflows/build-ps4.yml` (`ps4-full-package` job): apt adds
  `python3-yaml python3-mako` with an import check; adds
  `Install pinned glslang 16.7.0 CLI` (`scripts/ps4/ci/install-glslang-ci.sh`);
  sets `PS4_RENDER_PS4_GNM: "ON"` on the package step; header comment updated.
- `scripts/ps4/ci/write_reproduce.py`: new `--render-ps4-gnm` (ON/OFF),
  `--allow-gnm-off`, `--glslang-root`, `--glslang-validator`, `--psbc-work`,
  `--psbc-dist` args; render into `# *_at_build=` comments and export
  `PS4_RENDER_PS4_GNM`, `PS4_ALLOW_GNM_OFF='1'`,
  `GLSLANG_ROOT`/`GLSLANG_VALIDATOR`, `PS4_PSBC_WORK`/`PS4_PSBC_DIST` with
  `sh_default` when non-empty.
- `scripts/ps4/ci/validate-workflow.py`: checks `gnm_prepare.sh` expected steps,
  full-package yaml/mako + glslang step + `PS4_RENDER_PS4_GNM: "ON"`, full
  builder GNM default/`gnm_prepare.sh`/CMake flag/shader names/imports/markers/
  diagnostics/closure fields/repro args, and reproduce.sh GNM/glslang/PSBC
  propagation.
- Tests: `tests/ps4/test_bundle_reference.py` adds
  `WriteReproduceTests.test_gnm_closure_inputs_exported`; new
  `tests/ps4/test_validate_workflow.py` (10 tests: clean baseline + targeted
  workflow/builder/repro mutations).
- Docs: `docs/ps4/packaging.md` (§8.1 job row, §8.4 env knobs, §9.5 table,
  §9.6 step 3) and `docs/ps4/video_backend_v2.md` (fix05 GNM/runtime closure
  paragraph) updated to the new GNM=ON default/closure.
- Evidence under `reports/evidence/fix05/agent41/` (small text/JSON only).

## Verification

Toolchain: Windows RDP (MINGW64_NT-10.0-20348, Git Bash 5.3.20), LLVM
clang/clang++ 20.1.8 (`C:/Program Files/LLVM/bin`), LLD 20.1.8, CMake 3.31.6,
Ninja 1.13.2, MinGW-w64 gcc/g++ 14.2.0 + ar/readelf/make (`C:/mingw64/bin`),
Python 3.12.10 (PyYAML 6.0.5, Mako 1.4.3), OpenOrbis v0.5.4 toolchain at
`C:/dgps4-cache/ci/oo/OpenOrbis/PS4Toolchain`, OpenH264 v2.6.0 pinned source
`652bdb77...`, FDK-AAC v2.0.3 source, glslang 16.7.0 (`C:/dgps4-cache/ci/glslang`).

### Static / host tests

- `bash -n scripts/ps4/ci/build-ps4-full-package.sh` -> rc=0.
- `python -m py_compile scripts/ps4/ci/validate-workflow.py scripts/ps4/ci/write_reproduce.py tests/ps4/test_bundle_reference.py tests/ps4/test_validate_workflow.py` -> rc=0.
- `python scripts/ps4/ci/validate-workflow.py` ->
  `validate-workflow: checked .github\workflows\build-ps4.yml (58 steps, 4 pinned actions, toolchain v0.5.4, 0 error(s))` / `OK`.
- `python tests/ps4/test_bundle_reference.py -v` -> 17 tests OK (includes new
  `test_gnm_closure_inputs_exported`; existing 5 `WriteReproduceTests` still pass).
- `python tests/ps4/test_validate_workflow.py -v` -> 10 tests OK.
- Workflow mutation negatives (`reports/evidence/fix05/agent41/validate-workflow-negative-tests.txt`):
  clean baseline rc=0, 13/13 single-invariant mutations rc=1 with the expected
  `ERROR:` (GNM env off, glslang step removed, yaml/mako removed, builder
  default ON dropped, `gnm_prepare.sh` source dropped, `sceGnmSubmitAndFlipCommandBuffers`
  gate removed, fail-fast diagnostic gate removed, presenter/movie-audio markers
  removed, `gnm-closure.txt` renamed, reproduce GNM export dropped, reproduce
  arg dropped, `build_opengnm_ps4.py` step removed).

### Real GNM=ON Orbis full-package build (fixture mode)

Command (script wrapper `work/fix05_agent41/run_gnm_on_build.sh`, from repo
root with env):
`OO_PS4_TOOLCHAIN=C:/dgps4-cache/ci/oo/OpenOrbis/PS4Toolchain`,
`PS4_OUT_DIR=.../work/fix05_agent41/out-on`,
`PS4_BUILD_ROOT=.../fix05_agent41/build-on`, `PS4_PACKAGE_MODE=fixture`,
`PS4_PACKAGE_DRY_RUN=0`, `PS4_SPLIT_RELEASE=0`, `PS4_RENDER_PS4_GNM=ON`,
`PS4_JOBS=8`, `OPENH264_SRC=...`, `AAC_SRC=...`,
`GLSLANG_ROOT=C:/dgps4-cache/ci/glslang`,
`PS4_PSBC_WORK=C:/dgps4-cache/ci/psbc-work`,
`PS4_PSBC_DIST=C:/dgps4-cache/ci/psbc-dist`; `bash scripts/ps4/ci/build-ps4-full-package.sh`.

Observed rc=0:
- `[ps4-full-package] GNM renderer enabled (DG_RENDER_PS4_GNM=ON): preparing opengnm-psbc, .sb shaders and libopengnm.a`
  then `[ps4-full-package] GNM shader set verified: 7 .sb files in .../build-on/shaders/sb (auto-compiled)`.
- opengnm-psbc built from pinned upstream
  (`opengnm-psbc 28697f00...`, `opengnm 4b295ca5...`, SPIRV-Headers `ce4f29cd...`,
  Vulkan-Headers `b32b336a...`): 91,369,077 B sha256
  `98254cfbc7d4d6553f1a7bee2a76178726bf5cdc8f7ae44f9a2742e0499b4493`.
  libopengnm.a 440,932 B sha256
  `fd82adff011490d6e279b05736dfbb92153c6a0fec82696b27ff31716f5f749f`
  (27 sources, `x86_64-pc-freebsd12-elf`, OpenGNM `4b295ca5...`).
- 7 shaders compiled/validated for target=base, GNM target mode 1: manifest
  sha256 `8cfd506e4228032e6230e67b6ec270e3d9ae130a50a5bf455af7a218e0bd3cd2`
  (identical to a2's); per-shader hashes in `gnm-on-closure.txt`.
- CMake configure log confirms OpenH264 + FDK-AAC software hooks enabled and
  OpenOrbis VideoOut backend enabled; 248/248 steps built `bin/drunken_goddess`.
- ELF 10,142,496 B sha256
  `91a2b60599faafade289b5dde63567eb12b27d7fd584768424f6c9d92be01163`
  (identical to a2's manual GNM=ON ELF). `gnm-on-imports.txt` shows DT_NEEDED
  `libSceGnmDriver.so` and UND `sceGnmSubmitAndFlipCommandBuffers`; markers
  `clear.frag.sb`, `dg_2d.vert.sb`, `dg_2d.frag.sb` present; GNM-OFF fail-fast
  string absent; `unified PS4 presenter active ...` and `movie audio path enabled: ...`
  present; defined symbols include
  `_ZN2dg5audio15Ps4AudioRuntime16openWithCallback...` and
  `_ZN2dg7runtime13mixMovieAudio...`.
- Packaging: `pkg_validate: 28 [OK] ({'Limit': 1, 'Hash': 25, 'Signature': 2}), 0 [FAIL]`,
  `pkg_extract: verified 22/22 staged inner-PFS files`; PKG 11,796,480 B sha256
  `a0f3b1854b123d5932bf3d40911718c9da750d1abb1963c58eee6a89f9ac41fb`.
  `SHA256SUMS.txt` includes all 7 `app0/assets/shaders/*.sb` entries.
- `build-info.txt`: `render_ps4_gnm=ON`, `gnm_backend=opengnm`,
  `gnm_closure_status=opengnm-verified`, `shader_sb_count=7`,
  `shaders_console_path=/app0/assets/shaders`, `shader_manifest_sha256=8cfd506e...`,
  `psbc_bytes=91369077`, `libopengnm_bytes=440932`, `shader_dir_source=auto-compiled`.
  (`openorbis_version=unknown` only because this manual toolchain lacks
  `.dgps4-openorbis-ci` metadata; CI install-openorbis-ci.sh writes it.)
- `reproduce.sh` records `render_ps4_gnm_at_build='ON'`,
  `glslang_root_at_build`, `psbc_work_at_build`, `psbc_dist_at_build`,
  `openh264_src_at_build`, `aac_src_at_build` and exports `PS4_RENDER_PS4_GNM='ON'`,
  `GLSLANG_ROOT`, `PS4_PSBC_WORK`, `PS4_PSBC_DIST`, `OPENH264_SRC`, `AAC_SRC`
  (no `PS4_SHADER_DIR` for auto-compiled shaders); `bash -n` rc=0.
- Evidence: `reports/evidence/fix05/agent41/gnm-on-{build-info,closure,imports,SHA256SUMS,reproduce.sh,shader-manifest.json,markers-check,cmake-configure.log,shader-validate.log,psbc-build-info,opengnm-ps4-build-info,build-summary}.txt`.

### Prebuilt-ELF + supplied-shader path

`PS4_ELF=.../out-on/drunken_goddess.elf PS4_SHADER_DIR=.../build-on/shaders/sb
PS4_RENDER_PS4_GNM=ON PS4_PACKAGE_MODE=fixture` -> rc=0; `gnm-closure.txt`
`shader_dir_source=user-supplied`, `gnm_closure_status=opengnm-verified`,
`build-info.txt` `gnm_backend=opengnm`, PKG 28/28, extract verified.
Evidence: `prebuilt-{closure,build-info,reproduce.sh}.txt`.

### Fail-closed negative gates (all rc=1)

`negative-gates-early.txt`:
- NEG1 default GNM=ON + prebuilt ELF without `PS4_SHADER_DIR` -> dies requiring
  the 7-shader `PS4_SHADER_DIR`.
- NEG2 `PS4_RENDER_PS4_GNM=OFF` without `PS4_ALLOW_GNM_OFF=1` -> dies with the
  GNM-required/fail-fast message.
- NEG3 invalid `PS4_RENDER_PS4_GNM=BOGUS` -> dies `must be 'ON' or 'OFF'`.
- NEG4 GNM=ON + prebuilt ELF + incomplete shader dir (1 of 7) -> dies
  `requires shader .../dg_2d.vert.sb (missing or empty ...)`.
- NEG5 GNM=ON + truncated ELF + full shader dir -> dies at the import gate
  (`does not import libkernel.so`).

### Real GNM-OFF diagnostic build + rejection of its ELF

- `PS4_RENDER_PS4_GNM=OFF PS4_ALLOW_GNM_OFF=1` with the same Orbis/OpenH264/AAC
  toolchain (fixture mode) -> `GNM_OFF_DIAG_RC=0`. Log lines:
  `WARNING: GNM renderer disabled (DG_RENDER_PS4_GNM=OFF, PS4_ALLOW_GNM_OFF=1 diagnostic override): using nullptr GCM hook stub`
  and `GNM-OFF diagnostic override: ELF carries the expected prepareTitle() fail-fast diagnostic`.
  ELF 9,849,264 B sha256 `2638e843b56eb5e95cc835e2bbb78cc8f1b447a235f393ed8db9f9b3164d866d`,
  PKG 11,010,048 B sha256 `d21effea7554142de0f8e7388cddae765dd3f6fa7cfdb1c06935b0e9da94b3aa`
  (28/28 `pkg_validate`, 15/15 extracted, no shaders staged).
  `gnm-closure.txt`: `render_ps4_gnm=OFF`, `gnm_backend=nullptr-hook`,
  `gnm_closure_status=diagnostic-gnm-off-allowed`, `gnm_off_failfast_diagnostic=present`,
  `note=diagnostic GNM-OFF override ... not a release ELF`;
  `build-info.txt`: `shader_dir_source=none`; `reproduce.sh` records
  `render_ps4_gnm_at_build='OFF'`, `allow_gnm_off_at_build=1` and exports
  `PS4_RENDER_PS4_GNM='OFF'` + `PS4_ALLOW_GNM_OFF='1'`.
  Its ELF has only `sceGnmSubmitDone` (no `sceGnmSubmitAndFlipCommandBuffers`),
  lacks `clear.frag.sb` and the unified-presenter marker, and contains
  `PS4 GNM renderer required but this build was configured with`.
  Evidence: `gnm-off-diagnostic-{closure,build-info,imports,reproduce.sh,summary}`.
- Feeding that real GNM-OFF ELF to the default GNM=ON prebuilt path
  (`PS4_ELF=.../out-off/drunken_goddess.elf`, valid 7-shader `PS4_SHADER_DIR`,
  no `PS4_ALLOW_GNM_OFF`) -> rc=1:
  `[ps4-full-package] GNM shader set verified: 7 .sb files ... (user-supplied)`
  then
  `[ps4-full-package] ERROR: .../drunken_goddess.elf is missing clear.frag.sb (GNM backend was not linked despite DG_RENDER_PS4_GNM=ON)`.
  Evidence: `gnm-on-rejects-gnm-off-elf.txt`.

### Console / hardware status

PS4 console verification is **PENDING** (no PS4 hardware in this helper
environment): the GNM=ON package has host-side Orbis ELF closure + PKG
validation only. Actual on-console boot/render/movie-audio playback must be
verified by the console-verification owners once the integrated package is
built.

## Handoff / Next steps

- Owner integrate `agent-41/help-fix05` (base `50a60f91`, only additive GNM
  closure changes; preserves a2/a50 AAC/OpenH264 and a43 movie-audio work).
  `git diff --stat` touches only `.github/workflows/build-ps4.yml`,
  `docs/ps4/{packaging,video_backend_v2}.md`,
  `scripts/ps4/ci/{build-ps4-full-package.sh,validate-workflow.py,write_reproduce.py}`,
  `tests/ps4/{test_bundle_reference.py,test_validate_workflow.py}`,
  `reports/evidence/fix05/agent41/` and this report.
- Re-run the CI `ps4-full-package` job on Linux (glslang install + PyYAML/Mako
  + PSBC codegen there) if needed; this run was on Windows Git Bash (real Orbis
  clang 20.1.8 + OpenOrbis v0.5.4) with rc=0.
- Do not set `PS4_ALLOW_GNM_OFF=1` in release jobs; it exists only for
  diagnostic comparison builds.
- Console-PENDING: verify the final integrated PKG (real bundle + prepared
  movies) boots, presents GNM frames and plays movie AAC audio on a PS4.
