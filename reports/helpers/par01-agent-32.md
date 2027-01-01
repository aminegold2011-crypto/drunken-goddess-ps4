# par01 — P01-D: entry / RuntimeEngine wiring trace (agent-32)

## Summary

Agent-32 helper report for `par01` row **P01-D (entry wiring trace)**. I traced the
original shipping entry chain in
`PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` (sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, 151,393,064 B)
plus the Windows bootstrap stub and staged boot configs, and compared them with the
canonical port entry wiring (`src/ps4_app/ps4_entry.cpp`, `runtime_facade.cpp`,
`ps4_runtime_ports.cpp`, `runtime_engine.cpp`) at canonical source commit
`5ad3c14af19980e608cbaf7f840f82773c52d967` (worktree `work/wt-p93-canon`, clean), and
with the built candidate ELF from `work/p93-a32-final`.

**Verdict: host wiring is functional but NOT parity-clean; PS4 console verification
is PENDING.** Host entry/boot tests pass and the staged `/app0` layout contains every
input the entry expects, but the trace found:

1. **BLOCKER (PS4 memory risk, unmeasured on console):** every dgpack bundle is
   mounted **twice** and both registries stay alive for the whole run —
   `Ps4RuntimePorts::preparePackage` mounts `/app0/assets` (10 packs, 2,444,803,422 B)
   and `RuntimeEngine::Impl::initialize` mounts the same packs again, each registry
   keeping the full pack buffers in memory (`AssetPack::open_memory` retains
   `bytes_`). That is **4,889,606,844 B (~4.55 GiB) allocated and touched** before
   GNM/UI/fonts/audio are accounted for. Host tests cannot catch this because the
   source worktree contains no `assets/` or `movies/` directory; the real packs only
   exist inside the staged package.
2. **BLOCKER for boot-flow parity:** the original renders the game-authored
   `Boot.umap` boot flow (boot notice, 40.54 s localized logo movie, first-run
   language select) through the real tick/present loop before Title. The port runs
   `run_boot_slice` synchronously inside `engine.start()` **before** `facade.pump`,
   with `use_persistence_save=false` (fresh in-memory save store every launch),
   `write_outputs=false` and a metadata-only timer player for the logo
   (`ConvertedBootMediaPlayer`); it never presents a pre-Title frame, so the first
   presented GNM frame is already Title, and persisted `HasPlayedBootFlow` is never
   consulted.
3. **MISMATCH (non-crash):** entry hard-pins language/system language to `--language`
   default `en` (`ps4_entry.cpp:59,99,448-449`); the original has 15-language
   first-run selection (`DefaultGame.ini:533-547` per b15) and localized logo/UI.
4. **MISMATCH (non-crash):** no PS4 crash/exception handler or crash-report path
   corresponding to the original SEH installers / `-crashreports` /
   `-noexceptionhandler`; errors are logged and exit 1 fail-fast only. This matters
   for diagnosing the user-reported PS4 crash.
5. Fixed/OK/harmless items: OpenOrbis entry vs Windows CRT/WinMain/launcher stub;
   fail-fast error propagation (verified exit 1 negative controls); three identical
   staged movie-manifest copies (`370f53cf...`); `/app0` inputs all present; added
   milestone telemetry; absent EOS/SessionServices (not required for boot/title);
   `skip_splash=true` (original splash has no bitmap/splash asset either).
   A second redundant `VideoService` + manifest load in `RuntimeEngine::initialize`
   is harmless waste; actual movie decode availability in the PS4 configure was not
   locally verified (host canonical cache has `DG_VIDEO_ENABLE_OPENH264=OFF`,
   `DG_FFMPEG_*` NOTFOUND, `DG_VIDEO_PS4_ORBIS=OFF`; if the PS4 build matches,
   `createPs4VideoDecodeHook()` returns `nullptr` and no movie can decode).

No console execution was available from this Windows RDP; nothing here claims a PS4
hardware PASS.

## Findings

### A. Original entry / startup chain (confirmed from the shipping exe)

Tools used on this RDP: Python 3.12 with `pefile 2024.8.26`, `capstone 5.0.7`,
`unicorn 2.1.4`; scripts/raw logs under `work/par01-a32/` (not committed).
PE facts: imagebase `0x140000000`, OEP rva `0x67cb628` (VA `0x1467cb628`),
SizeOfImage `0x93de000`, timestamp 2396626175, subsystem 2, 8 sections, 94 exports,
41 import DLLs, TLS callback directory present (not disassembled).

