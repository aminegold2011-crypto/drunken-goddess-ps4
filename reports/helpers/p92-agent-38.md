# p92-agent-38 — GNM-ON PS4 ELF build-path tests, ELF scoring/session wiring + strict entry audit

## Summary

Helper agent-38 delivered an independent, buildable **p95-lineage final candidate**
for p92 on branch `agent-38/help-p92`:

- Base: `origin/agent-54/help-p92` @ `b19544d5` (p95 `44401792` + a15 `RuntimeEngine` +
  a23 p29 entry wiring + p28 GNM port with 7 shaders + p95 packaging), merged at
  `8eec7ff4`; code commit `437e2021`.
- Added a48's **input-driven** `runtime_entry_flow.{h,cpp}` + `ps4_entry.cpp` overlay
  callback on top of the p95/p29/p86 tree (no `RecoveredFlowDriver` auto-flow), keeping
  `device_markers`, `--console-commands-check`, `--simulate-fatal`, memory telemetry,
  p28 telemetry/replay, and p86 scoring/session modules. Added host test
  `tests/ps4_app/test_runtime_entry_flow.cpp` and updated `docs/ps4/runtime_entry_v2.md`
  (16,052 bytes).
- Built the **GNM-ON PS4 runtime ELF** with OpenOrbis v0.5.4 + LLVM 20.1.8 +
  CMAKE 3.31.6/Ninja + glslang 16.7.0 + OpenGNM:
  **`drunken_goddess.elf` 8,422,760 bytes, sha256
  `277b75e170ae039b78419cc4c40b9b083cd8cd45b801aef1e16086085fcaf478`**,
  `render_ps4_gnm=ON`, `gnm_backend=opengnm`, 7 `.sb` shaders staged under
  `/app0/assets/shaders` (manifest sha256 `8cfd506e…0bd3cd2`), fake PKG 9,371,648 B
  (sha256 `ad912505…4a448e3`), `pkg_validate` 28/28 OK.
- Independent verification: a16 strict `entry_audit.py` source **10/10**, ELF **7/7**,
  state **5/5**; a49 `verify_p91_entry.py verify --p95` **49/49** (wiring 12/12,
  telemetry 5/5, ELF 2/2, p95 8/8, agent16 22/22); agent-38 ELF wiring checker
  **26/26**; agent-38 build-path checker **14/14** (GNM-ON + GNM-OFF switch);
  collector **8/8**; host ctest **189/189** excluding the pre-existing
  `#138 gameplay.scoring_ui` failure (190-test full run: 189 pass / 1 pre-existing fail).
- Hardware/console boot, GNM presentation on a PS4, and `/app0` runtime payload staging
  remain **PENDING** (documented below, not claimed as passing).

This tree fixes the two defects that made other candidates unsuitable as final:
a48 `078516f5` is p28-lineage (lacks p95 `device_markers`/p29 hooks and p86
scoring/session wiring; a49 `--p95` 6 checks fail), while a54 `b19544d5`
(ELF `931aa31a`) and a23/p91 `6d4211a` use auto-flow `RecoveredFlowDriver` that advances
7 transitions with no input and exits (a16/a14 finding).

## Findings

### Candidate comparison (evidence-based)

| Tree | ELF sha256 / bytes | Input-driven entry | p29 device_markers hooks | p86 scoring/session linked | Verdict |
|---|---|---|---|---|---|
| a48 `agent-48/p92` @ `078516f5` | `d6942f9a…` / 7,950,664 | yes (`runtime_entry_flow`) | **no** (p28 lineage) | **no** (`dg_scoring_ui`, p86 modules absent) | not final (a49 `--p95` fails 6) |
| a54 `agent-54/help-p92` @ `b19544d5` | `931aa31a…` / 8,424,032 | **no** (auto-flow) | yes | yes | not final (auto-flow) |
| **a38 `agent-38/help-p92` @ `437e2021`** | **`277b75e1…` / 8,422,760** | **yes** | **yes** | **yes** (core+session) | **final candidate** |

### ELF scoring/session/entry wiring (26/26 checks, `reports/evidence/p92-agent38/elf_wiring.json`)

Verified on the actual linked ELF with `llvm-nm --demangle` and `llvm-objdump -d`:

- **Entry → input router:** `main` at `0x20`; the present/overlay callback lambda
  `std::__1::__function::__func<main::$_3,...>::operator()` calls
  `dg::ps4app::dispatchEntryFlowInput(RuntimeEngine&, FrameState const&, ...)` at
  `0x4a3d` (symbol at `0xca180`). `selectEntryFlowCommand` (`0xca0b0`) is inlined.
