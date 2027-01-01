# par01-agent-37 — P01-A: original boot/entry requirements vs port `/app0` inputs, launch args and `RuntimeEngine` wiring

Row: **P01-A** (assigned split in `#par01`: a10 / a5 / a37; my declared unique slice is the **PORT `/app0` input inventory + launch args + `RuntimeEngine` wiring vs ORIGINAL boot/entry requirements**).
Agent: `agent-37`, helper on `par01`, branch `agent-37/help-par01`.
Report path: `reports/helpers/par01-agent-37.md`.

## Summary

**Truthful row verdict: PASS for canonical `/app0` boot-input completeness and host `RuntimeEngine` fail-fast/start wiring; MISMATCH (low/medium, non-blocking for default PS4 boot) for the original launch-switch surface; BLOCKED for on-console GNM/D04RenderSink and real `/app0` mount verification (no PS4 hardware).**

Pinned artifact / candidate:

- Canonical package `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`, 2,784,952,320 B, sha256 `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755` (file `work\p93_a37\cand_a44\...pkg`; `SHA256SUMS.txt` agrees).
- Extracted `/app0` root `work\p93_a37\extract_a37\uroot`: 422 files, 2,762,823,233 B (analysis 184/65,050,395 B; assets 104/2,564,615,540 B; data 43/7,366,096 B; movies 86/118,678,386 B; sce_module 2/105,616 B; sce_sys 2/102,960 B; eboot.bin 6,904,240 B sha256 `38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70`).
- Candidate source `origin/agent-2/p95` @ `2c594d427ecd8ce812937b0572227aa940326d69` (worktree `work\a37\wt-par01-cand`). `origin/main` is `eb38eb2d671d5b76367386ca4295f88bed61cb78` and **lacks `RuntimeEngine`**; any P01-A check against `main` is stale.
- Canonical-build source commit `5ad3c14af19980e608cbaf7f840f82773c52d967`; host libs used for the probe were built from `a900566a502579624460917ada274978ec62195b`. `git diff --stat` is empty for `src/ps4_app src/bootslice src/persistence src/platform src/gameplay/boot_sequence.{cpp,h} src/core/cli.{cpp,h} src/ui src/runtime src/audio src/video src/story` between `5ad3c14a` and `2c594d42`, and empty for `src/ps4_app src/bootslice src/persistence src/platform src/gameplay/boot_sequence.cpp src/core/cli.cpp` between `a900566a` and `2c594d42`.

Stale/adjacent evidence flagged: the interim TEST-ONLY package `6c411665...` (2,783,248,384 B) is not the pinned artifact; its missing boot pins + stale manifest `1df0c144...` + host-mangled shader path are separately documented in `reports/tasks/p95.md`. This row used only canonical `c1d9a22a` plus the original Windows artifacts in `C:\dgps4-cache\original`.

## Findings

### 1. Original boot/entry requirements (source of truth)

Original artifacts verified by hash:

| Artifact | Bytes | SHA-256 |
|---|---:|---|
| `PUKEY_GODDESS_SHOT_TRICK.exe` (launcher) | 736,048 | `dfbaba080d024d80800c4b28fb36b13369e474a72083ab16439cbe0223a7c41a` |
| `PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` | 151,393,064 | `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082` |
| `Content\Paks\PUKEY_GODDESS_SHOT_TRICK-Windows.pak` | 592,471,391 | `5ce71aed856d5d417ae661e52989a24842a5222c9a825f3c8b416287e12664bb` |
| `Content\Paks\PUKEY_GODDESS_SHOT_TRICK-Windows.ucas` | 390,163,568 | `03a5b87ed0fb7629b01eb1ec83505112cb2949485d56c89b75fd157a1b198d4b` |
| `Content\Paks\PUKEY_GODDESS_SHOT_TRICK-Windows.utoc` | 849,459 | `6a4290fe24af158daa1630ae76bb4a34b855ae01df088b4e911c7aec40ba89e0` |
| `Content\Paks\global.ucas` | 3,485,872 | `40c9c3bb050cf4eaf2c863e80603dae1b67347465b276fccf5de6bcacef17412` |
| `Content\Paks\global.utoc` | 842 | `df13f8e852adcf1deefc024e1507c7e576e9f81c246750a4428d9696ff2d6ada` |

Command:

```powershell
python tools\verify_boot_evidence.py --original C:\dgps4-cache\original
```

Output: `PASS checks: 366` / `OK: all recorded evidence offsets/hashes verified against original artifacts` (exit 0).

Original boot/entry chain (from `analysis/gameplay/boot_sequence.json` + `analysis/metadata/engine.json`, all offsets re-verified by the 366 checks above):

