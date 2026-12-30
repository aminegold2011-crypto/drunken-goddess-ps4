# p92 — GNM-ON PS4 ELF final build verification, host/build-path tests & strict entry audit (helper agent-45)

## Summary

Independent p92 helper verification on branch `agent-45/help-p92` (base
`origin/agent-23/p91` @ `6d4211a6`: p95 `44401792` + a15 `dc04093e`/`f964d46c`
RuntimeEngine/ports/telemetry + p91 owner `6d4211a` PS4 entry wiring + p86
scoring lineage), plus the p28 GNM-ON port copied verbatim from
`origin/agent-13/p28` @ `5b7ab1b0` and the GNM CI wiring.

Confirmed on this RDP (all reproduced locally, logs committed under
`reports/evidence/p92-agent-45/`):

- **Final GNM-ON PS4 ELF builds**: `drunken_goddess.elf`, **8,424,032 bytes**,
  sha256 `931aa31a926ac65d4461beb297b683c83830df1f5095d34d13603bd21edb12db`.
  This is the p95/p29-based tree (device markers + p86 scoring + real
  RuntimeEngine entry), not the older p28-lineage `agent-48/p92 @078516f5` ELF.
  The hash independently matches the builds reported by a16 and a51 from the
  same base + minimal GNM port.
- `build-info.txt`: `render_ps4_gnm=ON`, `gnm_backend=opengnm`,
  `shader_sb_count=7`, `shader_manifest_sha256=8cfd506e4228032e6230e67b6ec270e3d9ae130a50a5bf455af7a218e0bd3cd2`,
  `pkg_validate_ok_checks=28`, `packaging=ok`.
- **Strict agent-16 audit passes**: source **10/10**, ELF **7/7**, state
  **5/5**, combined `verify` **22/22**; audit tool unit tests **14/14**.
- **Host build + ctest** (MSVC 2022 19.44.35230 + Ninja, Release,
  `DG_BUILD_TESTS=ON`): 612 build steps, **188/189 tests pass**; the only
  failure is the known pre-existing `#138 gameplay.scoring_ui` (9/11 sub-tests,
  3 failed checks in `game_over_growth_and_choice` and
  `board_score_bindings_and_count_steps`), already present on the p95/a15
  baseline and untouched by this slice.
- **Hardware/console execution remains PENDING** — no PS4 hardware run was
  performed; no hardware pass is claimed.

## Findings

- GNM-ON runtime build requires only the six GNM files from p28
  `5b7ab1b0` on top of `6d4211a6` for a buildable ELF:
  `scripts/ps4/ci/gnm_prepare.sh`, `scripts/ps4/ci/build-ps4-runtime.sh`,
  `scripts/ps4/opengnm/build_psbc.py`,
  `src/render/ps4/scripts/compile_shaders.py`,
  `src/render/ps4/shaders/dg_scene3d.{vert,frag}.glsl`.
  `compile_shaders.py` builds **7** `.sb` shaders (`clear.frag`, `dg_2d.vert`,
  `dg_2d.frag`, `tri_static.vert`, `tri_static.frag`, `dg_scene3d.vert`,
  `dg_scene3d.frag`), all validated for PS4 base target (`validate_sb: 7
  shader binary(ies) valid for PS4 target=base`, GNM target mode 1) and staged
  under `app0/assets/shaders` (`/app0/assets/shaders` on console).
- `build-ps4-runtime.sh` links the real OpenGNM backend:
  `libopengnm.a` 440,932 B sha256
  `fd82adff011490d6e279b05736dfbb92153c6a0fec82696b27ff31716f5f749f`;
  ELF has all six PS4 `DT_NEEDED` libs (`libkernel`, `libSceGnmDriver`,
  `libSceVideoOut`, `libSceAudioOut`, `libScePad`, `libSceUserService`) and 14
  `sceGnm*` imports including `sceGnmSubmitAndFlipCommandBuffers`,
  `sceGnmSubmitDone`, `sceGnmFlushGarlic`.