- **Router → engine transitions:** `dispatchEntryFlowInput` has 12 direct callees,
  including `RuntimeEngine::{beginNewGame, launchGameplay, openSearch, completeSearch,
  pauseGame, openSettings, openSaveLoad, currentState}`; each transition API has
  exactly one direct caller: `dispatchEntryFlowInput`. No auto-flow driver exists.
- **Engine → session → scoring:**
  `RuntimeEngine::launchGameplay` (`0xc1f70`) ← `dispatchEntryFlowInput`;
  `RuntimeEngine::Impl::launch_gameplay` (`0xbf930`) ← `RuntimeEngine::launchGameplay`;
  `Impl::launch_gameplay` calls `run_full_round_scenario(unsigned long)` at `0xbfa05`
  (symbol `0x2539c0`).
  `run_full_round_scenario` calls `MainGameSession::MainGameSession`,
  `MainGameSession::enter_from_map`, `MainGameSession::hash_trace`,
  `MainGameSession::format_trace`, `StateMachine::step`; `BustBartenderState::on_enter`
  (session state 17) calls `dg::gameplay::scoring::evaluate_victory_coin_reward`
  (`0x2b2040`) at `0x26216a`.
- **Scoring symbols in ELF:** 146 `dg::gameplay::scoring::recovered::*` functions
  (`result_flow_json`, `apply_level_row`, `apply_game_over_growth`,
  `build_rank_thresholds`, `add_battle_xp`, `get_effective_trick_rank`, …) and 134
  `dg::gameplay::scoring::*` functions (`evaluate_victory_coin_reward`, `GrowthGauge`,
  `CoinAnimator`, `trick_rank_thresholds`, …). `apply_fam_overkill` (event_runtime) is
  present; `apply_level_row` ← `add_battle_xp`; `build_rank_thresholds` ←
  `get_effective_trick_rank` / `trick_rank_thresholds`.
- **Telemetry:** `RuntimeStateTelemetry::enter` (`0xd6680`) has 9 callers: 8
  `RuntimeEngine::Impl` transitions (`begin_new_game`, `complete_search`,
  `launch_gameplay`, `open_save_load`, `open_search`, `open_settings`, `pause_game`,
  `run_boot_to_title`) + entry; host telemetry log has 9 STATE records
  (boot→title→menu→bar→search→result→pause→settings→save_load, coverage 9/9) and one
  `STATE_SUMMARY`.
- **p29 device markers:** 13/13 marker/p29 symbols present; call sites verified in
  `Ps4RuntimePorts`: `format_audio_marker` (prepareTitle), `format_pad_marker`
  (prepareTitle/stepFrame/shutdownTitle), `format_video_marker` (stepFrame),
  `format_saves_marker` (enterInteractive), `format_cleanup_marker` (shutdownTitle),
  plus `format_console_commands_payload`, `run_console_commands_checks`,
  `measure_file_bytes`.
- **Observation / gap:** `dg::scoring_ui` (`src/scoring_ui/scoring_ui.cpp` +
  `recovered_result_composition.cpp`) has **0 symbols in the ELF**: it is a separate
  CMake target `dg_scoring_ui` not in the `drunken_goddess` link closure (linked only
  by scoring_ui tests/tools). Runtime scoring/session wiring goes through `dg_scoring`
  (`scoring.cpp` + `scoring_recovered.cpp`) via `run_full_round_scenario`. If the final
  console runtime is expected to exercise `recovered_result_composition` on the ELF
  side, that integration remains to be done (flagged for owner/p93; not hidden).

### Build-path findings (`build_paths.json`, 14/14)

- `PS4_RENDER_PS4_GNM` switch verified both ways:
  - **ON** (default): `gnm_backend=opengnm`, `shader_sb_count=7`,
    `shaders_console_path=/app0/assets/shaders`, `psbc_sha256=c5716cec…f57775`
    (91,374,197 B), `libopengnm_sha256=fd82adff…f749f` (440,932 B), 7 `.sb` staged
    with hashes matching `shader-manifest.json` (sha256 `8cfd506e…0bd3cd2`, target
    `base`), `SHA256SUMS.txt` 23 entries all match, ELF DYN x86-64 with 6 PS4
    `DT_NEEDED` libs (`libkernel`, `libSceAudioOut`, `libScePad`, `libSceUserService`,
    `libSceVideoOut`, `libSceGnmDriver`) and 14 `sceGnm*` imports, `pkg_validate`
    28 `[OK]` / 0 `[FAIL]`.
  - **OFF** (`PS4_RENDER_PS4_GNM=OFF`): `render_ps4_gnm=OFF`,
    `gnm_backend=nullptr-hook`, ELF 8,129,304 B sha256
    `528508481f4240156409b1ada23ffdef4a14c61e07f67162533731c35acd76c6`, PKG 8,912,896 B,
    28/28 `pkg_validate`, **0** `opengnm`/`Ps4GnmBackend`/`Ps4GnmDevice` symbols,
    1 `sceGnm` import (`sceGnmSubmitDone` via stub), no `app0/` shader staging.
    (`dg::render::createPs4GcmBackend()` stub symbol remains in OFF mode by design.)