| # | Stage | VA / rva evidence | Observed flow |
|---|---|---|---|
| 1 | Windows bootstrap stub `PUKEY_GODDESS_SHOT_TRICK.exe` | sha256 `dfbaba080d024d80800c4b28fb36b13369e474a72083ab16439cbe0223a7c41a`, 736,048 B, imagebase `0x140000000`, entry rva `0x2848`, SizeOfImage `0xb5000`; `.rsrc` raw `0x8bf54` contains wide path `PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`; PDB `BootstrapPackagedGame-Win64-Shipping.pdb`; version 1.0.2.3104/Alliance Arts; imports KERNEL32 `CreateProcessW`, `WaitForSingleObject`, `GetExitCodeProcess`, `GetModuleFileNameW`, etc. | Windows-only launcher stub. `CreateProcessW` xref at rva `0x21db` lies inside function `0x213b-0x2435` next to `[GameInput installer]` wide strings (`0x2167` etc.), so that call is likely GameInput bootstrap, not proven to be the game launch; exact launch site not fully reversed (harmless for PS4). |
| 2 | OEP → CRT → WinMain/main | OEP `0x1467cb628`; `__scrt_common_main_seh` `0x1467cb4b4`; main/WinMain `0x14446c5c0` | CRT calls main `0x14446c5c0`; main calls launch wrapper `0x144464d10` at `0x14446c5cf`, uses hInstance, `_get_narrow_winmain_command_line` (`0x1415b8bc0`) and `GetStartupInfoW` flag; later calls many UE shutdown/log helpers after GuardedMain returns. |
| 3 | Launch wrapper | `0x144464d10` (scan `orig_entry_chain.py`) | `_set_invalid_parameter_handler(0x1444642d0)`; stores hInstance at rva `0x8890ee8`; `GetCommandLineW` wrapper `0x14446a870`; parses switches `-unattended` (rva `0x6966a08`), `-crashreports` (`0x75555b8`), `-processaffinity=` (`0x75555d8`), `-processaffinityphysical=` (`0x7555600`), `-noexceptionhandler` (`0x6969c60`), `-IgnoreDebugger` (`0x7555638`), `-noinnerexception` (`0x7555658`); calls `SetErrorMode(0x8003)` when `-unattended`; globals `0x880e114` / `0x8707820`; installs SEH handlers `0x1444639e0` / `0x1444636c0`; then calls GuardedMain `0x1444636c0`. |
| 4 | `GuardedMain` entry preamble | `0x1444636c0-0x1444639da` (`work/par01-a32/guarded_b.log`) | `0x1412e5480`; `0x1412eb8a0("Starting" rva 0x75534b0, 2, -1)` at `0x1444636f7`; `0x1411b8770`; `GetCurrentThreadId` → rva `0x8842e58`; `0x141148e30` log `"DefaultMain"` (rva `0x75534c8`); `0x8842e70=1`; config/cmdline helpers `0x1412aeb60`, `0x14118e5b0`, `0x1412b3620`, `0x1412ba8e0`, `0x1412a8520`, `0x1412ab930`, `0x1411756b0`, `0x1467d6649`; log setup `0x1412e5480`+`0x1412eb800(0x6c1ebc0)`, `0x1412e5be0`. |
| 5 | PreInitPreStartupScreen | call `0x1444679b0(&GEngineLoop rva 0x8707830, CmdLine)` at `0x1444637e2` | Return `eax != 0` → log via `0x1444628a0` (rva `0x8707890`) and bail to return. Marker scan (`preinit_scan.log`): LLM Init, tagged storage, console output device, project path fixup (`PUKEY_GODDESS_SHOT_TRICK`), output devices, text localization, PreInitShaderLibrary, command line options, async IO, deterministic/fixed timestep, project file load, task graph, thread pools, core modules (CoreUObject), pre-init modules (Engine/Renderer/AnimGraphRuntime/SlateRHIRenderer/Landscape/RHICore/RenderCore), AppInit, IO thread pool, settings/cvar init (Renderer/RendererOverride/Streaming/GarbageCollection/Network), scalability, console variables from INI, platform init, AutoRTFM, derived data, IoDispatcher, IoStoreOnDemandCore, `"Initializing..."`, commandlet, stdout device, `IPlatformFeaturesModule`, game physics, multiprocess, clean shader working dir, audio thread, `FPlatformSplash::Show()`, `FSlateApplication::Create()`, shader metadata/type/uniform-buffer registration, `PreInitHMDDevice()`, `RHIInit`, pipeline state cache, render settings, RenderUtils, shader code library, pipeline cache, `GetRendererModule`, shader types, `CompileGlobalShaderMap("Compiling Global Shaders...")`, `CreateMoviePlayer`, `FPreLoadScreenManager::Create`, PostInitRHI, Slate renderers, `CurrentSlateApp.InitializeRenderer`, `FEngineFontServices::Create`, `LoadModulesForProject(PostSplashScreen)`, `PlayFirstPreLoadScreen`, nullrhi. |
| 6 | PreInitPostStartupScreen | call `0x144465c70(&GEngineLoop, CmdLine)` at `0x144463808` | Return `eax != 0` → log `0x1444628a0` + bail. Markers (`preinit_post_scan.log`): PreInitPostStartupScreen_StartupGraphics, `LoadModulesForProject(PreEarlyLoadingScreen)`, Play Preload Screen, `PlayFirstPreLoadScreen`, `GetMoviePlayer()->SetupLoadingScreenFromIni`, `EarlyStartupMovie`, `MountPaksAfterEarlyStartupScreen` (Content/Paks, InstalledContent), ReapplyCVars, `FShaderCodeLibrary::OpenLibrary`, `LoadAssetRegistryModule`/"Loading AssetRegistry", Initializing UObject Classes, PerformLazyInitialization, InitDefaultMaterials, IStreamingManager, LoadStartupCoreModules, `LoadModulesForProject(PreLoadingScreen)`, `FPreLoadScreenManager::Get()->Initialize`, PostInit, PlayFirstPreLoadScreen, PlatformHandleSplashScreen, LoadStartupModules, CloseDisregardForGC, commandlet checks, GameEngine `/Script/Engine.Engine`/`GameEngine`, RunSmokeTests. |
| 7 | Stats/perf + FEngineLoop::Init | if byte rva `0x8842e0a == 0`: `0x1411f0880`, `0x1412c1de0`, `0x1412d0400`, `0x1412c9800` ×2; call `0x144463a20(&GEngineLoop rva 0x8707830)` at `0x1444638f6` → `ebx` | `init_scan.log` markers: `FEngineLoop::Init`, Create GEngine (`/Script/Engine.Engine`/`GameEngine`), `GEngine->ParseCommandline()`, `InitTime`, `GEngine->Init`, `FCoreDelegates::OnPostEngineInit`, SessionServices, `LoadModulesForProject(PostEngineInit)`, `GEngine->Start()`, WaitForEngineLoadingScreenToFinish, WaitForMovieToFinish, Media, `FCoreDelegates::OnFEngineLoopInitComplete`. Non-zero Init return becomes process exit code. |
| 8 | Tick loop | `QueryPerformanceCounter` at `0x144463930`; log `"Tick loop starting"` rva `0x7553558`; `0x1412a8e60`; `0x1412eb8a0(0x7553570, 3, -1)`; loop `0x144463980`: call `0x14446b0a0(&GEngineLoop)` at `0x144463987` while byte rva `0x8842e0a == 0` | `tick_scan.log` marker scan of `FEngineLoop::Tick`. Loop exits when `0x8842e0a != 0` or after `0x14446399c` skip when `0x8842e0a != 0` at entry. |
| 9 | Exit | if byte rva `0x8842dd8 == 0`: log rva `0x7553480` via `0x1412b7560`, call `0x144462f70(&GEngineLoop)` at `0x1444639b1` (`exit_scan.log`) | `0x1411b98b0`; return `ebx`. Exit scans teardown markers (WorldBrowser, AssetRegistry, IoStoreOnDemandCore, UnloadModulesAtShutdown, HotReload etc.). |

