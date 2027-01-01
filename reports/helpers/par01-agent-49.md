# par01-agent-49 — P01-D: Dynamic entry/RuntimeEngine wiring trace vs original exe entry

## Summary

Scope: helper agent-49 on `par01` row **P01-D (entry wiring trace)**. I traced the
merged candidate's entry/runtime stack dynamically on host, disassembled the
original shipping executable's entry chain for comparison, audited
`docs/ps4/runtime_entry_v2.md` against the candidate source, and probed the
candidate packaging defaults against the delivered final PKG payload.

**Pins**

- Delivered candidate worktree `C:\dgps4-a49\work\par01_agent49\cand` @ local
  merge `d465ad5d` of p95 `origin/agent-2/p95` @ `2c594d42` + p93
  `origin/agent-51/p93` @ `d8d0a25f`. `origin/main` is stale at `eb38eb2d` and
  does not contain p93/p95; this report branch `agent-49/help-par01` starts from
  `eb38eb2d`.
- Final package evidence pins (from p93/p95 reports and
  `reports/evidence/p93/`): PKG `c1d9a22a`, embedded app ELF `a1b86d9f`,
  package source `5ad3c14a`.
- Original shipping exe
  `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
  151,393,064 B, sha256
  `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`.
  Launcher `PUKEY_GODDESS_SHOT_TRICK.exe`, 736,048 B, sha256
  `dfbaba080d024d80800c4b28fb36b13369e474a72083ab16439cbe0223a7c41a`.

**Truthful verdicts for P01-D**

| Item | Verdict | Basis |
|---|---|---|
| Port host entry/runtime composition (`RuntimeFacade` -> `RuntimeEngine` -> recovered Boot->Title->9-state flow, telemetry, fail-fast, rollback, shutdown) | **PASS (host)** | Dynamic harness `par01_trace.exe` + 8 built host test binaries all exit 0; telemetry 9/9 states |
| Port PS4-only entry wiring (`ps4_entry.cpp`, `ps4_runtime_ports.cpp`) | **PASS (compile-only) / console BLOCKED** | `clang++ -fsyntax-only -DDG_TARGET_PS4=1 -DDG_PS4_GNM=1` exit 0 on both files; no PS4 hardware run; these files are not in the host build |
| Original exe entry chain captured (CRT -> WinMain -> GuardedMain -> LaunchEngineLoop inner -> dmp/tick loop) | **PASS (read-only disassembly)** | Exact VAs/imports/strings in section 1; full instruction-level FEngineLoop phase equivalence **BLOCKED** (only partial callee mapping done) |
| Entry wiring doc `docs/ps4/runtime_entry_v2.md` vs candidate `ps4_entry.cpp` | **MISMATCH** | 6 concrete drifts listed in section 3; code is source of truth |
| Final PKG `c1d9a22a` payload vs candidate default packaging scripts | **MISMATCH (reproducibility)** | Final PKG carries `analysis/` + `data/` extras; candidate `package_full.py` rejects those prefixes; see section 4 |
| Startup to first rendered frame on console (overlaps P01-E) | **BLOCKED** | Needs PS4 hardware; host overlay render returns explicit error because converted `.dgpack` bundles are absent from the checkout |
| Console crash error fix verification | **BLOCKED (console)** | Host closure p93/a13 50/50 checks and this harness PASS; no PS4 hardware run observed |

## Findings

### 1. Original shipping exe entry chain (disassembly evidence)

Commands used: `llvm-objdump -p/-d`, `llvm-readobj --coff-imports` on the
shipping exe; raw PE mapping script outputs saved in
`C:\dgps4-a49\work\par01_agent49\evidence\original_entry_summary.txt` and
`original_launchloop_strings.txt`; temp scripts under
`C:\Users\RDP\AppData\Local\Temp\opencode\par01_a49\`.

- PE: COFF-x86-64, Windows GUI subsystem, image base `0x140000000`, entry RVA
  `0x67CB628` (VA `0x1467CB628`), CRT startup function at `0x1467CB4B4`.
- Launcher `PUKEY_GODDESS_SHOT_TRICK.exe` carries PDB string
  `BootstrapPackagedGame-Win64-Shipping.pdb` and UTF-16 string
  `PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
  -> UE packaged-game bootstrap launcher.