- Local host rebuild of `opengnm-psbc.exe` (MinGW gcc 14.2.0, make 4.4.1)
  produced 91,374,197 bytes sha256
  `b7d8acca74e1b07c9a0de3de90aa7e72a0c461c19609d13358b1a58b5cb89b1e`
  (host-binary hash differs from another machine's build; the compiled `.sb`
  set and `shader-manifest.json` sha256 are deterministic and match a16/a51
  exactly: `8cfd506e…`).
- Strict ELF audit detail: `e_type=3` (ET_DYN), `e_machine=62` (EM_X86_64),
  `entry=0xb9678`, global `FUNC main` defined, `gnm_imports=14`,
  `gnm_backend_symbols` all true (`createPs4GcmBackend`, `Ps4GnmBackend`,
  `Ps4GnmDevice`), presenter/telemetry symbols
  (`Ps4VideoPresenter`, `Ps4VideoPresentation`, `RuntimeStateTelemetry`) true,
  and `real_flow_symbols` **10/10 groups** incl. critical `boot`, `gameplay`,
  `ui`, `story_event` (missing none).
- State telemetry (`dg_ps4_entry_real_flow_tests.exe <log>`): 9 `STATE`
  records `boot > title > menu > bar > search > result > pause > settings >
  save_load`, coverage `1/9..9/9`, and exactly one `STATE_SUMMARY
  transitions=9 coverage=9/9 missing=none current=save_load`. Note: the test
  appends to the given log path; it must be a fresh/non-existent file to keep
  exactly 9 STATE records (a second run against the same file doubled the
  records and failed its own count assertions — clean-path rerun passed).
- CI wiring validated statically: `python scripts/ps4/ci/validate-workflow.py`
  → `checked .github\workflows\build-ps4.yml (53 steps, 4 pinned actions,
  toolchain v0.5.4, 0 error(s))` / `OK`; `bash -n` clean for
  `gnm_prepare.sh`, `build-ps4-runtime.sh`, `build-ps4-full-package.sh`.
- **Open issues flagged to owner/next steps (not fixed by this helper slice):**
  - **Entry flow is scripted, not input-driven (a14 finding, unverified):**
    `src/ps4_app/ps4_entry.cpp` in `6d4211a` drives seven transitions via
    `RecoveredFlowDriver` one per frame and exits when complete, ignoring
    polled DualShock 4 / replay input. Strict audit passes but this is a
    scripted 8-frame demo path, not real player input; needs owner follow-up.
  - **Console `/app0` payload is not staged by the build:** RuntimeEngine
    fail-closed reads `/app0/data/ui/font_manifest.json`,
    `/app0/analysis/fonts/...`, `/app0/analysis/ui/runtime/...`,
    `/app0/analysis/gameplay/story_bundle.json`,
    `/app0/analysis/video/prepared_movies_manifest.json`,
    `/app0/data/audio/audio_cue_manifest.json`; the runtime package currently
    stages only eboot/sce_sys/sce_module/assets-shaders, so on-console overlay
    rendering will fail explicitly (by design, no synthetic fallback) until
    real converted bundles/font atlases and analysis manifests are packaged.
  - **p28 scene3d GNM runtime sources** (`src/render/ps4/gnm_scene3d*`,
    `ps4_scene3d_main.cpp`, `src/render/scene3d/*`, `third_party/stb/*` image
    headers) are **not** in this minimal ELF slice; the seven shader binaries
    (incl. `dg_scene3d.*.sb`) compile/validate/stage, but scene3d runtime
    code remains p28-only (a10 is evaluating the full port for host MSVC).
  - `build-ps4-full-package.sh` default-GNM path was validated statically only
    (syntax + `validate-workflow.py`), not executed end-to-end on this VM;
    `build-ps4-runtime.sh` was executed end-to-end.
  - `SHA256SUMS.txt` from `build-ps4-runtime.sh` lists only the 5 shaders in
    `GNM_SHADER_SET`; all 7 `.sb` files are compiled, validated in
    `shader-manifest.json`, and copied into the package stage (minor p28
    script gap).
  - Copied OpenOrbis toolchain lacks `.dgps4-openorbis-ci`, so `build-info.txt`
    prints `openorbis_version=unknown` even though the workflow pins/installs
    v0.5.4 and the toolchain holds v0.5.4 headers/libs/link.x.
  - Hardware run / GNM output verification and console payload remain PENDING.

## Changes