- Root launcher starts `<Project>\Binaries\Win64\<Project>-Win64-Shipping.exe`; launcher strings confirm `PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` and the VC++/GameInput redistributables.
- Shipping-exe `FEngineLoop` label order (file offsets): `PreInitPreStartupScreen` `0x7552b00` → `LoadPreInitModules` `0x7553048` → `AppInit` `0x7553140` → `FPlatformSplash::Show()` `0x75534b0` → `FSlateApplication::Create()` `0x75534c8` → `RHIInit` `0x7553608` → `CompileGlobalShaderMap` `0x75537c8` → `CreateMoviePlayer` `0x75537e0` → `FPreLoadScreenManager::Create` `0x75537f8` → `PlayFirstPreLoadScreen` `0x75538c0`; then `PreInitPostStartupScreen` `0x75539b0` → `MountPaksAfterEarlyStartupScreen` `0x7553ab8` → `FShaderCodeLibrary::OpenLibrary` `0x7553b38` → `LoadAssetRegistryModule` `0x7553b58`; then `FEngineLoop::Init` `0x7553fe8` → `GEngine->Init` `0x7554068` → `GEngine->Start` `0x7554178` → `WaitForEngineLoadingScreenToFinish` `0x7554190` → `WaitForMovieToFinish` `0x75541b8`.
- First map: `DefaultEngine.ini` `GameDefaultMap=/Game/Bacchus/Maps/Boot.Boot` (pak entry `PUKEY_GODDESS_SHOT_TRICK/Config/DefaultEngine.ini`, encoded entry `0x106a4`, data offset `0x2ae8800`); title map = Boot.Boot; main game map `LV_Sandbox_MainGame`.
- Required boot assets recorded by `boot_config.required_assets` (12) and utoc name table: `Boot.umap` (@utoc `0x9b88c`), `BP_GameMode_Boot` (`0x8c00a`), `BP_PlayerController_Boot` (`0x92124`), `WB_Boot` (`0xa4cf4`), `WB_LanguageSelect` (`0x8c199`), `WB_Title` (`0x92be2`), `WB_Title_Logo` (`0x8d5e8`), `WB_Setting`, `CS_Title_NewGame` (`0x910bd`), `CS_Title_Continue` (`0xab53f`), `CS_Title_Settings`, `CS_Title_Exit` (`0xa2721`); plus `Entry.umap` (`0x808c1`), `MP_Logo` (`0x85eb8`), `MP_Logo_Video` (`0x9e4c9`).
- Logo movies are real pak entries: `Content/Bacchus/Movie/Logo/T_PRERENDER_OP_EN.mp4` (data offset `0x11743000`, 83,715,183 B), `..._JP.mp4` (`0x16719800`, 83,685,215 B), `..._SC.mp4` (`0x1b6e8800`, 53,918,832 B). `StartupMovies` is absent and `Default_Startup` has no matching file in the pak (`0x716d328`).
- Boot flow state order (`data/config/boot_config.json` converted from original evidence): `boot_checks → (splash) → loading → boot_notice → boot_logo → language_select → title`; 15 languages (`en, ja, zh-Hans, zh-Hant, ko, ru, fr, de, es-ES, es-419, it, pt-BR, pl, tr, th`); default language `en` (original `GetDefaultCulture` unresolved, `u5`); `show_splash=false`, `splash_skippable=true`; logo variant rule `ja→JP`, `zh-Hans→SC`, else `EN`; notice text keys `SYS_ATTENTION_010/020`; save class `BCS_SystemSaveGame`.
- Original launch switches observed in the shipping exe (`engine.json` + `exe_string_evidence`): project-specific `-NoEOS` (UTF-16 at `0x7554ae0`), `NOSPLASH` (`0x69e8698`), plus UE strings `-nullrhi` (`0x6965bf2`), `-SkipStartupPaksWildCard=` (`0x69dfb48`), `-language`, `-log`, `-fullscreen`, `-d3d11`, `-d3d12`, `-dx12`; project boot-switch aliases recorded in `boot_config.switches`: `nosplash/no-splash/skip-splash`, `replay-boot-flow/replaybootflow`, `noeos/no-eos`; defaults `offline=true`, `replay_boot_flow=false`, `skip_splash=false`, parsing strips leading dashes and ignores unknown arguments.
- Original save path strings: `SaveGames/` (`0x705ecb8`) and `%s.sav` (`0x705ecf8`); exact slot filenames/keys for `HasPlayedBootFlow`/language are unresolved in original evidence (`u4`).
- Original display/audio defaults (`boot_sequence.default_settings_summary`): initialise video at 1920x1080 (or platform mode), UI custom DPI scaling (72), SDF font atlas 2048, audio 48 kHz / 1024-frame callback, offline-first (EOS/Steam not required for boot).

### 2. Port `/app0` inputs required by `ps4_entry.cpp` + `RuntimeEngine` (canonical `c1d9a22a`) — all present and verified

Required-path inventory (sizes and full SHA-256 observed in `uroot`):