- Static checks: `bash -n` on `gnm_prepare.sh`, `build-ps4-runtime.sh`,
  `build-ps4-full-package.sh` OK; `validate-workflow.py` OK (52-step workflow, 4 pinned
  actions, toolchain v0.5.4, 0 errors); `GNM_SHADER_SET` has all 7 shaders;
  `compile_shaders.py` has 7 entries and all 7 `.glsl` sources exist (incl.
  `dg_scene3d.vert/frag`).
- OpenGNM pinned checkouts: opengnm-psbc `28697f00…`, opengnm `4b295ca5…`,
  SPIRV-Headers `ce4f29cd…`, Vulkan-Headers `b32b336a…`.
- Toolchain copy lacks `.dgps4-openorbis-ci` marker, so `build-info.txt` reports
  `openorbis_version=unknown` / `openorbis_sha256=unknown` (same as a54).
- OELF/eboot/PKG hashes differ across hosts (my OELF `4b5e48b1…`, eboot `f1100861…`,
  PKG `ad912505…`); the ELF is the deterministic cross-host reference.

### Host tests and audits

- Host build (MinGW g++ 14.2 + Ninja Release, `DG_BUILD_TESTS=ON`): 630 build steps OK;
  `dg_ps4_runtime_entry_flow_tests` PASS with 9 STATE records (coverage 9/9) written to
  `entry_flow_telemetry.log`.
- `ctest`: **190 tests, 189 pass, 1 fail** — only pre-existing `#138
  gameplay.scoring_ui` (`test_scoring_ui.cpp:456/496/942`, bound-hash/status-rows
  mismatch present on the p95+a15 baseline and a23/p91); excluding it: **189/189 pass**
  (`host-ctest-excl138-189.log`).
- a16 `entry_audit.py`: source 10/10, elf 7/7 (10/10 flow symbol groups, 14 GNM imports,
  6 PS4 DT_NEEDED, `RuntimeStateTelemetry`, `Ps4VideoPresenter`), state 5/5.
- a49 `verify_p91_entry.py`: wiring 12/12, p95 8/8, combined `verify --p95` 49/49.
- `collect_delivery.py`: 8/8 at clean tree `437e2021` (`dirty_files=0`).

## Changes

Branch `agent-38/help-p92` (base merge `8eec7ff4` of `origin/agent-54/help-p92`
@ `b19544d5`; code commit `437e2021`):

- `src/ps4_app/runtime_entry_flow.h`, `src/ps4_app/runtime_entry_flow.cpp` (new):
  `EntryFlowCommand`, `selectEntryFlowCommand`, `dispatchEntryFlowInput` — translates
  fresh `FrameState` `just_pressed` edges (Confirm/Cancel/Menu/TabRight/Quit) into
  `RuntimeEngine` transitions.
- `src/ps4_app/ps4_entry.cpp`: input-driven `RuntimeEntryBridge` on p95 base; keeps a23
  p29 hooks (`--console-commands-check`, `--simulate-fatal`, memory snapshot,
  `fatalError`/`lastFrameOk`/`inputError`), `device_markers`, `RuntimeStateTelemetry`,
  GNM `overlay_callback` → `D04RenderSink`, `repo_root=/app0`,
  `allow_missing_assets=false`, explicit `--movies-manifest` pass-through.
- `src/ps4_app/ps4_runtime_ports.{h,cpp}`: added `inputState()` / `inputError()` +
  `idle_input_state`; forward-declared `dg::input::FrameState`.
- `src/ps4_app/CMakeLists.txt`, `tests/ps4_app/CMakeLists.txt`,
  `tests/ps4_app/test_runtime_entry_flow.cpp` (new): router + host flow test (9 states).
- `docs/ps4/runtime_entry_v2.md`: rewritten for the input-driven flow, GNU build path,
  p95/p29/p86 wiring, and hardware-PENDING status (16,052 B).