- WinMain-like function `0x14446C5C0` (0x1a0 bytes) calls `0x144464D10`. Direct
  calls after it include `0x1415B8BC0`, `0x141325CC0`, `0x14127F8C0`,
  `0x1412CDFB0`, `0x1412D9060`, `0x141217130`, `0x1412170B0`,
  `0x141148E30`, `0x1412842C0`, `0x1412D38C0`, `0x141278DD0`, `0x141287620`,
  `0x141304720`, `0x141280120`, `0x14126FEF0`. Strings referenced:
  `LastWindowTitle`, `/Script/Bacchus.BCS_UserSettingsSubsystem`, `Game`,
  `NoEOS`, ` -NoEOS`.
- GuardedMain-like function `0x144464D10` (0x1a9 bytes) is called with the
  command line from `GetCommandLineW` (IAT `0x1468F1AD0`), calls
  `_set_invalid_parameter_handler` (IAT `0x1468F2B10`) and `SetErrorMode` (IAT
  `0x1468F17F8`), and references: `unattended`, `crashreports`,
  `-processaffinity=`, `-processaffinityphysical=`, `noexceptionhandler`,
  `IgnoreDebugger`, `noinnerexception`, `LaunchWindowsStartup.ExceptionHandler`,
  `LaunchWindows.cpp`. Direct calls: `0x14446A870`, `0x1412D38C0`,
  `0x1412DCB10`, `0x141329550`, `0x1444639E0`, `0x142C92CB0`, `0x141194A50`,
  `0x141148E30`, `0x141328630`, `0x1444636C0`. `0x1444639E0` is a 52-byte
  wrapper tail-jumping to `0x1444636C0`.
- LaunchEngineLoop inner function `0x1444636C0` (794 bytes, 38 call sites)
  references the phase strings `Starting`, `DefaultMain`,
  `unreal-v%i-%s.dmp`, `Initializing`, `Loading...`, `EngineInit_Loading`,
  `EngineInit`, `Tick loop starting`, `Ticking loop`, `EngineExit() was called`,
  and calls `0x1444679B0`, `0x1444628A0`, `0x144465C70`, `0x144463A20`,
  `0x14446B0A0`, `0x144462F70` among others.
- `0x1444679B0` calls `0x1444648F0`, the game-name/project validation routine,
  which references `PUKEY_GODDESS_SHOT_TRICK`, `UnrealGame`, `None`,
  `Non-agnostic games on cooked platforms require a uproject file be specified.`,
  `Non-agnostic games cannot load projects on cooked platforms - expected [%ls], found [%ls]`,
  `Could not set game name!`, and the `LaunchEngineLoop.cpp` path
  `D:\build\++UE5\Sync\Engine\Source\Runtime\Launch\Private\LaunchEngineLoop.cpp`.
- LaunchEngineLoop rdata region `0x147553480-0x147553d50` carries UE5.8 phase
  strings: `EngineExit() was called`, `Starting`, `DefaultMain`,
  `unreal-v%i-%s.dmp`, `Loading...`, `EngineInit_Loading`, `EngineInit`,
  `Tick loop starting`, `Ticking loop`, `project=`, `UnrealGame`,
  `FEngineLoop::PreInitPreStartupScreen` (`0x147553900`), `LaunchSetGameName`
  (`0x147553970`), `LLM Init`, `InitTaggedStorage`,
  `CreateConsoleOutputDevice`, `Project file not found: %s`,
  `Init Output Devices`, `PreInitShaderLibrary`, `LaunchCheckForFileOverride`,
  `InitializeNewAsyncIO`, `LaunchEngineLoop`,
  `IProjectManager::Get().LoadProjectFile`, `/Project`,
  `FTaskGraphInterface::Startup`, `Init FQueuedThreadPool's`.