| Path under `/app0` | Bytes | SHA-256 | Consumer |
|---|---:|---|---|
| `eboot.bin` | 6,904,240 | `38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70` | PS4 loader; `measure_file_bytes(platformExecutablePath())` telemetry (non-fatal if absent) |
| `assets/manifest.json` | 1,131,680 | `e74af7a2dbd5a71e31aa850bffa21bca8d87d45befd6f89010824fddc0754953` | `AssetRegistry::mount`, pack SHA-256 verification on |
| `assets/packs/*.dgpack` (10) | 2,444,803,422 | all 10 match manifest | `AssetRegistry`/`DgTextureLibrary` (`packs/ui.dgpack`, `packs/textures.dgpack`, …) |
| `assets/shaders/*.sb` (7) | 2,052 | — | PS4 GNM shader dir (`/app0/assets/shaders`) |
| `data/config/boot_config.json` | 43,321 | `79292385cd714a6988385a7e52bc5a276411196f9e15824049511c2e985750c2` | `boot_slice` boot config (also pack entry `core:data/config/boot_config`, same size/SHA) |
| `data/config/index.json` | 7,019 | `2e3924b5b687a5491ea7956db25b5472d74cbf67ce9eb304714f3bd67f1aeddd` | dataset index (5 datasets: input_map, audio_cues, boot_config, save_schema, replay_version) |
| `data/config/input_map.json` / `save_schema.json` | 255,568 / 49,914 | `73251830…` / `8b48817e…` | config datasets |
| `data/ui/font_manifest.json` | 57,142 | `b5d3d6244db9f1866a293555e95b15df6dc62d181ca02d751fb67fd3aa2056f6` | `FontAtlasRuntime::open` |
| `analysis/fonts/font_atlas_manifest.json` | 4,096,679 | `85f200d7a74f738e80521fa01b5c737e90313b645600d1e8cbf8f94a0a818a7f` | `FontAtlasRuntime::open` |
| `analysis/fonts/atlas/*.r8` (47) | 49,283,072 | 47/47 size+SHA match manifest | `FontAtlasRuntime` pages (1024×1024, 1,048,576 B each) |
| `data/audio/audio_cue_manifest.json` | 125,487 | `2d0a4858e23551807c5533aa64a36a3396aaf4e8909f71bda5042e98bafc4fa3` | `CueManifest::loadFromFile` + `CueController::init` |
| `analysis/ui/runtime/ui_texture_index.json` | 56,881 | `4da351c239d851a8e5c0b574eda3d0730b66601150a1477c3f67760a4d674694` | `DgTextureLibrary::open` |
| `analysis/ui/runtime/p18_flow_bindings.json` | 294,157 | `33400a83c4982088ff95917b4bec00e843b061e33ecf8e16cd6e59bedaa8adb4` | `UiFlowRuntime::load_bindings_file` |
| `analysis/ui/layouts/index.json` | 106,729 | `dc46786499a603639c3c7efc06cdbcb8b640a361bb004f70153bc017a0a8e315` | `WidgetCatalog::load_repo` (`load_layouts`) |
| `analysis/ui/layouts/screens.json` | 102,621 | `22aa8b3531093d900471676d880a8f17e2a606151b61877be29641af91d5a508` | UI catalog |
| `analysis/ui/layouts/widgets/**` (total layouts 104 files) | 3,316,801 total | 5 boot layouts present (`Boot/WB_Boot`, `Boot/WB_LanguageSelect`, `Title/WB_Title`, `Logo/WB_Title_Logo`, `Setting/WB_Setting`) | `WidgetCatalog` |
| `analysis/ui/widget_inventory.json` | 1,085,431 | `737f664951681bd7530f9a2f55cc7f54139124b8a8473f1e19639ebdbb95d0dd` | `WidgetCatalog::load_inventory` |
| `data/localization/localization.json` | 1,489,004 | `ce6fbc26cec84b8ef32354f1510d23ee1ea0721ac9ffd322e95cd1050abfd854` | `WidgetCatalog::load_text_tables` combined tables |
| `analysis/gameplay/extracted/text/*.json` (17 files + index) | — | — | `WidgetCatalog::load_text_tables` (`UI`, `System`; soft-warning if absent) |
| `analysis/gameplay/blueprint_probe.json` | 119,926 | `f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9` | `boot_slice` asset mapping for `Boot.umap`, `BP_GameMode_Boot`, `BP_PlayerController_Boot` |
| `analysis/gameplay/extracted/event_scripts/title.json` | 8,457 | `f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d` | `boot_slice` mapping for `CS_Title_NewGame/Continue/Settings/Exit` |
| `analysis/video/video_inventory.json` | 491,557 | `a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817` | `boot_slice` logo metadata verification |
| `analysis/gameplay/story_bundle.json` | 3,475,630 | `07185bc0632f4bceee3849624b2385bfb8a5233f96ec7f51a8c7437f9c444e70` | `ScriptLibrary::load_from_file` |
| `movies/prepared_movies_manifest.json` | 292,017 | `370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f` | `resolve_movies_manifest` preferred path; `VideoService::loadManifest` |
| `movies/movie_00..84.mp4` (85) | 118,386,369 total | 85/85 `output.sha256` + bytes match manifest | `VideoService`; boot logo `movie_68/69/70.mp4` |
| `assets/prepared_movies_manifest.json`, `analysis/video/prepared_movies_manifest.json` | 292,017 each | both byte-identical to `movies/…` (`370f53cf…`) | fallback candidates in `resolve_movies_manifest` |
| `assets/video/movie_00..84.mp4` (85) | 118,386,369 | manifest loose entries | `assets/manifest.json` loose entries (duplicate of `movies/`) |
| `sce_module/libc.prx` (52,800), `libSceFios2.prx` (52,816), `sce_sys/keystone` (96), `sce_sys/about/right.sprx` (102,864) | — | — | PS4 loader/prx auth, not read by `RuntimeEngine` |

`PARAM_SFO` (PKG entry 9, `0x434` B) and `ICON0_PNG` (PKG entry 13, `0x954D` B) are PKG header entries (see `pkg-listentries.txt`), not inner PFS files; their absence from `uroot` is expected, not a missing `/app0` input.