**Splash/startup movie facts:** project configs contain no `StartupMovies` /
`[MoviePlayerSettings]` override and no `Default_Startup` movie exists in the pak;
`WindowsApplication.ShowSplash` defaults true but there is no splash bitmap in PE
`.rsrc` or the pak (b15, `docs/gameplay/boot_sequence.md`; only staged configs on
disk are `Config/SteamInput/*.vdf` and a 3-byte
`Engine/Config/StagedBuild_PUKEY_GODDESS_SHOT_TRICK.ini`). The real pre-title
content is the game-authored `Boot.umap` flow (`GameDefaultMap =
/Game/Bacchus/Maps/Boot.Boot`, b15 `DefaultEngine.ini:2`): `BCS_BootFlowSubsystem`
boot notice + localized logo movie `T_PRERENDER_OP_{EN,JP,SC}.mp4` (40.542 s,
1920x1080, 24 fps, b11/a11) + first-run `WB_LanguageSelect` (15 languages per b15
`DefaultGame.ini:533-547`), gated on `SystemSaveGame` `HasPlayedBootFlow` /
`ShouldPlayBootFlow` / `SkipBootFlow` (b15: strings confirmed, exact compiled branch
conditions unresolved). Online/EOS/SessionServices init exists later in
`FEngineLoop::Init`, but boot/title do not require online (b15).

### B. Port entry / RuntimeEngine wiring at canonical `5ad3c14a`

Canonical worktree `work/wt-p93-canon` HEAD
`5ad3c14af19980e608cbaf7f840f82773c52d967`, `git status --porcelain` empty.
Source hashes at that commit:

- `src/ps4_app/ps4_entry.cpp` `a715ed79f6fa07115efd932d25793fe0d7994572796bc5757b3c0c0687ea86e8`
- `src/ps4_app/runtime_facade.cpp` `2b905fb1e47038ef79da8e2a406a4c208cfd67546a036a9319df70f8aa5d361b`
- `src/ps4_app/ps4_runtime_ports.cpp` `0f8cbf69a1df8c9e482b141dded78af2b28443fead7d2576d1d12d322d980143`
- `src/ps4_app/runtime_engine.cpp` `fa426480a5fa03e60aab9fb99cf73d04aa38ed74088a472c8126e6b2fe0b5b37`
- `src/ps4_app/runtime_entry_flow.cpp` `044a12ec41329139d976e779af20610de2d1e44dc80e24f74e985b30146e7b6d`

Candidate artifacts (`work/p93-a32-final`, pinned from owner head
`origin/agent-51/p93` `d8d0a25f` / `origin/agent-2/p95` `4bf6eace`):

- `drunken_goddess.elf` sha256
  `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7`, 8,561,560 B,
  ELF64 ET_DYN x86-64, entry `0xb9b98`, 562 sections. `readelf -sW` symbols:
  `main` 0x20 size 16630, `RuntimeFacade::start` 0xca420, `RuntimeFacade::pump`
  0xcab00, `RuntimeEngine::Impl::initialize` 0xbade0-0xbe482,
  `Ps4RuntimePorts::preparePackage` 0xd8aa0-0xd9d90,
  `AssetRegistry::mount` 0x489780.