- Original install data present in `C:\dgps4-cache\original`:
  `PUKEY_GODDESS_SHOT_TRICK\Content\Paks\` with
  `PUKEY_GODDESS_SHOT_TRICK-Windows.pak` (565.02 MiB),
  `PUKEY_GODDESS_SHOT_TRICK-Windows.ucas` (372.09 MiB),
  `PUKEY_GODDESS_SHOT_TRICK-Windows.utoc` (0.81 MiB), `global.ucas` (3.32 MiB),
  `global.utoc` (~0); `Engine\Config\StagedBuild_PUKEY_GODDESS_SHOT_TRICK.ini`
  is 3 bytes (UTF-8 BOM `EF BB BF` only); `Config\` contains only SteamInput
  VDFs; binaries `tbb12.dll`/`tbbmalloc.dll` are also required by the exe.
- Launch runtime evidence from p02 (cited, not re-run here): original launched
  with `-windowed -ResX=960 -ResY=540 -d3d11 -AllowSoftwareRendering -nosplash`,
  window ~1.4 s, black client ~30 s, Language Select interactive ~80-95 s under
  WARP.

### 2. Port entry/runtime observed behavior (host dynamic trace)

Candidate source `src/ps4_app/ps4_entry.cpp` (PS4-only, `#error` unless
`DG_TARGET_PS4`) composes: parse launch options (`--replay`, `--save-root`,
`--asset-root`, `--repo-root`, `--movies-manifest`, `--language`) before shared
`parse_cli`; bad option / bad CLI prints usage and returns 2; `--help`,
`--version`, `--self-test` return before logger; `--console-commands-check`
runs before logger; logger (`--log-file` else stderr); `AppTelemetry`
(`--telemetry-file`, `--no-telemetry`) then `ProcessStart` milestone, optional
`--simulate-fatal`; memory snapshot; movie manifest resolution
(`/app0/movies/prepared_movies_manifest.json`, `<asset_root>/prepared_movies_manifest.json`,
`/app0/prepared_movies_manifest.json`, `<repo_root>/analysis/video/prepared_movies_manifest.json`);
`Ps4RuntimePorts` constructed with frame_observer (records
`telemetry.record_frame`, every 300 frames stats+memory), `exit_requested`
(returns `bridge.exit_requested`), ports overlay callback
(`bridge.handlePortsOverlay`); `RuntimeEngineConfig` (`repo_root=/app0`,
`asset_root=/app0/assets`, 1280x720, `write_boot_outputs=false`,
`replay_boot_flow=false`, `allow_missing_assets=false`, modules enabled,
engine `overlay_callback` -> `bridge.drawEngineOverlay()`); facade milestone
sink -> `telemetry.milestone`; `facade.start` (fail -> log `startup failed: ...`,
exit 1); `engine.initialize` (fail -> log `runtime engine initialize failed: ...`,
shutdown, log `runtime shutdown complete`, exit 1); `engine.start` (fail -> log
`runtime engine start failed: ...`, shutdown, log `runtime shutdown complete`,
exit 1); `facade.pump`; post-pump error classification (`ports.fatalError()`,
`!ports.lastFrameOk()`, `ports.inputError()`, `bridge.last_error`,
`engine.status().last_error`); success logs `runtime frame loop complete:
frames=... engine_frames=... states=X/9 current=...`; teardown
`finishStateTelemetry` -> `engine.shutdown` -> `attachTelemetry(nullptr)` ->
`resetOverlay` -> `facade.shutdown`; telemetry flush/shutdown; exit 0/1.

Host harness `work\par01_agent49\trace\par01_trace.exe` linked against the
candidate's built static libs (MinGW g++ 14.2.0, C++20, source sha256
`1baf3518...`, exe sha256 `7804d0e3...`, output
`evidence\par01_trace.txt` 23,220 B sha256 `3b34e23d...`) observed:

- **Successful host-default engine init** (`allow_missing_assets=true`,
  `repo_root=cand`, `asset_root=cand/assets`, movies manifest set): `init ok=1`;
  `initialized=1 running=0 shutdown=0`; `ui_loaded=1 screens=18 scenarios=28
  rules=72 scenario=boot stack_depth=1 top=WB_Boot`; `font_atlas=1 tex_lib=0
  overlay_real_assets=0`; `story_loaded=1 scripts=126`; `audio=1 cues=100
  video=1 movies=85 input=1`; `persist_ready=1 disk=1 has_save=0 saves=0
  loads=1 save_root=C:/Users/RDP/AppData/Local/DrunkenGoddessReflux/save`;
  `assets_mounted=0 entries=0`; `notes=2` (missing `assets/manifest.json`,
  missing `assets/ui.dgpack`).