- Rebased `agent-45/help-p92` onto `origin/agent-23/p91 @6d4211a6` (replacing
  the earlier `1f14c817` base) and ported verbatim from
  `origin/agent-13/p28 @5b7ab1b0`:
  - `scripts/ps4/ci/gnm_prepare.sh` (new): PSBC build, 7-shader compile +
    `validate_sb.py` manifest, OpenGNM Orbis `libopengnm.a` build, shader
    staging.
  - `scripts/ps4/ci/build-ps4-runtime.sh`: GNM ON default
    (`PS4_RENDER_PS4_GNM:-ON`), `prepare_gnm_toolchain`, `GNM_CMAKE_ARGS`,
    `DG_RENDER_PS4_GNM=$RENDER_GNM`, shader/import marker assertions,
    `app0/assets/shaders` staging, build-info GNM fields/hashes.
  - `scripts/ps4/opengnm/build_psbc.py` (deterministic build-info flag hunk),
    `src/render/ps4/scripts/compile_shaders.py` (7-shader GNM set),
    `src/render/ps4/shaders/dg_scene3d.{vert,frag}.glsl`.
- GNM CI wiring on top of the p95 tree:
  - `scripts/ps4/ci/build-ps4-full-package.sh`: default
    `PS4_RENDER_PS4_GNM=ON`, sources `gnm_prepare.sh`, runs
    `prepare_gnm_toolchain`, adds `GNM_CMAKE_ARGS`, sets
    `SHADER_DIR=$OUT_DIR/app0/assets/shaders`, emits GNM build-info fields,
    keeps p95 split-release/prepared-movies/extra-files behavior.
  - `.github/workflows/build-ps4.yml`: `ps4-runtime` timeout 45m and
    `ps4-full-package` 60m; both jobs install `python3-yaml python3-mako` and
    run `scripts/ps4/ci/install-glslang-ci.sh`.
  - `scripts/ps4/ci/validate-workflow.py`: requires `gnm_prepare.sh` needles,
    runtime/full-package builder GNM needles, glslang + yaml/mako steps.
- Vendored `tools/ps4/p28/agent16/{entry_audit.py,test_entry_audit.py,README.md}`
  verbatim from `origin/agent-16/help-p93 @b6e54595`
  (`entry_audit.py` sha256 `29003adc…`).
- Committed evidence under `reports/evidence/p92-agent-45/`:
  `entry_audit_{source,elf,state,verify}.json`, `entry_audit_unit_tests.txt`,
  `telemetry.log` (9 STATE + 1 STATE_SUMMARY), `build-info.txt`,
  `SHA256SUMS.txt`, `shader-manifest.json`, `shader-validate.log`,
  `drunken_goddess.imports.txt`, `drunken_goddess.readelf-header.txt`,
  `opengnm-ps4-build-info.txt`, `psbc-build-info.txt`,
  `validate-workflow.txt`, `host_ctest_tail.txt`, `host_tests_summary.txt`.
  No ELF/binary/game assets are committed.

## Verification

Environment: Windows Server 2022 RDP a45; OpenOrbis PS4 toolchain (copied from
agent-59, v0.5.4), glslang **16.7.0**, LLVM/clang + LLD **20.1.8**, CMake
**3.31.6**, Ninja **1.13.2**, Python 3.12.10 (PyYAML 6.0.5, Mako 1.4.3), MinGW
gcc 14.2.0 / make 4.4.1, MSVC **19.44.35230** (VS 2022 Enterprise).