- `eboot.bin` sha256
  `38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70`, 6,904,240 B
  (package-report staging entry; not separate file in `work/p93-a32-final`).
- Canonical PKG sha256
  `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`, 2,784,952,320 B,
  recorded in `work/p93-a32-final/build-info.txt` and `SHA256SUMS.txt`; the `.pkg`
  itself is not stored on this RDP, so I did not re-hash the PKG locally.
- `work/p93-a32-final/package-report.json`: staging `file_count=423`,
  `total_bytes=2,762,861,862`; top-level `analysis` 184, `assets` 104, `data` 43,
  `movies` 86, `sce_module` 2, `sce_sys` 3, `eboot.bin` 1 files. All entry/RuntimeEngine
  required inputs verified present: `assets/manifest.json`, `assets/packs/*.dgpack`
  (10 files, total 2,444,803,422 B), `assets/shaders/*` (7),
  `analysis/fonts/font_atlas_manifest.json`, 47 font-atlas pages (49,283,072 B),
  `analysis/ui/runtime/ui_texture_index.json`, `data/ui/font_manifest.json`,
  `analysis/ui/runtime/p18_flow_bindings.json`, `analysis/gameplay/story_bundle.json`,
  `data/audio/audio_cue_manifest.json`, `analysis/video/prepared_movies_manifest.json`,
  `movies/prepared_movies_manifest.json`, `assets/prepared_movies_manifest.json`
  (all three identical sha256
  `370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f`, 292,017 B,
  uniform-720 manifest), `eboot.bin`, `sce_module/{libSceFios2.prx,libc.prx}`,
  `sce_sys/{about,icon0.png,param.sfo}`.

**Entry sequence (`src/ps4_app/ps4_entry.cpp`, main at 299-579; ELF call-order checks
from `work/par01-a32/elf_dis.log`):**

1. `parse_launch_options` (134; defaults at 57-60: repo_root `/app0`, asset_root
   `/app0/assets`, language `en`; strips `--replay`, `--save-root`, `--asset-root`,
   `--repo-root`, `--movies-manifest`, `--language`; missing value ⇒ exit 2), then
   `dg::core::parse_cli` (310; ELF call at 0xa3b → 0xe4cf0) for help/version/selftest/
   run/`--console-commands-check`/`--simulate-fatal`/`--max-frames`.
2. Early `--console-commands-check` return before logger (331-335); Logger (338-352;
   stderr or append file, open failure exit 1); `AppTelemetry::initialize`
   (355-364; ELF call 0x1191 → 0xffa50), `set_default_logger`, `ProcessStart`
   milestone, startup log, `--simulate-fatal` path, executable memory telemetry.
3. `Ps4RuntimeConfig` built with movies-manifest candidates resolved
   (`resolve_movies_manifest` 173: `/app0/movies/prepared_movies_manifest.json`,
   `<asset_root>/prepared_movies_manifest.json`,
   `/app0/prepared_movies_manifest.json`,
   `<repo_root>/analysis/video/prepared_movies_manifest.json`), frame observer
   (421-429: telemetry frame record + every 300th frame stats/memory snapshot),
   exit callback and overlay callback bound to `RuntimeEntryBridge` (196-295).
4. `Ps4RuntimePorts ports(std::move(runtime_config))` (440; ELF ctor at 0x1c86 →
   0xd7a50); `bridge.input_state = &ports.inputState()`.
5. `RuntimeEngineConfig` (443-474): repo_root `/app0`, asset_root `/app0/assets`,
   save_root, movies manifest, language/system_language = launch language (default
   `en`), viewport 1280x720, `write_boot_outputs=false`, `replay_boot_flow=false`,
   `allow_missing_assets=false`, enable_persistence/assets/audio/input/video from
   ports defaults (all true), enable_boot_slice/ui/story/gameplay/overlay_render=true,
   overlay_callback → `bridge.drawEngineOverlay()`. `RuntimeEngine` constructed;
   `attachTelemetry(telemetry.telemetry())`; `RuntimeFacade` with milestone sink.
6. `facade.start(ports)` (486; `runtime_facade.cpp:42-112`):
   `ports.initializePlatform` (ELF `ps4_runtime_ports.cpp:139-164`:
   `dg::platform::initialize`, `resolveAppPaths("DrunkenGoddessReflux")`,
   `ensureAppDirectories`) → `PlatformReady`;
   `ports.preparePackage` (166-231): persistence `for_platform` +
   `ensure_directories` + `bootstrap`, then `AssetRegistry::mount`
   `/app0/assets` (ELF call 0xd93cc) → `PackageReady`;
   `ports.prepareTitle` (233-492): reject Software/Null renderer, require
   compile-time `kGnmCompiledIn` (`DG_PS4_GNM`; port line 50) and Ps4Gcm backend,
   `Renderer::initialize(1280x720, "Drunken Goddess Reflux")`, create
   `Ps4VideoPresenter` when GNM active (286-293), audio `Mixer(48000,64)` +
   `Ps4AudioRuntime::openWithMixer(48000/2ch)+start` (300-352), input
   `ReplayRuntimeInput` or `make_ps4_runtime_input()` + start (361-415), video
   `VideoService` + `Ps4VideoPresentation` + manifest candidates/loadManifest
   (418-492) → `TitleReady`;
   `ports.enterInteractive` (494-526): persistence `has_game_save` log,
   `run_saves_self_check(temp/DrunkenGoddessReflux/p29_saves_check)` (509),
   interactive ready → `InteractiveReady`, `StartupComplete`, phase Running.
   Failure at any stage: log `startup failed: ...`, flush telemetry, exit 1.