- **Start**: `ok=1`; `running=1`; `boot_slice_ok=1 boot_reached_title=1
  boot_phase=title boot_language=en boot_error="phase=title" boot_ticks=2482
  boot_logo_uri=Movie/Logo/T_PRERENDER_OP_EN.mp4`; `scenario=title_default
  stack_depth=1 top=WB_Title`.
- **Tick x3** (dt=1/60): all `ok=1 state=title`; `frames=3 elapsed=0.0500`;
  default overlay callback invoked 3 times (`overlay_cb_frames=3`,
  `overlay_rendered=0`, `overlay_draws=0`).
- **Boot slice CLI** (`dg_boot_slice_cli.exe --repo-root cand --no-write-outputs
  --max-ticks 12000`, exit 0): `ok=true reached_title=true final_phase=title
  entered_states=boot_checks,loading,boot_notice,boot_logo,language_select,title
  ticks=2482 trace_lines=35 trace_hash=f476557f2ade1144 assets_loaded=12/12
  active_language=en ui_language=en logo_uri=Movie/Logo/T_PRERENDER_OP_EN.mp4
  logo_played=true save_mode=memory save_recovered=false save_writes=2
  error_code= error=`; golden `tests/bootslice/golden/boot_slice_golden.txt`
  matches `ok=true`, `reached_title=true`, `final_phase=title`, `ticks=2482`,
  `trace.hash=f476557f2ade1144`, `assets.loaded=12`.
- **renderOverlay** with real-sink counter: `ok=0 error="overlay render
  unavailable: textures: cannot open C:/.../assets/ui.dgpack ..." created=0
  draws=0 destroyed=0` -> explicit error, no fallback drawing.
- **Transitions** (each followed by one tick):
  `beginNewGame ok=1 state=menu top=WB_DifficultySelect dispatches=1 saves=1`;
  `launchGameplay ok=1 state=bar top=WB_MainGame_Board round_ran=1 round_ticks=32
  visited=15 trace=be9a6e1aeb039f74 saves=1`;
  `openSearch ok=1 state=search top=WB_SearchMode dispatch=1`;
  `completeSearch(true) ok=1 state=result top=WB_MainGame_DrinkResult saves=2`;
  `pauseGame ok=1 state=pause top=WB_GameMenu`;
  `openSettings ok=1 state=settings top=WB_Setting`;
  `openSaveLoad ok=1 state=save_load top=WB_Setting saves=3 loads=2`.
  Telemetry: `transitions=9 coverage=9 full=1 missing="none"`; seq1 boot
  (`trigger=boot_flow detail=start`), seq2 title (`boot_title_reached`,
  `WB_Title`), seq3 menu (`title_new_game`, `title`), seq4 bar
  (`launch_gameplay`, `main_game`), seq5 search (`open_search`, `search_mode`),
  seq6 result (`search_result_win`, `win`), seq7 pause (`pause_game`,
  `game_menu`), seq8 settings (`open_settings`, `settings_basic`), seq9
  save_load (`open_save_load`, `profile_roundtrip`).
- **Shutdown / lifecycle**: after `shutdown()`: `initialized=0 running=0
  shutdown=1`; following `tick` returns `ok=0` and sets
  `status.last_error="runtime engine is not running"`; second `shutdown()`
  idempotent; `initialize()` after shutdown returns `ok=1` with reset status
  (`initialized=1 running=0 shutdown=0 boot_slice_ok=0`).
- **Error probes**:
  - `start()` before initialize: `ok=0 error="runtime engine is not initialized"`.
  - Full config `allow_missing_assets=false` on candidate checkout (no
    `assets/` in git): `ok=0 error="asset registry mount failed: manifest
    'C:/dgps4-a49/work/par01_agent49/cand/assets/manifest.json': cannot open
    '.../assets/manifest.json'"`.
  - `allow_missing_assets=false enable_assets=false` (skip registry): `ok=0
    error="texture library open failed: cannot open C:/.../assets/ui.dgpack
    (cannot open pack file: C:/.../assets/ui.dgpack) or
    C:/.../assets/packs/ui.dgpack: cannot open pack file:
    C:/.../assets/packs/ui.dgpack"` (font atlas loaded before texture failure;
    persistence ready=1).
  - Bogus `repo_root`, `allow_missing_assets=true`: `ok=0 error="ui widget
    catalog load failed: cannot open file:
    .../does_not_exist/analysis/ui/layouts/index.json"` with `notes=3` (assets
    manifest, font atlas manifest, UI texture index).