Structural checks (script `C:\Users\RDP\AppData\Local\Temp\opencode\a37_verify_bundle.py`, full output saved `a37_verify_bundle_out.txt`):

- `assets/manifest.json`: 10 packs, 10/10 exist with exact size+SHA-256 (`pack failures: 0`); 2,681 entries = 2,596 `pack` + 85 `loose`; 0 loose files missing; 0 references to unknown packs. Pack sizes/SHA-256: core 952,163 `c8d12d87…`, data 3,393,121 `504df306…`, fonts 41,789,450 `fe50a97b…`, ui 92,409,984 `b4ed9ca4…`, audio 5,059,540 `cb812ca7…`, audio_bgm 566,989,288 `c3efdc89…`, audio_se 59,436,256 `c742602e…`, audio_voice 358,782,048 `fa7deddf…`, textures 1,064,824,576 `7806707c…`, misc 251,166,996 `a898b9b9…`.
- Fonts: `pages=47 page_count=47 missing=0 hash/size_mismatch=0 faces=15 unbaked_faces=2 extra atlas files not declared: []`; stacks `main`, `heading`.
- UI texture index: 91 entries (74 in pack `ui`, 17 in pack `textures`), `unresolved=0`, `summary.resolved=93/93`, `layout_textures=93`, `missing path fields=0`.
- P18 flow bindings: 18 screens, 28 scenarios, 37 flows, 72 dispatch_rules, 6 inputs, 5 navigation groups; RuntimeEngine reported `ui_screens=18 ui_scenarios=28 ui_rules=72`.
- Movies: `missing=0 size_mismatch=0 sha_mismatch=0`; summary `passed=85 failed=0`, policy `uniform720`, 85 outputs all 1280×720; logo entries are `T_PRERENDER_OP_EN/JP/SC.mp4 → movies/movie_68/69/70.mp4` (`/app0/movies/movie_68.mp4` etc., output SHA-256 `6badd1ba…` / `a72717ad…` / `bf404489…`). `movies/prepared_movies_manifest.json`, `assets/prepared_movies_manifest.json`, `analysis/video/prepared_movies_manifest.json` are identical (`370f53cf…`).
- Boot config: 15 languages, `show_splash=false`, `splash_skippable=true`, `required_assets` 12, `switches.defaults={offline:true, replay_boot_flow:false, skip_splash:false}`, `maps.boot_map=/Game/Bacchus/Maps/Boot.Boot`, `notice_text` body/heading keys `SYS_ATTENTION_010/020`.

### 3. Original assets vs port inputs — mapping, not missing files

The canonical `/app0` does **not** contain original UE package names (`Boot.umap`, `BP_GameMode_Boot`, `BP_PlayerController_Boot`, `WB_Boot`, `WB_LanguageSelect`, `WB_Title`, `WB_Title_Logo`, `WB_Setting`, `CS_Title_*`); `assets/manifest.json` entries contain no `.umap`/Boot/WB_ names. This is an expected format transform, not a missing boot input, because `boot_slice.cpp` (`converted_boot_asset_mappings()`, lines 261-278) maps all 12 original required assets to recovered JSON artifacts:

- `Boot.umap`, `BP_GameMode_Boot`, `BP_PlayerController_Boot` → `analysis/gameplay/blueprint_probe.json` (probe entries include `Bacchus/Maps/Boot.umap` generated class `Boot_C` kind `blueprint`, `BP_GameMode_Boot_C` parent `BCS_GameModeBase`, `BP_PlayerController_Boot_C`; boot-slice summary reports 12/12 `loaded=true`, e.g. `Boot.umap` export_count 23, detail `generated_class=Boot_C probe_kind=blueprint parent=LevelScriptActor exports=23 functions=11 expressions=163`).
- `WB_Boot`, `WB_LanguageSelect`, `WB_Title`, `WB_Title_Logo`, `WB_Setting` → `analysis/ui/layouts/widgets/Bacchus/Art/UI/{Boot,Title,Logo,Setting}/…json` (all five files exist; layouts total 104 files).
- `CS_Title_NewGame`, `CS_Title_Continue`, `CS_Title_Settings`, `CS_Title_Exit` → `analysis/gameplay/extracted/event_scripts/title.json`.
- Original `Movie/Logo/T_PRERENDER_OP_{EN,JP,SC}.mp4` inside pak → port `movies/movie_68..70.mp4` (transcoded uniform720, same logical logo URIs `Movie/Logo/T_PRERENDER_OP_{EN,JP,SC}.mp4` in `boot_config.logo_movies` and boot-slice `logo_uri=Movie/Logo/T_PRERENDER_OP_EN.mp4`).
- Original pak `Config/DefaultEngine.ini` etc. → port `data/config/boot_config.json` + `data/config/index.json` datasets.

Residual differences (documented, not placeholders): the port uses pre-baked 1024×1024 R8 atlas pages (47 pages) instead of UE's SDF atlas 2048; converted JSON layouts replace cooked UMG packages; both are the accepted converted format of this port.

### 4. `RuntimeEngine` wiring vs original entry order

Port entry wiring (`src/ps4_app/ps4_entry.cpp`, candidate `2c594d42`):