7. `telemetry.log_memory_snapshot()` (495); `engine.initialize()` (512;
   `runtime_engine.cpp:289-562` in order:
   assets mount 302-321 incl. `AssetRegistry::mount` at ELF 0xbb064;
   persistence `resolve_persistence_paths` + `ensure_directories` 323-340;
   overlay assets `FontAtlasRuntime::open` + `DgTextureLibrary::open` 342-376;
   UI `WidgetCatalog::load_repo` + `UiFlowRuntime::load_bindings_file` + settings
   (language, 1280x720, Fit, real text measure, arm timers, apply `"boot"` scenario)
   379-418; story `ScriptLibrary::load_from_file` + VM/router adapter 419-447;
   gameplay `SearchRuntime` + profile restore 448-487; audio `CueManifest` +
   `CueController` 488-510; video second `VideoService` + manifest
   (511-532, creation at 518-519); input `InputManager` 533-537; status initialized).
   Failure: log `runtime engine initialize failed: ...`, shutdown facade, exit 1.
8. `engine.start()` (522; `runtime_engine.cpp:564-578`) →
   `run_boot_to_title` (643-698): enter Boot `"boot_flow"`; BootSliceOptions
   (654-661): `fresh=false`, `write_outputs=false`, `replay_boot_flow=false`,
   `skip_splash=config.skip_splash` (default `true`, `runtime_engine.h:159`),
   `use_persistence_save=false`, `system_language` = launch language,
   `max_ticks=12000` (`kBootSliceDefaultMaxTicks`); `run_boot_slice(options)`
   (662); require `final_phase == title`; apply UI scenario `title_default`
   (682-683) or `replace_root("title")`; enter Title `"boot_title_reached"`.
   Failure: log `runtime engine start failed: ...`, shutdown, exit 1.
9. `facade.pump(ports, max_frames)` (541; `runtime_facade.cpp:114-126`): loop while
   `(max_frames==0 || frames<max_frames) && !ports.exitRequested()`:
   `ports.beginFrame()` (`ps4_runtime_ports.cpp:528`: monotonicNanos + frame timer
   tick) → `ports.stepFrame(dt)` (533-682): frames_stepped++, input poll, if
   renderer_initialized `presentation->tick(dt, overlay_callback)` (578) or
   legacy `presenter->present(...)`; overlay callback = `bridge.handlePortsOverlay`
   (`ps4_entry.cpp:241-294`) → `dispatchEntryFlowInput` (input-driven state
   transitions) → `engine.tick(dt)` → engine `overlay_callback` →
   `bridge.drawEngineOverlay()` (215-238) builds `D04RenderSink` and calls
   `engine.renderOverlay(*sink)` inside the open frame; then video marker,
   `frame_observer`, optional 1/60 sleep pacing; records last_frame_ok/error/
   fatal_error. `exitRequested` (684-695): fatal_error, config.exit_requested, or
   replay finished/error.
10. Post-loop error aggregation (543-561: fatalError, lastFrameOk, inputError,
    bridge.last_error, engine.status().last_error) → log error/exits 1; success log
    `runtime frame loop complete: frames= engine_frames= states=/9 current=`;
    shutdown (574-578): `engine.finishStateTelemetry()`, `engine.shutdown()`
    (`runtime_engine.cpp:607-641`), detach telemetry, `bridge.resetOverlay()`,
    `facade.shutdown(ports)` (`runtime_facade.cpp:128-142`: ports.shutdownTitle
    [697-791: presenter reset, video stop/reset, input stop/reset, audio stop/close
    + mixer reset, renderer.shutdown, cleanup marker], shutdownPackage [793-798:
    assets/persistence reset], shutdownPlatform [800-805]); telemetry flush/shutdown;
    exit 0/1.

### C. Ordered original-vs-port diff and classification