- **RuntimeFacade** (fake `RuntimePorts`, `par01_trace.txt` section B):
  - Success + pump(0) exits when ports exitRequested: milestones
    `platform_ready,package_ready,title_ready,interactive_ready,startup_complete`;
    calls `initializePlatform,preparePackage,prepareTitle,enterInteractive,
    beginFrame,stepFrame,beginFrame,stepFrame,shutdownTitle,shutdownPackage,
    shutdownPlatform`; `framesRun=2`, phase `shutdown`.
  - `maxFrames=3`: 3 frame pairs then reverse teardown; `run(maxFrames=2)` same
    order.
  - Idle `pump` -> `frames=0 calls="" phase=idle`; `shutdown` on idle -> phase
    `shutdown`, no calls.
  - Failure injection: platform -> `error="platform: sceKernelInit failed
    (fake)"`, milestones empty, calls `initializePlatform,shutdownPlatform`;
    package -> `"package: app0 mount failed (fake)"`, milestones
    `platform_ready`, calls `initializePlatform,preparePackage,shutdownPackage,
    shutdownPlatform`; title -> `"title: gnm device open failed (fake)"`,
    milestones `platform_ready,package_ready`, calls include
    `shutdownTitle,shutdownPackage,shutdownPlatform`; interactive ->
    `"interactive: interactive failed (fake)"`, milestones
    `platform_ready,package_ready,title_ready`, calls include
    `enterInteractive,shutdownTitle,shutdownPackage,shutdownPlatform`.
  - Facade reuse after completed shutdown works (fresh lifecycle, second start
    succeeds).

### 3. `docs/ps4/runtime_entry_v2.md` vs candidate `ps4_entry.cpp` drift

1. Doc lines 43-44 and 93-96: "ports' `frame_step` hook calls `engine.tick(dt)`
   at the start of every frame, and the post-present `frame_observer` advances
   one recovered flow transition per presented frame." Code: `frame_observer`
   (lines 421-429) only calls `telemetry.record_frame(nanos)`, counts frames and
   logs stats/memory every 300 frames; it performs no flow transitions.
   `engine.tick(dt)` is called from `RuntimeEntryBridge::handlePortsOverlay`
   (lines 241-294) via the ports overlay callback (lines 433-438), and
   `dispatchEntryFlowInput` runs there from live input edges, before dt
   computation and `engine.tick(dt)` (lines 250-285). There is no automatic
   per-frame canonical flow sequence in the entry.
2. Doc line 82: "explicit no-op engine overlay callback so the built-in host
   software overlay is never selected." Code lines 471-474 install a non-empty
   `engine_config.overlay_callback` that calls `bridge.drawEngineOverlay()`,
   which lazily creates `dg::ui::D04RenderSink` and calls
   `engine.renderOverlay(*sink, &error)` (lines 215-238).
3. Doc lines 99-101: "`exit_requested` returns true once the recovered flow has
   completed or failed." Code line 432 returns `bridge.exit_requested`, set only
   when `dispatchEntryFlowInput` maps terminal-screen Cancel/Menu to Quit
   (`runtime_entry_flow.cpp`); there is no flow-completed flag in the entry.
4. Doc lines 119-121 and 129: "check the flow driver error ... complete run logs
   `recovered flow complete` ... logs a warning with the partial state coverage."
   Code lines 543-572 check `ports.fatalError()`, `!ports.lastFrameOk()`,
   `ports.inputError()`, `bridge.last_error`, `engine.status().last_error`, and
   the only success log is `runtime frame loop complete: frames=... 
   engine_frames=... states=X/9 current=...`; no flow-driver/partial-coverage
   warning is logged.
5. Doc lines 122-126: shutdown logs `runtime shutdown complete`. Code logs that
   exact line only in the `engine.initialize` and `engine.start` failure branches
   (lines 516, 526); the normal shutdown path (lines 574-578) logs nothing after
   the frame-loop log before telemetry flush/shutdown.
6. Doc lines 186-191: "`scripts/ps4/ci/build-ps4-runtime.sh` still passes
   `-DDG_RENDER_PS4_GNM=OFF` for the legacy s12 runtime-ELF job." Candidate
   script line 76 defaults `RENDER_GNM="${PS4_RENDER_PS4_GNM:-ON}"` and line 249
   passes `-DDG_RENDER_PS4_GNM=$RENDER_GNM`; GNM ON is the default path.