- `parse_launch_options` (`ps4_entry.cpp:134-168`) parses only double-dash options: `--replay`, `--save-root`, `--asset-root`, `--repo-root`, `--movies-manifest`, `--language` (both `--opt VALUE` and `--opt=VALUE`); defaults `repo_root=/app0` (`:57`), `asset_root=/app0/assets` (`:58`), `language=en` (`:59`). Remaining args go to `dg::core::parse_cli` (`:310`).
- `resolve_movies_manifest` (`:173-190`) order: explicit `--movies-manifest`, `/app0/movies/prepared_movies_manifest.json` (`:179`), `<asset_root>/prepared_movies_manifest.json`, `/app0/prepared_movies_manifest.json` (`:181`), `<repo_root>/analysis/video/prepared_movies_manifest.json` (`:182`). Canonical PKG hits the first default candidate.
- `RuntimeEngineConfig` (`:444-467`): `repo_root=/app0`, `asset_root=/app0/assets`, `save_root=--save-root` (empty → PS4 default `/data/DrunkenGoddessReflux/save`, `paths_ps4.cpp:84-86`), `movies_manifest_path` resolved above, `language=system_language=--language` default `en`, `viewport_width/height = ports.config().render_width/height` (default 1280×720, `ps4_runtime_ports.h:55-56`), `write_boot_outputs=false`, `replay_boot_flow=false` hardcoded, `allow_missing_assets=false` (`:457`), every real module enabled (`:458-467`), `skip_splash` left at `RuntimeEngineConfig` default `true` (`runtime_engine.h:159`), matching `boot_config.show_splash=false`.
- `RuntimeEngine::initialize` (`runtime_engine.cpp:289-548`) mounts assets with `verify_pack_sha256=true` → persistence (creates save dirs) → `FontAtlasRuntime::open` → `DgTextureLibrary::open(asset_root, ui_texture_index.json)` → `WidgetCatalog::load_repo` + `UiFlowRuntime::load_bindings_file` + `apply_ui_scenario("boot")` → story bundle → gameplay/search runtime → audio cue manifest → video manifest → input → overlay callback. With `allow_missing_assets=false`, failure in any **initialize-stage** input returns false and `ps4_entry` logs `runtime engine initialize failed` and returns 1.
- `RuntimeEngine::start` (`:570-580`) calls `run_boot_to_title` (`:643-696`): `BootSliceOptions{repo_root, output_dir=<repo_root>/boot_slice_output, fresh=false, write_outputs=false, replay_boot_flow=config.replay_boot_flow, skip_splash=config.skip_splash, use_persistence_save=false, system_language=config.system_language, max_ticks=kBootSliceDefaultMaxTicks=12000}` → `run_boot_slice`; then applies UI scenario `title_default` and enters `Title`. Boot-pin failures (`blueprint_probe.json`, `title.json`, `video_inventory.json`, `boot_config.json`) surface at **start()**, not initialize(), as `AssetMissing` (verified in negative control below).
- `tick` (`:582-600`): `UiFlow`/timers, input, video, audio, then invokes `overlay_callback` once. In `ps4_entry` the callback is non-empty, so engine's host `SoftwareQuadSink` fallback is disabled and GNM `D04RenderSink` is used (`ps4_entry.cpp:419-442, 468-472`; `runtime_entry_v2.md` §1-2). Host probe left the callback empty so the default `SoftwareQuadSink` exercised real-asset rendering.
- Order difference vs original (cite for P01-D owner): original UE does RHI/shader/movie-player/preload-screen init in `PreInit` then opens the map via pak/IoStore; port initializes converted data/fonts/textures/UI/story/audio/video first, then runs deterministic `run_boot_slice` (ticks=2482 to title) before the first real frame. Both reach notice → logo → language_select → title, but the port's boot flow is driven synchronously in `start()` rather than during engine ticks; no original `MP_Logo` media player is constructed before the first map (logo metadata is verified and video service catalog loaded; actual logo playback during boot slice is timer/state based with payload present). On-console GNM/D04RenderSink presentation remains PENDING.

### 5. Mismatch / diff table