- `tools/ps4/p92/agent38/verify_elf_wiring.py` (new): deterministic ELF symbol + xref
  verifier (26 checks).
- `tools/ps4/p92/agent38/verify_build_paths.py` (new): deterministic static + GNM-ON +
  GNM-OFF build-path verifier (14 checks).
- `reports/evidence/p92-agent38/`: build-info, SHA256SUMS, shader manifest, pkg log,
  readelf header, imports, `gnm-build.log`, `gnm-off-build-info.txt`,
  `gnm-off-build.log`, telemetry, host ctest logs (full 190 + 189-excl-138), strict
  audit JSONs, ELF wiring + build-path JSON/MD, toolchain versions, delivery JSON/MD,
  and the report file below.

No game binaries or media are committed (ELF/OELF/eboot/PKG remain under
`C:\dgps4-a38\p92-work\gnm-out\`; evidence has hashes/metadata/logs only).

## Verification

Exact commands run (Git Bash for the PS4 build; PowerShell otherwise):

```powershell
# host build + tests
cmake -S repo -B C:\dgps4-a38\build-p92 -G Ninja -DCMAKE_BUILD_TYPE=Release `
  -DDG_BUILD_TESTS=ON -DCMAKE_C_COMPILER=gcc -DCMAKE_CXX_COMPILER=g++
cmake --build C:\dgps4-a38\build-p92
C:\dgps4-a38\build-p92\bin\dg_ps4_runtime_entry_flow_tests.exe C:\dgps4-a38\p92-work\entry_flow_telemetry.log
ctest --test-dir C:\dgps4-a38\build-p92 -j 8 --output-on-failure          # 189/190 (pre-existing #138)
ctest --test-dir C:\dgps4-a38\build-p92 -E '^gameplay\.scoring_ui$' -j 8 --output-on-failure  # 189/189
```

```bash
# GNM-ON build (GNM-OFF: same script with PS4_RENDER_PS4_GNM=OFF and separate OUT/BUILD dirs)
OO_PS4_TOOLCHAIN=/c/dgps4-a38/p92-toolchain/OpenOrbis/PS4Toolchain \
GLSLANG_VALIDATOR=/c/dgps4-a38/p92-toolchain/glslang/bin/glslang.exe \
PS4_PSBC_WORK=/c/dgps4-a38/p92-toolchain/psbc-work \
PS4_PSBC_DIST=/c/dgps4-a38/p92-toolchain/psbc-dist \
PS4_OUT_DIR=/c/dgps4-a38/p92-work/gnm-out PS4_BUILD_ROOT=/c/dgps4-a38/p92-work/gnm-build \
PS4_JOBS=8 PS4_CMAKE_GENERATOR=Ninja \
bash scripts/ps4/ci/build-ps4-runtime.sh
# -> 236 targets; ELF 8422760 B sha256 277b75e1…; 7 .sb; PKG 9371648 B; 28 pkg_validate OK
```

```powershell
# strict audits
python C:\dgps4-a38\p92-work\entry_audit.py source --repo-root repo --out p92-work\source_audit.json   # 10/10
python C:\dgps4-a38\p92-work\entry_audit.py elf --elf p92-work\gnm-out\drunken_goddess.elf --out p92-work\elf_audit.json  # 7/7
python C:\dgps4-a38\p92-work\entry_audit.py state --log p92-work\entry_flow_telemetry.log --out p92-work\state_audit.json  # 5/5
python C:\dgps4-a38\p92-work\verify_p91_entry.py verify --repo-root repo `
  --log p92-work\entry_flow_telemetry.log --elf p92-work\gnm-out\drunken_goddess.elf --p95 `
  --strict-script p92-work\entry_audit.py --strict-out p92-work\verify_strict_audit.json --out p92-work\a49_verify.json  # 49/49
# helper verifiers + baseline collector
python repo\tools\ps4\p92\agent38\verify_elf_wiring.py --elf p92-work\gnm-out\drunken_goddess.elf --out p92-work\elf_wiring.json --md p92-work\elf_wiring.md  # 26/26
python repo\tools\ps4\p92\agent38\verify_build_paths.py --repo-root repo --gnm-on p92-work\gnm-out --gnm-off p92-work\gnm-off-out --gnm-log p92-work\gnm-build.log --gnm-off-log p92-work\gnm-off-build.log --out p92-work\build_paths.json --md p92-work\build_paths.md  # 14/14
python tools\ps4\p92\collect_delivery.py --artifacts p92-work\gnm-out --repo-root repo --host-log p92-work\host-ctest-excl138.log --gnm-log p92-work\gnm-build.log --audit-json p92-work\source_audit.json --audit-json p92-work\elf_audit.json --audit-json p92-work\state_audit.json --out-json p92-work\delivery.json --out-md p92-work\delivery.md  # 8/8
```

Artifact hashes (GNM-ON, `gnm-out/`):

| artifact | bytes | sha256 |
|---|---:|---|
| `drunken_goddess.elf` | 8,422,760 | `277b75e170ae039b78419cc4c40b9b083cd8cd45b801aef1e16086085fcaf478` |
| `drunken_goddess.oelf` | 8,654,968 | `4b5e48b1ccbd1f249ed3ed00a76b96578d490884a664702c96263025d89d5c90` |
| `drunken_goddess.eboot.bin` | 6,785,776 | `f11008613997e73836cec84ca30a2d2d53cd5dd114c42bc75d80fed85d108932` |
| `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg` | 9,371,648 | `ad9125056c1be0d0700f65e9d3e9eb8489836d5052d2bc28a25117a6bea448e3` |
| `shader-manifest.json` | 3,059 | `8cfd506e4228032e6230e67b6ec270e3d9ae130a50a5bf455af7a218e0bd3cd2` |

7 `.sb` shader hashes: `clear.frag.sb` `be391a2b…c2630`, `dg_2d.vert.sb` `7a93aa8f…9540d`,
`dg_2d.frag.sb` `411de9fa…30192`, `tri_static.vert.sb` `dbc2c7f4…13183c`,
`tri_static.frag.sb` `a85b5ac8…3200f`, `dg_scene3d.vert.sb` `78423400…abc9e3`,
`dg_scene3d.frag.sb` `3bde9545…3e12fb`.

GNM-OFF switch (`gnm-off-out/`): ELF 8,129,304 B sha256
`528508481f4240156409b1ada23ffdef4a14c61e07f67162533731c35acd76c6`; PKG 8,912,896 B
sha256 `1679aa46b36d2c471612302eba1d93cbd27f90ec2c28419335b685b813cc3ee2`;
`pkg_validate` 28/28; no OpenGNM symbols; no shader staging.

## Handoff / Next steps

- **Owner a48 / p93 a51:** adopt `agent-38/help-p92` @ `437e2021` (evidence commit
  follows) as the final p95-based p92 tree. The final GNM-ON ELF to package/ship is
  `C:\dgps4-a38\p92-work\gnm-out\drunken_goddess.elf` (8,422,760 B, sha256
  `277b75e1…af478`) with the 7 `.sb` shaders in `gnm-out/app0/assets/shaders/`
  (manifest `8cfd506e…`). Do **not** publish v2.1 from `931aa31a` (auto-flow) or
  `d6942f9a` (no p29/p86 modules).
- **Independent rebuild requested:** a16/a59 can rebuild from `origin/agent-38/help-p92`
  with `scripts/ps4/ci/build-ps4-runtime.sh` (GNM ON default, OpenOrbis v0.5.4,
  glslang 16.7.0, OpenGNM) and should reproduce ELF `277b75e1…` exactly (OELF/eboot/PKG
  vary by host).
- **Known gap to decide:** `dg_scoring_ui` (`recovered_result_composition.cpp`) is not
  in the `drunken_goddess` link closure (see Findings). If console result composition
  must run that code path, link/route it in `dg_ps4_app` and re-run
  `verify_elf_wiring.py` (expect `dg::scoring_ui::` symbols) + host tests.
- **Console PENDING (not verified, no PS4 hardware):** install/boot of the fake PKG,
  GNM presentation on console, input-driven flow under DualShock 4, and `/app0` payload
  staging. `RuntimeEngine(allow_missing_assets=false, repo_root=/app0)` still needs
  `/app0` data/analysis/fonts/`.dgpack` payload (font atlas manifest+atlas,
  `data/ui/font_manifest.json`, `analysis/ui/runtime/ui_texture_index.json` +
  `p18_flow_bindings.json`/layouts, `analysis/gameplay/story_bundle.json`,
  `data/audio/audio_cue_manifest.json`, `analysis/video/prepared_movies_manifest.json`);
  p95 packaging stages only `assets/shaders/` (+ existing movies/assets flow) into the
  fake PKG. Boot will fail initialisation on console until that payload staging lands.
- **Evidence:** `reports/evidence/p92-agent38/` (audits, build-path and ELF-wiring
  reports, logs, delivery manifest). Re-run the two helper verifiers above against any
  rebuilt ELF/artifact dir to re-check wiring and build paths.