7. Doc lines 34-38 describe the ports `overlay_callback` as the place creating
   the persistent `D04RenderSink` and calling `engine.renderOverlay` between
   `beginFrame`/`endFrame` while also saying an "observer callback" disables the
   host fallback. Actual code splits this across two callbacks: ports
   `overlay_callback` -> `handlePortsOverlay` (input dispatch + tick), engine
   `overlay_callback` -> `drawEngineOverlay` (sink + renderOverlay). The
   wording should be corrected along with the above.

### 4. Final PKG payload vs candidate default packaging (reproducibility)

- Final PKG `c1d9a22a` evidence (read from candidate
  `reports/evidence/p93/` and `reports/tasks/p93.md`): extract 422 files;
  `agent59/a59_local_extract_verify.json` `all_ok=true`, `missing=[]`,
  `mismatch=[]`, boot pins all present (`analysis/gameplay/blueprint_probe.json`,
  `analysis/gameplay/extracted/event_scripts/title.json`,
  `analysis/video/video_inventory.json`), 85 `movies/*.mp4`, 85
  `assets/video/*.mp4`, 7 shaders under `assets/shaders/`, three identical
  uniform720 manifests sha256
  `370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f` (292,017 B);
  `agent13/closure_a44.json` 50/50 checks pass with `ui_loaded=true
  screens=18 scenarios=28 rules=72`, `font_atlas_loaded=true`,
  `texture_library_open=true`, `overlay_real_assets=true`, `story_loaded=true
  scripts=126`, `assets_mounted=true entries=2681`, `video_movie_count=85`,
  `audio_cue_count=100`, `notes=0`, `boot_ticks=2482`, `last_error=""`.
- `reports/evidence/p93/release_metadata/package-report.json` extra staging
  records include `analysis/...` (368 path-like occurrences) and `data/...` (86),
  including `data/ui/font_manifest.json`, `data/audio/audio_cue_manifest.json`,
  `data/gameplay/*.json`, `data/config/*.json`, `analysis/fonts/atlas/*.r8`,
  `analysis/ui/...`, `analysis/gameplay/blueprint_probe.json`,
  `analysis/video/video_inventory.json`, plus `assets/` (208) and `movies/`
  (172). `reproduce.sh` lists `analysis/...` and `data/...` targets via
  `--extra-file`.
- Candidate `scripts/ps4/package_full.py` line 118:
  `ALLOWED_EXTRA_STAGE_PREFIXES = ("assets/", "movies/")`, and
  `_validate_extra_stage_path` raises `PackageError` otherwise. Direct probe
  (`evidence/package_full_extra_path_probe.txt`): `REJECT
  analysis/gameplay/blueprint_probe.json -> PackageError: --extra-file staged
  path must be under assets/ or movies/`; `REJECT data/ui/font_manifest.json ->
  PackageError ...`; accepts `assets/packs/ui.dgpack` and
  `movies/movie_00.mp4`.
- `scripts/ps4/ci/build-ps4-runtime.sh` stages only `eboot.bin`,
  `sce_sys/{param.sfo,icon0.png,about/right.sprx}`,
  `sce_module/{libc.prx,libSceFios2.prx}` and (GNM ON) `assets/shaders/*.sb`; it
  does not stage `analysis/`, `data/`, bundles or movies by itself. The full
  package path (`scripts/ps4/ci/build-ps4-full-package.sh` + `package_full.py`
  with `PS4_EXTRA_FILES`/`PS4_EXTRA_FILE_LIST`) produced the final artifact, but
  with the current allowlist it cannot replay the `analysis/` and `data/` extra
  rows, and the 313-row list + uniform720 manifest override live outside git
  (p93 residual gap #4; tracked repo default
  `analysis/video/prepared_movies_manifest.json` is still the stale
  `1df0c144...`, 165,744 B, sha256 verified in my checkout).
- The port entry requires `/app0/data/ui/font_manifest.json` and
  `/app0/data/audio/audio_cue_manifest.json` (plus `analysis/...` inputs) via
  `repo_root=/app0`; therefore a runtime-only PKG built by
  `build-ps4-runtime.sh` alone would fail at `initialize()` with
  `allow_missing_assets=false`. A full rebuild from candidate defaults is
  currently blocked by the allowlist mismatch above.