| # | Stage | Original (exe VA/rva) | Port (canonical source/ELF) | Verdict |
|---|---|---|---|---|
| 1 | OS bootstrap + CRT | Windows stub `PUKEY_GODDESS_SHOT_TRICK.exe` (entry rva 0x2848, embedded Shipping path) → OEP 0x1467cb628 → `__scrt_common_main_seh` 0x1467cb4b4 → main 0x14446c5c0 → wrapper 0x144464d10 | PS4 ELF entry 0xb9b98 → `main` (ELF 0x20, size 16630) | **Harmless** platform substitution |
| 2 | Launch args | wrapper parses `-unattended`, `-crashreports`, `-processaffinity[physical]=`, `-noexceptionhandler`, `-IgnoreDebugger`, `-noinnerexception`; `SetErrorMode(0x8003)` | `parse_launch_options` (`--replay/--save-root/--asset-root/--repo-root/--movies-manifest/--language`) + core CLI (`--run/--selftest/--max-frames/--simulate-fatal/--console-commands-check`); missing value exit 2 | **Harmless** for normal PS4 launch; language default `en` is covered in row 8 |
| 3 | Crash/exception handling | SEH installers 0x1444639e0/0x1444636c0 + crashreports/noexceptionhandler flags; "Starting"/"DefaultMain"/"Tick loop starting" logs | Logger/AppTelemetry + fail-fast exit 1; no PS4 exception/crash-dump hook | **Mismatch (follow-up, non-boot-blocker)**: no crash diagnostics equivalent for the user-reported PS4 crash |
| 4 | Engine lifecycle | `GEngineLoop` (rva 0x8707830): PreInitPreStartupScreen 0x1444679b0 → PreInitPostStartupScreen 0x144465c70 → perf/stats → Init 0x144463a20 → Tick loop 0x14446b0a0 while 0x8842e0a==0 → Exit 0x144462f70 | `facade.start` (ports platform→package→title→interactive) → `engine.initialize` → `engine.start` (`run_boot_to_title`) → `facade.pump` (beginFrame→stepFrame→presentation.tick→overlay→engine.tick→renderOverlay) → engine.shutdown → facade.shutdown (title→package→platform) | **Fixed / structurally equivalent** |
| 5 | Resource init order | RHI/global shaders/Slate/fonts/preload screens in PreInitPreStartupScreen and PostStartupScreen; paks mounted after `EarlyStartupMovie` (marker `0x7553aa0`) in PreInitPostStartupScreen; GEngine->Init/Start later at FEngineLoop::Init | Full `/app0/assets` pack mount in `preparePackage` **before** renderer/audio/input/video; UI/story/gameplay data loaded in `engine.initialize` **after** ports title setup | **Harmless ordering per se**; causes duplicate mount (row 6) and pre-title headless flow (row 9) |
| 6 | Asset + persistence mount | Mount paks once after EarlyStartupMovie | `Ps4RuntimePorts::preparePackage`: persistence `for_platform`+ensure+bootstrap + `AssetRegistry::mount` (ps4_runtime_ports.cpp:166-231, ELF call 0xd93cc); `RuntimeEngine::Impl::initialize`: `resolve_persistence_paths`+ensure_directories + `AssetRegistry::mount` again (runtime_engine.cpp:302-340, ELF calls 0xbb265/0xbb29b/0xbb064). Both registries retained until shutdown (ports reset 794; engine reset runtime_engine.cpp:619); `AssetPack::open_memory` keeps every pack's `bytes_` (dgpack.cpp:215-222) | **BLOCKER (PS4 memory risk)**: 10 packs = 2,444,803,422 B → two live copies = 4,889,606,844 B (~4.55 GiB) allocated and touched, plus resident entries/fonts/UI; ports registry is only used for log counts, engine registry only for `entries().size()` in initialize. Host repo worktree has no `assets/` or `movies/`, so host tests never exercise this path. Must dedupe to one mount / free after validation and verify on PS4 |
| 7 | Video service wiring | UE MoviePlayer (CreateMoviePlayer/CreateMoviePlayer/SetupLoadingScreenFromIni; boot logo movie handled by Boot.umap subsystem) | Two `VideoService` instances: ports `prepareTitle` (ps4_runtime_ports.cpp:418-492, `Ps4VideoPresentation`, manifest candidates incl. `/app0/movies/prepared_movies_manifest.json`) + engine `initialize` second `VideoService` (runtime_engine.cpp:511-532, engine.tick updates it). Staged manifest 3× identical sha `370f53cf...`; host canonical CMakeCache `DG_VIDEO_ENABLE_OPENH264=OFF`, `DG_FFMPEG_*` NOTFOUND, `DG_VIDEO_PS4_ORBIS=OFF` (PS4 configure cache not inspected locally) | **Harmless/redundant** (second service wasted; only ports video is presented); video decode availability **PENDING/unverified on PS4** — if same config, `createPs4VideoDecodeHook()` returns nullptr and no movie can decode (tracked by video tasks) |
| 8 | Language/locale | First-run `WB_LanguageSelect` over 15 languages (`DefaultGame.ini:533-547`); localized logo `T_PRERENDER_OP_{EN,JP,SC}`; saved/system language | `--language` default `en` (`ps4_entry.cpp:59,99`); `system_language` = launch.language; UI language/engine language set from config; no PS4 system-language query or persisted-language handoff in entry | **Mismatch (non-crash, user-visible)** |
| 9 | Pre-title boot sequence / first presented frame | Original enters `Boot.umap` after GEngine->Init/Start and renders boot notice + 40.54 s logo movie + first-run language select via real Tick/present loop before Title; later-run gating by `HasPlayedBootFlow`/`ShouldPlayBootFlow`/`SkipBootFlow` | `engine.start()` runs `run_boot_slice` synchronously before `facade.pump`: `use_persistence_save=false` (fresh memory save store each launch; persistence not consulted for boot gating), `write_outputs=false`, `skip_splash=true`, `max_ticks=12000`; `ConvertedBootMediaPlayer` only verifies `T_PRERENDER_OP_*` metadata against `video_inventory.json` and advances a deterministic timer (boot_slice.cpp:1046-1363), no decode/present; boot slice ends at Title (`final_phase=title`, ticks=2482, trace_hash `f476557f2ade1144`, 12/12 assets); first presented GNM frame (during `facade.pump`) is Title | **BLOCKER for boot-flow parity** (original presents pre-title boot content and gates later runs on saved system state; port never presents boot notice/logo/language select and always replays full first-run flow headlessly) |
| 10 | Splash | `ShowSplash` default true but no splash bitmap in PE `.rsrc` or pak; no `StartupMovies` config / `Default_Startup` movie (b15) | `skip_splash=true` (`runtime_engine.h:159`); host `--skip-splash` produces identical boot result (`f476557f2ade1144`) | **Harmless** |
| 11 | Failure/fail-fast handling | PreInit/PostStartup non-zero → log `0x1444628a0` + bail; Init return code becomes exit code; Tick ends on global 0x8842e0a; Exit skipped on 0x8842dd8 | Any ports stage/engine init/start/pump failure logs explicit error, runs teardown, exit 1; verified negative controls (`--missing-asset WB_Title`: Final phase error, ticks=1, AssetMissing, exit 1; `--media-failure`: ticks=48, MediaPlaybackFailed, exit 1) | **Fixed / improved diagnostics** |
| 12 | Online/EOS/SessionServices | SessionServices inside FEngineLoop::Init; Steam/EOS code present; boot/title not network-dependent (b15) | No EOS/SessionServices in entry | **Harmless** for boot/title (online features absent, separate track) |
| 13 | Config/data source | Cooked UE INI/cvars/paks under `PUKEY_GODDESS_SHOT_TRICK/Content/Paks` | Committed JSON/data files + dgpack bundles under `/app0` (staged 423 files verified present) | **Harmless implementation substitution** pending data-parity tracks; no missing `/app0` input found |
| 14 | Telemetry/milestones | UE log/stat hooks only | `AppTelemetry`: ProcessStart + PlatformReady/PackageReady/TitleReady/InteractiveReady/StartupComplete milestones, frame stats/memory every 300 frames | **Harmless addition** |