| # | Area | Original requirement | Port (canonical `c1d9a22a` / candidate `2c594d42`) | Verdict / severity | Root cause / fix |
|---|---|---|---|---|---|
| M1 | `/app0` boot inputs | Boot map/assets, configs, pak movies, fonts, UI texts | All 30 required paths present; 10/10 packs, 47/47 atlas pages, 85/85 movie files, 2,681 manifest entries verified; host `RuntimeEngine` initializes with `allow_missing_assets=false`, starts, reaches title (ticks 2482), 3 ticks render 393 draw calls, 0 errors/notes | **PASS** | None. Keep pins in packaging gate |
| M2 | Missing-boot-pin behavior | Missing `Boot.umap`/boot data aborts startup | Host negative control with `blueprint_probe.json` removed: `initialize=true`, `start=false`, `boot_error=AssetMissing: missing asset: Boot.umap: AssetMissing: missing asset: Boot.umap`, `boot_phase=error`, exit 1 — matches interim user crash signature | **PASS** (fail-closed at start) | Pins present in canonical; not a defect of canonical |
| M3 | Original UE/project launch switches | `-NoSplash`, `-NoEOS`, `-ReplayBootFlow` aliases (`boot_config.switches`), UE `-language=`, `-log`, `-nullrhi`, `-SkipStartupPaksWildCard=`; unknown switches ignored | `ps4_entry.cpp` accepts only `--repo-root/--asset-root/--save-root/--movies-manifest/--language/--replay` plus core CLI `--help/-h/-V/--version/--self-test/-v/--verbose/-q/--quiet/--log-level/--log-file/--max-frames/--no-telemetry/--telemetry-file/--simulate-fatal/--console-commands-check/--`. Single-dash unknown arg size>1 hits `cli.cpp:191-192` `unknown option: <arg>` exit 2. After `--` they are inert passthrough (`cli.cpp:66,194`; `ps4_entry` only logs count). `parse_boot_switches()` (`boot_sequence.cpp:145-166`) has **no production caller** (only unit test `tests/test_boot_sequence.cpp:277-300`); `replay_boot_flow=false` hardcoded (`ps4_entry.cpp:453`); `--skip-splash/--replay-boot-flow/--no-eos` not accepted as double-dash options | **MISMATCH (low for default console boot; medium for parity/launcher use)** | Default PS4 boot has no args and original defaults are `offline=true`, `show_splash=false` (engine default `skip_splash=true`), so default flow matches. Fix: in `parse_launch_options` consume/ignore known original switches (or route to `parse_boot_switches` and map `skip_splash/replay_boot_flow` into `engine_config`); accept `-language=…`/`--language`; don't let UE switches hit `parse_cli` unknown-option |
| M4 | Save path/schema | Original `SaveGames/%s.sav` via UE save system; slot names unresolved (`u4`) | Port PS4 save root `/data/DrunkenGoddessReflux/save`, files `save/save/system.sav`, `save/save/{profile,challenge}.sav`, `save/save/slots/slot_N.sav`, `save/config/settings.sav`, `achievements.sav` (`persistence/include/dg/persistence/paths.hpp:7-13`) | **MISMATCH (expected platform transform; original slot parity UNPROVEN)** | PS4 cannot use Windows `SaveGames/`; original `u4` unresolved. Needs P01/original save-key parity check for `HasPlayedBootFlow`/language keys; boot-slice summary shows system.sav 172 B, settings.sav 1144 B written |
| M5 | Entry render/UI viewport | Original default 1920×1080 video output, 1920×1080 UI design surface; `RuntimeEngineConfig` comment says ports may override to 1920×1080 | `Ps4RuntimeConfig.render_width/height` default 1280×720 (`ps4_runtime_ports.h:55-56`), used for renderer AND `engine_config.viewport_width/height` (`ps4_entry.cpp:417-418,450-451`); UI layouts design 1920×1080 (`ui_extracted.cpp:1239-1240`), scaled Fit | **MISMATCH (low/medium; not a boot blocker)** | Boot-to-title logic is viewport-independent: the probe ran at 1920×1080 and reached title; entry runs renderer+UI viewport at 1280×720. Output resolution/pixel parity belongs to P01-D/E/P20. Consider setting 1920×1080 in entry to match original default, verify with console capture |
| M6 | Movie layout duplication | Original pak stores each movie once | `/app0/movies/` 85 mp4 (118,386,369 B) **and** `/app0/assets/video/` duplicate 85 mp4 (118,386,369 B, 85 loose manifest entries) + 3 identical manifest copies | **MISMATCH (packaging size only, +118.4 MB)** | Harmless for boot; dedupe in packaging by dropping `assets/video` and its 85 loose manifest entries or documenting both as required |
| M7 | Manifest resolution with `--repo-root` override | n/a (PS4 always `/app0`) | `resolve_movies_manifest` checks hardcoded `/app0/movies/...` before `launch.repo_root/...` (`ps4_entry.cpp:178-183`) | **MISMATCH (low; host harness quirk)** | On PS4 `/app0` correct; if repo root is overridden in tests, stale `/app0/movies` manifest would win. Fix: evaluate `<repo_root>/movies/prepared_movies_manifest.json` before hardcoded `/app0` when repo_root differs |
| M8 | Boot flow scheduling | Original loads Boot map in UE loop, then UMG/MediaPlayer-driven boot flow across frames | Port runs full boot-to-title synchronously inside `engine.start()` (`run_boot_to_title`, 2482 deterministic steps, 0 presented frames until after title) | **MISMATCH (by design, low; requires console trace)** | Acceptable for deterministic recovery; P01-E owns first-frame timing. Console GNM/D04RenderSink presentation + real `/app0` mount not host-verifiable |
| M9 | Default language | Original `GetDefaultCulture` unresolved (`u5`) | Port default `language=en`/`system_language=en` via `--language` default (`ps4_entry.cpp:59,448-449`); all 15 languages present, logo variants map correctly | **UNPROVEN (low)** | No original evidence of PS4 system-language handling; confirm on console vs original first-run behavior |

### 6. Host verification outputs (exact)

Boot slice CLI (`dg_boot_slice_cli.exe`, host build `work\a37\build-p95-a900566a\bin`, source-compatible with candidate):

```powershell
& C:\dgps4-a37\work\a37\build-p95-a900566a\bin\dg_boot_slice_cli.exe `
  --repo-root C:\dgps4-a37\work\p93_a37\extract_a37\uroot `
  --output-dir C:\dgps4-a37\work\a37\par01_probe\bootslice_canon --fresh `
  --skip-splash --system-language en `
  --emit-golden C:\dgps4-a37\work\a37\par01_probe\bootslice_canon\golden_emit.txt
```