## Changes

- Added this helper report only: `reports/helpers/par01-agent-49.md` on branch
  `agent-49/help-par01` (from `origin/main` `eb38eb2d`). No candidate repo source
  or docs were modified by this helper.
- Host trace harness kept outside git for evidence:
  `work\par01_agent49\trace\par01_trace.cpp` / `par01_trace.exe`; logs under
  `work\par01_agent49\evidence\`. Nothing from `C:\dgps4-cache\original` or any
  original binary/media was copied into git.

## Verification

All commands run on 2027-01-01 on this Windows RDP (MinGW g++ 14.2.0,
LLVM/objdump from `C:\Program Files\LLVM\bin`, Python 3). Candidate worktree
`work\par01_agent49\cand` @ `d465ad5d`; build dir
`work\par01_agent49\build`.

1. **Configure/build candidate (host, Release, Ninja):**
   `cmake -S C:\dgps4-a49\work\par01_agent49\cand -B C:\dgps4-a49\work\par01_agent49\build -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=C:/mingw64/bin/c++.exe -DDG_BUILD_TESTS=ON`
   - Configure noted FFmpeg dev files absent (software decode hook not compiled)
     and `target_ps4=OFF`. Built targets: `dg_ps4_app_tests`,
     `dg_ps4_state_telemetry_tests`, `dg_ps4_runtime_real_flow_tests`,
     `dg_ps4_runtime_engine_tests`, `dg_ps4_entry_real_flow_tests`,
     `dg_ps4_runtime_entry_flow_tests`, `dg_replay_runtime_input_tests`,
     `dg_ps4_window_fallback_tests`, `dg_boot_slice_cli`,
     `dg_boot_harness_cli`, `dg_runtime_app_tests`, `dg_runtime` (all linked).
2. **Host test binaries (all exit 0, outputs saved under
   `work\par01_agent49\evidence\`):**

   | Binary | Result |
   |---|---|
   | `dg_ps4_app_tests.exe` | `dg_ps4_app_tests: all checks passed` |
   | `dg_ps4_state_telemetry_tests.exe` | `dg_ps4_state_telemetry_tests: all checks passed` |
   | `dg_ps4_runtime_engine_tests.exe` | `dg_ps4_runtime_engine_tests: PASS` |
   | `dg_ps4_entry_real_flow_tests.exe` | `PASS log=.../dg_p91_entry_flow_*/entry_telemetry.log` |
   | `dg_ps4_runtime_entry_flow_tests.exe` | `PASS (telemetry log ...)` |
   | `dg_ps4_runtime_real_flow_tests.exe` | `all checks passed`; `[real-flow] boot=Title boot_writes=2 flow_final=gameplay score=30 pause_opens=1 settings_opens=1 round_hash=be9a6e1aeb039f74 search_result=2 save_loads=1 telemetry_coverage=9/9` |
   | `dg_replay_runtime_input_tests.exe` | `checks=261 failures=0` |
   | `dg_ps4_window_fallback_tests.exe` | `checks=46 failures=0` |
   | `dg_runtime_app_tests.exe` | exit 0, 26 tests run (54 lines) |
   | `dg_boot_harness_cli.exe --help` | exit 0, usage printed |
   | `dg_boot_slice_cli.exe --repo-root cand --no-write-outputs --max-ticks 12000` | exit 0, `ok=true ... ticks=2482 trace_hash=f476557f2ade1144 assets_loaded=12/12` matching golden |

3. **Host trace harness** compiled against candidate static libs with
   `g++ -std=c++20 -O2`, exit 0; run `par01_trace.exe` exit 0, stdout 23,220 B
   (`par01_trace.txt` sha256 `3b34e23d60b6374f96ec8247b014420d104be614be66bd2db8d1bac4ca03352f`),
   stderr 0 B; results summarized in section 2.
4. **PS4-only sources syntax check:**
   `clang++ -std=c++17 -fsyntax-only -Wall -Wextra -Wpedantic -Werror -DDG_TARGET_PS4=1 -DDG_PS4_GNM=1 -Isrc -Isrc/persistence/include -Isrc/audio/include -Isrc/audio_session/include -Isrc/save/include -Isrc/story/include -Isrc/replay/include -Isrc/video -Isrc/video/include -Isrc/render/include -Isrc/avsync -Isrc/assets/include src/ps4_app/ps4_entry.cpp src/ps4_app/ps4_runtime_ports.cpp`
   -> exit 0, no diagnostics (stronger than doc's command because of `-Werror`).
   Not linked/executed on host (PS4 SDK/OpenOrbis absent here).
5. **Candidate input manifest hashes in checkout:** boot pins
   `analysis/gameplay/blueprint_probe.json` 119,926 B sha256
   `f65d1295...`, `analysis/gameplay/extracted/event_scripts/title.json` 8,457 B
   `f393fbe3...`, `analysis/video/video_inventory.json` 491,557 B `a706f8b9...`
   present; `analysis/video/prepared_movies_manifest.json` 165,744 B sha256
   `1df0c144...` (stale action-policy manifest); `assets/` absent
   (`assets/manifest.json` cannot open); `analysis/fonts/atlas/` has no page
   files.
6. **Packaging probe:**
   `python ...\probe_pkg_paths.py | Tee-Object evidence\package_full_extra_path_probe.txt`
   -> output quoted in section 4.
7. **Original exe checks/hashes:** `Get-FileHash` sha256
   `9c657b78...` (shipping exe, 151,393,064 B), launcher `dfbaba08...`
   (736,048 B); `llvm-objdump -p` shows GUI subsystem/imagebase
   `0x140000000`, entry RVA `0x67CB628`; disassembly/string extraction saved to
   `evidence\original_entry_summary.txt` (1,630 B) and
   `evidence\original_launchloop_strings.txt` (759 B).
8. **Not verified / blocked:** PS4 console install/boot/first frame/overlay/
   video decode (no hardware); full original UE5.8 phase-by-phase function map
   inside `0x1444636C0` beyond the listed call sites and named phase strings;
   actual original game run was not repeated in this session (p02 WARP timing
   cited from prior report); host build has `DG_TARGET_PS4=OFF` and no FFmpeg
   dev files, so baked video/software decode path was not exercised.

## Handoff / Next steps

1. Owner/integrator: mark P01-D as host PASS for port entry/runtime composition,
   MISMATCH for `runtime_entry_v2.md` drift, MISMATCH for candidate-default
   packaging reproducibility, and BLOCKED for console execution + full original
   phase-level equivalence.
2. Fix `docs/ps4/runtime_entry_v2.md` (or align code) for the six drifts in
   section 3, especially frame ordering (`dispatchEntryFlowInput` -> dt clamp
   0.25 s -> `engine.tick` -> engine overlay draw), `frame_observer` semantics,
   `exit_requested`, success/shutdown log strings, and the GNM default flag.
3. Packaging follow-up (P01-C/P01-B owners + integrator): extend
   `scripts/ps4/package_full.py` extra-stage allowlist to include `analysis/`
   and `data/` (with path safety checks) or add an explicit documented switch,
   and commit the canonical 313-row extra list + uniform720 manifest
   `370f53cf...` so final payload `c1d9a22a` is reproducible from the repo; keep
   the three boot pins and `data/ui/font_manifest.json`,
   `data/audio/audio_cue_manifest.json` staged under `/app0`.
4. PS4 hardware owner: run final PKG `c1d9a22a` on console and capture
   boot/title/overlay/first frame and crash status; that closes the console
   BLOCKED items for P01-D and feeds P01-E (startup-to-first-frame trace).
5. If deeper original-vs-port entry parity is required, map each direct callee
   of `0x1444636C0`/`0x1444679B0` to the LaunchEngineLoop phase strings
   (`FEngineLoop::PreInitPreStartupScreen`, `LaunchSetGameName`, `LLM Init`,
   `CreateConsoleOutputDevice`, `Project file not found`, `Init Output
   Devices`, `PreInitShaderLibrary`, `LaunchCheckForFileOverride`,
   `InitializeNewAsyncIO`, `Init FQueuedThreadPool's`) and compare with the
   port's recovered boot phases; note the original exe also has a crash
   reporting/minidump path (`crashreports`, `unreal-v%i-%s.dmp`,
   `LaunchWindowsStartup.ExceptionHandler`) that the port entry does not
   reproduce in `ps4_entry.cpp` beyond `AppTelemetry`/fatal handler logging.