### D. Host verification run (observed)

All binaries built from `work/wt-p93-canon` (`work/p93-a32-build`, Release; CMakeCache
`CMAKE_HOME_DIRECTORY=C:/dgps4-a32/work/wt-p93-canon`):

| Command | Observed output | Exit |
|---|---|---|
| `dg_ps4_runtime_entry_flow_tests.exe` (cwd `work/wt-p93-canon`) | `dg_ps4_runtime_entry_flow_tests: PASS (telemetry log: C:\Users\RDP\AppData\Local\Temp\dg_p92_entry_flow_telemetry.log)` | 0 |
| `dg_ps4_entry_real_flow_tests.exe` | `[test] entry_real_flow_with_app_telemetry` / `dg_ps4_entry_real_flow_tests: PASS log=C:/Users/RDP/AppData/Local/Temp/dg_p91_entry_flow_5973322613800/entry_telemetry.log` | 0 |
| `dg_ps4_runtime_engine_tests.exe` | `dg_ps4_runtime_engine_tests: PASS` | 0 |
| `dg_ps4_runtime_real_flow_tests.exe` | `[test] real_host_runtime_flow_with_telemetry` / `[real-flow] boot=Title boot_writes=2 flow_final=gameplay score=30 pause_opens=1 settings_opens=1 round_hash=be9a6e1aeb039f74 search_result=2 save_loads=1 telemetry_coverage=9/9` / `dg_ps4_runtime_real_flow_tests: all checks passed` | 0 |
| `dg_ps4_app_tests.exe` | `dg_ps4_app_tests: all checks passed` | 0 |
| `dg_boot_slice_cli.exe --repo-root . --no-write-outputs` (cwd `work/wt-p93-canon`) | `final_phase=title`; `entered_states=boot_checks,loading,boot_notice,boot_logo,language_select,title`; `ticks=2482`; `trace_lines=35`; `trace_hash=f476557f2ade1144`; `assets_loaded=12/12`; `active_language=en`; `ui_language=en`; `logo_uri=Movie/Logo/T_PRERENDER_OP_EN.mp4`; `logo_played=true`; `save_mode=memory`; `save_recovered=false`; `save_writes=2` | 0 |
| same + `--skip-splash` | identical result (`final_phase=title`, `ticks=2482`, `trace_hash=f476557f2ade1144`, 12/12 assets) | 0 |
| same + `--missing-asset WB_Title` | `final_phase=error`; `ticks=1`; `assets_loaded=0/12`; `error_code=AssetMissing`; `error=AssetMissing: missing asset: WB_Title` | 1 |
| same + `--media-failure` | `final_phase=error`; `ticks=48`; `logo_played=true`; `error_code=MediaPlaybackFailed`; `error=MediaPlaybackFailed: logo Movie/Logo/T_PRERENDER_OP_EN.mp4: injected media playback failure` | 1 |