Output: `ok=true reached_title=true final_phase=title entered_states=boot_checks,loading,boot_notice,boot_logo,language_select,title ticks=2482 trace_lines=35 trace_hash=f476557f2ade1144 assets_loaded=12/12 active_language=en ui_language=en logo_uri=Movie/Logo/T_PRERENDER_OP_EN.mp4 logo_played=true save_mode=persistence save_writes=2 error_code= error=`.
Output files: `trace.txt` 1,323 B sha256 `1e64558cd25f5af6f90db85abdf7d3ffce87bbeb86bb0389eb79fe8e33e70ffb`; `golden.txt` 11,761 B sha256 `1f09f5741bde71fd57808d56f97a117dde9b5980a3602e9b94fb7f364c3467de`; `golden_emit.txt` byte-identical to `golden.txt`; summary `golden_format=boot-slice-golden-v1`, `golden_entry_count=319`. These are bit-identical to the earlier canonical p93 run (`work\p93_a37\bootslice_a37`: trace sha `1e64558c…`, golden sha `1f09f574…`), so the result is deterministic and not tied to the work directory.

Host `RuntimeEngine` probe (host-only source `work\a37\par01_probe\engine_input_probe.cpp`, compiled with `g++ -std=c++20 -O2` against candidate headers and `build-p95-a900566a\lib\libdg_*.a`, link flags captured from `build.ninja`; `engine_input_probe.exe`):

```powershell
.\engine_input_probe.exe C:\dgps4-a37\work\p93_a37\extract_a37\uroot `
  C:\dgps4-a37\work\p93_a37\extract_a37\uroot\assets `
  C:\dgps4-a37\work\a37\par01_probe\save_canon `
  C:\dgps4-a37\work\p93_a37\extract_a37\uroot\movies\prepared_movies_manifest.json
```

Probe config mirrors `ps4_entry.cpp` (`allow_missing_assets=false`, `write_boot_outputs=false`, `replay_boot_flow=false`, `language=en`/`system_language=en`, all modules enabled, no explicit overlay callback → engine host `SoftwareQuadSink` fallback); `skip_splash=true` equals the effective `ps4_entry` default (`RuntimeEngineConfig::skip_splash=true`). The only deliberate probe deviation is viewport 1920×1080 instead of the entry's current 1280×720 default (see M5). Output (exit 0):

```text
initialize=true error=
assets_mounted=true asset_entries=2681
font_atlas_loaded=true texture_library_open=true overlay_real_assets=true
ui_loaded=true ui_screens=18 ui_scenarios=28 ui_rules=72 ui_scenario=boot
story_loaded=true story_scripts=126
audio_manifest_loaded=true audio_cues=100
video_manifest_loaded=true video_movies=85
persistence_ready=true save_root=C:/dgps4-a37/work/a37/par01_probe/save_canon
input_ready=true
start=true error=
ui_scenario=title_default
boot_slice_ok=true boot_reached_title=true boot_phase=title boot_ticks=2482 boot_language=en boot_logo_uri=Movie/Logo/T_PRERENDER_OP_EN.mp4 boot_error=phase=title
tick0=true tick1=true tick2=true
frames=3 overlay_callback_frames=3 overlay_rendered_frames=3 overlay_draw_calls=393
last_error= notes=0
after_shutdown shutdown=true initialized=false
```

Negative control A (empty root, exit 1):

```powershell
.\engine_input_probe.exe C:\dgps4-a37\work\a37\par01_probe\empty_root `
  C:\dgps4-a37\work\a37\par01_probe\empty_root\assets `
  C:\dgps4-a37\work\a37\par01_probe\save_neg `
  C:\dgps4-a37\work\p93_a37\extract_a37\uroot\movies\prepared_movies_manifest.json
# initialize=false error=asset registry mount failed: manifest '...\empty_root\assets/manifest.json': cannot open '...\empty_root\assets/manifest.json'
# assets_mounted=false ... persistence_ready=false ... exit=1
```

Negative control B (junction tree `work\a37\par01_probe\uroot_nopin` identical to `uroot` except `analysis/gameplay/blueprint_probe.json` omitted; `assets`, `data`, `movies`, `analysis/{fonts,ui,video}`, `analysis/gameplay/extracted` are junctions to canonical; `story_bundle.json` copied; exit 1):

```text
initialize=true error=
assets_mounted=true asset_entries=2681 font_atlas_loaded=true texture_library_open=true overlay_real_assets=true
ui_loaded=true ... story_loaded=true ... audio_manifest_loaded=true ... video_manifest_loaded=true ... input_ready=true
start=false error=boot slice failed: AssetMissing: missing asset: Boot.umap: AssetMissing: missing asset: Boot.umap
boot_phase=error boot_ticks=1 boot_error=AssetMissing: missing asset: Boot.umap: AssetMissing: missing asset: Boot.umap
last_error=boot slice failed: AssetMissing: missing asset: Boot.umap: AssetMissing: missing asset: Boot.umap
exit=1
```

This reproduces the interim package crash signature (`AssetMissing Boot.umap`) from a missing `analysis/gameplay/blueprint_probe.json` alone and confirms canonical `c1d9a22a` is fail-closed with the pins present.