1. GNM-ON PS4 runtime ELF build (Git Bash, `scripts/ps4/ci/build-ps4-runtime.sh`
   with `OO_PS4_TOOLCHAIN=<p92-toolchain>/OpenOrbis/PS4Toolchain`,
   `GLSLANG_ROOT=<p92-toolchain>/glslang`,
   `PS4_PSBC_WORK`/`PS4_PSBC_DIST` caches, `PS4_CLANG/CXX/LD/AR/RANLIB` to
   `C:/Program Files/LLVM/bin/*.exe`, `PYTHON=C:/hostedtoolcache/windows/Python/3.12.10/x64/python.exe`,
   `PS4_OUT_DIR=…/p92-out`, `PS4_BUILD_ROOT=…/p92-build`, `PS4_JOBS=8`):

   ```text
   [ps4-runtime] GNM renderer enabled (DG_RENDER_PS4_GNM=ON): preparing opengnm-psbc, .sb shaders and libopengnm.a
   validate_sb: 7 shader binary(ies) valid for PS4 target=base (GNM target mode 1)
   [ps4-runtime] runtime ELF/OELF/eboot + fake PKG complete (28 pkg_validate checks OK)
   EXIT=0
   ```

   Results: ELF 8,424,032 B sha256 `931aa31a926ac65d4461beb297b683c83830df1f5095d34d13603bd21edb12db`;
   OELF 8,656,656 B sha256 `0d789480fea07a0a91842d71acd911f41e157b90738a5f4603949111680f4c47`;
   eboot 6,786,192 B sha256 `1bf8bca77b12f524a72a9c1519f56f7ada971147a9d4071755d64eeb303be5d0`;
   fake PKG 9,371,648 B sha256 `d5485fb0287d6a9ffa4cec845da910059dad8e111610abbe7f2659253b137030`.

2. Strict entry audit (agent-16 tool) on the built ELF and fresh host log:

   ```text
   python tools/ps4/p28/agent16/entry_audit.py source --repo-root .   -> [PASS] source: 10/10
   python tools/ps4/p28/agent16/entry_audit.py elf --elf drunken_goddess.elf -> [PASS] elf: 7/7
   python tools/ps4/p28/agent16/entry_audit.py state --log telemetry.log -> [PASS] state: 5/5
   python tools/ps4/p28/agent16/entry_audit.py verify …                -> [PASS] verify: 22/22
   python tools/ps4/p28/agent16/test_entry_audit.py                    -> Ran 14 tests … OK
   ```

3. Host MSVC/Ninja Release build + ctest (`-DDG_BUILD_TESTS=ON`, 612 build
   steps):

   ```text
   99% tests passed, 1 tests failed out of 189
   138 - gameplay.scoring_ui (Failed)   # pre-existing; 9/11 sub-tests, 3 failed checks
   ```

   Direct PS4-app test runs: `dg_ps4_entry_real_flow_tests` rc=0
   (`PASS log=…/telemetry.log`), `dg_ps4_runtime_engine_tests` rc=0,
   `dg_ps4_state_telemetry_tests` rc=0, `dg_device_markers_tests` rc=0,
   `dg_ps4_runtime_real_flow_tests` rc=0 (`telemetry_coverage=9/9`),
   `dg_replay_runtime_input_tests` rc=0 (`checks=261 failures=0`),
   `dg_ps4_app_tests` rc=0.

4. CI/workflow checks: `python scripts/ps4/ci/validate-workflow.py` →
   `validate-workflow: OK` (53 steps, 4 pinned actions, toolchain v0.5.4,
   0 errors); `bash -n` rc=0 for the three PS4 CI scripts.

## Handoff / Next steps

- Final p92/p93 integration should adopt the p95/p29-based tree:
  `agent-23/p91 @6d4211a6` + the six GNM files (or this branch
  `agent-45/help-p92`, which additionally carries GNM CI wiring and strict
  audit evidence). Do **not** use the older p28-lineage ELF
  `d6942f9a…`/7,950,664 B as the final p29+p28 artifact.
- Owner/next agents should address the a14 scripted-entry semantic finding
  (make `ps4_entry.cpp` input-driven through `RuntimeInput`/DualShock 4
  instead of auto-advancing one transition per frame), and decide whether to
  merge a10's full scene3d GNM source port (`gnm_scene3d*`, `src/render/scene3d/*`,
  `third_party/stb/*` headers) into the final tree; the 7-shader ELF already
  builds and passes strict audits without those runtime sources.
- Console `/app0` payload staging (font atlas/texture `.dgpack` bundles,
  `data/ui/font_manifest.json`, `analysis/**` manifests) and a real PS4
  hardware run remain PENDING; only hardware execution can close that item.
- Minor cleanups left for follow-up: extend `GNM_SHADER_SET` checksum list to
  all 7 `.sb` files; add the `.dgps4-openorbis-ci` marker to copied toolchains
  if `openorbis_version` in build-info is desired.