Note: the host worktree has `data/` (43 files, 7,366,096 B) and `analysis/`
(672 files, 172,498,779 B) but **no** `assets/` and **no** `movies/` directory, so
the host boot/entry tests do not exercise the real 10-pack `/app0/assets` mount, the
pack double-mount memory path, the staged movie files, or GNM presentation. Original
recon logs and scripts are under `work/par01-a32/` (`pe_recon.py`, `pe_entry.py`,
`pe_startup.py`, `pe_dis2.py`, `pe_scan.py`, `pe_summary.py`, `launcher_*.py`,
`orig_entry_chain.py`, `elf_dis.py`, `elf_dis2.py`, `pe_entry.log`, `pe_startup.log`,
`guarded_b.log`, `preinit_scan.log`, `preinit_post_scan.log`, `init_scan.log`,
`tick_scan.log`, `exit_scan.log`, `launcher_recon.log`, `launcher_res.log`,
`elf_dis.log`).

## Changes

- Added `reports/helpers/par01-agent-32.md` (this report) on branch
  `agent-32/help-par01` created from `origin/main` `eb38eb2d`. No source or asset
  files changed by this helper (trace/verification row only). Recon scripts and raw
  scan logs are kept outside the repo under `work/par01-a32/`.

## Verification

- Confirmed canonical worktree `work/wt-p93-canon` is clean at
  `5ad3c14af19980e608cbaf7f840f82773c52d967`; recorded sha256 of all five
  `src/ps4_app` files listed in section B (`Get-FileHash -Algorithm SHA256`).
- Confirmed candidate artifact hashes/sizes: `drunken_goddess.elf` recalculated
  sha256 `a1b86d9f...` (8,561,560 B), readelf header/symbols (entry 0xb9b98, 562
  sections, symbols above); `eboot.bin` and PKG hashes read from
  `work/p93-a32-final/package-report.json` / `build-info.txt` / `SHA256SUMS.txt`
  (not present locally to re-hash); package staging file list/bytes/hashes read from
  `package-report.json` (423 files, all `/app0` inputs verified present).
- ELF disassembly verified the built binary matches source wiring: `main` calls
  `parse_cli` (0xa3b→0xe4cf0), `AppTelemetry::initialize` (0x1191→0xffa50),
  `Ps4RuntimePorts` ctor (0x1c86→0xd7a50), and contains
  `Ps4RuntimePorts::preparePackage` (0xd8aa0-0xd9d90 with `AssetRegistry::mount`
  at 0xd93cc) and `RuntimeEngine::Impl::initialize` (0xbade0-0xbe482 with second
  `AssetRegistry::mount` at 0xbb064 and `resolve_persistence_paths` at 0xbb265);
  `RuntimeFacade::start` 0xca420 and `pump` 0xcab00 present.
- Ran all five host test executables and four `dg_boot_slice_cli` invocations listed
  in section D; observed exact outputs/exit codes above. No failures in the host
  tests; negative controls fail fast with exit 1.
- Compared original exe entry xrefs/markers (`work/par01-a32/*.log` from pefile +
  capstone disassembly of the shipping exe, sha256 `9c657b78...`) against port
  source lines and ELF symbols; cross-checked b15 (`reports/tasks/b15.md`,
  `docs/gameplay/boot_sequence.md`) for splash/startup-movie and Boot.umap facts.

**Limitations / PENDING:** no PS4 console execution from this RDP, so the duplicate
pack-mount memory behaviour, GNM first-frame/boot presentation, and real video
decode are unverified on hardware and must be treated as blockers/risks until
retested on console. The `.pkg` was not present locally (hash from p93 final
metadata); package files were not re-extracted locally (staging manifest used). The
Windows bootstrap launcher's game-launch call site, PE TLS callbacks, and the exact
compiled `ShouldPlayBootFlow` branch conditions were not fully reversed. PS4
configure cache for OpenH264/FFmpeg was not inspected (only host canonical cache
cited).

## Handoff / Next steps

1. **Owners (p93/p95): dedupe the asset mount before the next console package.**
   Either reuse the `Ps4RuntimePorts` registry in `RuntimeEngine` or drop the
   ports-side `AssetRegistry::mount` (it is only logged and reset in
   `shutdownPackage`), and release/avoid retaining pack buffers after validation;
   then re-measure memory on PS4. Current code allocates 4,889,606,844 B of pack
   buffers for the staged 10 packs (2 copies).
2. **Boot-flow presentation parity:** present the boot notice/logo/language-select
   flow through the real GNM presenter/tick loop instead of the headless
   `run_boot_slice` before `facade.pump`, decode the localized logo MP4 via a real
   decode path (see video tasks), and wire `PersistenceBootSaveStore` /
   `HasPlayedBootFlow`/`ShouldPlayBootFlow` so first-run vs later-run boot gating
   matches the original (b15 section 8/17).
3. **Locale wiring:** query PS4 system language (and saved language) instead of
   pinning `--language` default `en` at `ps4_entry.cpp:59,99,448-449`.
4. **Crash diagnostics:** add PS4 exception/signal/crash handling around `main`
   (and log flush on fatal paths) to diagnose the user-reported crash; verify the
   canonical PKG `c1d9a22a...` on console after items 1-2 and record the result in
   `par01` / p93/p95 threads.
5. **Cross-check:** see `b15.md` for original boot/splash evidence; report on branch
   `agent-32/help-par01`; recon script/log evidence on this RDP under
   `work/par01-a32/`.