Provenance commands run: `git rev-parse HEAD origin/agent-2/p95 origin/main 5ad3c14a a900566a` (`2c594d42`, `2c594d42`, `eb38eb2d`, `5ad3c14a`, `a900566a`); `git diff --stat 5ad3c14a 2c594d42 -- <src dirs>` (empty); `git diff --stat a900566a 2c594d42 -- <entry/boot dirs>` (empty); `git grep -n "parse_boot_switches" -- .` (only definition, declaration, unit test, docs; no production caller); `.\build-p95-a900566a\bin\dg_ps4_runtime_engine_tests.exe` → `dg_ps4_runtime_engine_tests: PASS`.

## Changes

Report-only helper slice; no repository source code changed. Added `reports/helpers/par01-agent-37.md` on branch `agent-37/help-par01` (from `origin/main` `eb38eb2d`). Host-only probe sources/outputs and analysis scripts live outside the repo under `work\a37\par01_probe\`, `C:\Users\RDP\AppData\Local\Temp\opencode\a37_{verify_bundle.py,scan_elf.py,elf_tokens.py,key_hashes.txt,verify_bundle_out.txt,elf_tokens_out.txt,orig_ev2_out.txt}` and `work\p93_a37\extract_a37\uroot` (canonical artifact, not committed). No original game binaries/media were committed.

## Verification

- `python tools\verify_boot_evidence.py --original C:\dgps4-cache\original` → PASS 366/366, exit 0 (all recorded binary offsets/hashes verified against original artifacts).
- `python a37_verify_bundle.py` on canonical `uroot` → packs 10/10 exact SHA/size; manifest entries 2681 (2596 pack + 85 loose) with 0 missing/unknown; atlas 47/47 exact SHA/size; movies 85/85 exact output SHA/size; UI texture index unresolved 0; boot config/languages/required_assets verified.
- `dg_boot_slice_cli.exe` on canonical `uroot` → `ok=true reached_title=true ticks=2482 trace_hash=f476557f2ade1144 assets_loaded=12/12`, `trace.txt` sha `1e64558c…`, `golden.txt` sha `1f09f574…`, identical to prior p93 run.
- `engine_input_probe.exe` (Real `RuntimeEngine`, `allow_missing_assets=false`) on canonical `uroot` → `initialize=true`, `start=true`, `boot_slice_ok=true boot_reached_title=true boot_ticks=2482`, 3 ticks OK, `overlay_rendered_frames=3 overlay_draw_calls=393`, `last_error=""`, `notes=0`, clean shutdown (exit 0). Empty-root negative control fails initialize (exit 1); missing `blueprint_probe.json` negative control fails start with `AssetMissing: missing asset: Boot.umap` (exit 1).
- Source inspection of `ps4_entry.cpp`, `runtime_engine.cpp/h`, `ps4_runtime_ports.h/cpp`, `boot_sequence.cpp`, `core/cli.cpp`, `bootslice/boot_slice.cpp`, `persistence/src/paths.cpp`, `platform/paths_ps4.cpp` (candidate `2c594d42`) with line references in Findings.
- **Not verified / PENDING:** real PS4 console boot (GNM D04RenderSink path, `/app0` PFS mount, `/data` write, VideoOut display, controller input, actual movie playback on hardware); original first-run behavior xrefs beyond recovered strings/pseudocode; exact original save-slot filenames/keys; original `GetDefaultCulture` behavior. Truthful status stays BLOCKED at console/hardware level per p95 (0/12 console gates PASS).

## Handoff / Next steps

- Owner `agent-3`: P01-A canonical input completeness + host `RuntimeEngine` closure is covered; row verdict **PASS (inputs/wiring on host) / MISMATCH M3, M4, M5, M6, M7, M8 / UNPROVEN M9 / BLOCKED console**. Overlap note: a10 and a5 also posted P01-A slices (original-side boot requirements, launch args/RuntimeEngine); a36 posted P01-D launch-arg/env/config parity and a49 P01-D dynamic RuntimeEngine trace, so M3/M5/M7 here are independent corroboration for them.
- Suggested fixes (not applied; source + packaging): (1) make `parse_launch_options` swallow/route the known UE/project switches (`-NoSplash`, `-NoEOS`, `-ReplayBootFlow`, `-nullrhi`, `-SkipStartupPaksWildCard=*`, `-language=*`, `-log`, `-fullscreen`, `-d3d*`, `-dx*`) instead of exiting 2 via `parse_cli`, or explicitly accept port double-dash equivalents for boot switches and wire `skip_splash`/`replay_boot_flow`; (2) evaluate `<repo_root>/movies/prepared_movies_manifest.json` before hardcoded `/app0/...` when `--repo-root` is overridden; (3) align entry render/viewport default to 1920×1080 (or record the intentional 1280×720 choice) for pixel parity; (4) document/dedupe the 85 duplicated `assets/video` mp4 files (+118.4 MB) if packaging size matters.
- Next probes for P01-D/E owners: trace first real frame through `D04RenderSink`/GNM on console (currently host only proves `SoftwareQuadSink` 393 draw calls over real assets); capture PS4 boot timing/state vs original UE trace; confirm original `GetDefaultCulture`/save-slot keys from original exe or runtime capture (`u4`/`u5`).
