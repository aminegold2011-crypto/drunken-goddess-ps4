# par01 — agent-5 helper: RuntimeEngine data-input binding/closure audit + original-side boot/entry input contract

## Summary

Helper slice **P01-A / agent-5** of `par01` (Original-vs-port parity: boot, entry, crash & runtime wiring):
static, programmatic audit of (1) every data input the p95 candidate `RuntimeEngine` / PS4 entry /
boot slice / UI / localization / audio / video stack opens under `/app0`, checked against the canonical
`c1d9a22a…` PS4 PKG staging inventory (`work/p93-candidate/reports/evidence/p93/release_metadata/package-report.json`),
and (2) an independent scan of the extracted original Windows UE5.8 build (`C:\dgps4-cache\original`)
to pin the original boot/entry input contract (files, pak/IoStore entries, exe strings, save/boot-flow flags).

**Verdicts**

| Area | Verdict | Basis |
|---|---|---|
| RuntimeEngine `/app0` input closure in canonical staging | **PASS** | 364 expected reads (359 unique paths), **0 missing**; 10/10 packs + 85/85 loose match `bundle_lock`; font atlas 47/47 pages match manifest hashes; 91/91 texture-index entries match the `bundle_v2` manifest; 101/101 layout outputs staged |
| Staging manifest provenance | **PASS (note)** | staged `assets/manifest.json` = repo `analysis/bundle_v2/manifest.json` (`e74af7a2…`, 2,681 entries); `ui_texture_index.json` records a historical source manifest sha (`03cb6a21…`) but binds 91/91 to the current manifest |
| Original boot/entry contract anchors (PE, pak index, exe strings, IoStore symbols) | **PASS (independent reproduction)** | see Findings A / `original_contract_scan.json` |
| Boot-flow persistence / subsequent-run skip (M1) | **MISMATCH** | PS4 `run_boot_to_title` forces in-memory boot save (`use_persistence_save=false`, `write_boot_outputs=false`); original persists `HasPlayedBootFlow` / saved language in `BCS_SystemSaveGame` (`SaveGames/%s.sav`) |
| Boot logo movie decode/present (M2) | **MISMATCH / gap** | `ConvertedBootMediaPlayer` only validates video metadata and advances a timer; no MP4 is opened/decoded on the boot-to-title path |
| Movie payload identity / stale tracked manifest (M3) | **MISMATCH (known policy)** | staged movies manifest is uniform720 `370f53cf…`; tracked repo manifest `1df0c144…` is stale; 19/85 staged payloads differ from it, incl. `T_PRERENDER_OP_EN/JP/SC` + `T_PRERENDER_TITLE` (720p transcodes) |
| Staging duplication / unreferenced extras (M4) | **WARN** | 86 duplicate-content groups waste 118,970,403 B (85 duplicated movies 118,386,369 B + 3 manifest copies); 64 staged files (14,865,501 B) are outside the RuntimeEngine filesystem-read closure |
| Original save format/path compatibility (M6) | **MISMATCH (documented)** | port persistence uses DGRS binary saves under `/data/DrunkenGoddessReflux/save/…`; original uses UE SaveGame `SaveGames/%s.sav` |
| On-console PS4 runtime behavior | **BLOCKED / PENDING** | no physical PS4 here; canonical 2.78 GB PKG not downloaded locally (artifact facts rely on committed `package-report.json` + build-info pins) |

## Findings

### A. Original-side boot/entry input contract (independently scanned from `C:\dgps4-cache\original`)

All facts below come from my own run of `scan_original_contract.py` (read-only, hashes/offsets only; no
original payloads copied). Loose original cache: **108 files, 1,195,382,739 B**
(`Engine/` 88, `PUKEY_GODDESS_SHOT_TRICK/` 18, launcher exe 1, `.dgps4-core-ready-v1` marker 1).

| Contract item | Original evidence (independent scan) | Port `/app0` counterpart | Status |
|---|---|---|---|
| Windows launcher stub | `PUKEY_GODDESS_SHOT_TRICK.exe` 736,048 B sha256 `dfbaba08…`; PE32+ x64, 6 sections, entry RVA `0x2848`, imagebase `0x140000000`, 6 import DLLs / 90 functions, timestamp `0xb97608d`; wide target path `…\Binaries\Win64\…-Win64-Shipping.exe` 1× @ file `0xaeb54`; `CreateProcessW` seen | PS4 has no launcher: `/app0/eboot.bin` 6,904,240 B `38ff5b9e…` wraps ELF 8,561,560 B `a1b86d9f…` | Platform difference (expected) |
| Shipping exe | `…-Win64-Shipping.exe` 151,393,064 B sha256 `9c657b78…`; PE32+ x64, 8 sections, entry RVA `0x67cb628`, imagebase `0x140000000`, 41 import DLLs / 963 funcs, timestamp `0x8ed99cff`, export dir 94 names | PS4 ELF/eboot (above) | Host-only reference; not shipped to PS4 |
| Entry switches | `-NoEOS` UTF-16LE 1× @ `0x7554ae0`; `-language` ASCII 2× @ `0x807b52e`; `-NOSPLASH` 0 literal hits (committed boot_sequence evidence lists it) | `boot_config.json` `switches` (offline default true, replay false, skip_splash false); PS4 boot slice forces `offline=true` (boot_slice.cpp:2037) | Offline default matches `-NoEOS` intent |
| Boot-flow state symbols in Shipping exe | `HasPlayedBootFlow` @ `0x784a058`, `ShouldPlayBootFlow` @ `0x784a480`, `SkipBootFlow` @ `0x7868fd0`, `NeedsFirstLanguageSelect` @ `0x79290d0`; `LogoMovieEN/JP/SC` @ `0x784b630/620/678`; `SaveGames/` UTF-16LE 2× @ `0x705ecb8`; `BCS_BootFlowSubsystem` UTF-16LE 2× @ `0x784a6fa`; `BCS_BootNoticeWidget` 2× @ `0x784b7da`; `BCS_LanguageSelectWidget` 2× @ `0x78eeaa2`; `BCS_AsyncAction_FirstLanguageSelect` @ `0x784f340`; `BCS_SystemSaveGame` 2× @ `0x792691a` | `data/config/boot_config.json` records the same contract names as unresolved projection fields; boot slice implements notice → logo → language select → title | Contract recorded; persistence gap see M1/M2 |
| Blueprint bytecode symbols in `global.ucas` (3,485,872 B sha `40c9c3bb…`) | `BCS_BootFlowSubsystem` 2× @ `0x8ac72`, `BCS_BootNoticeWidget` @ `0x8acaa`, `BCS_AsyncAction_FirstLanguageSelect` @ `0x8a78f`, `BCS_LanguageSelectWidget` @ `0x8f69c`, `BCS_UserSettingsSubsystem` @ `0x92ba5`, `BCS_SystemSaveGame` @ `0x9292c`, `BCS_GameUserSettings` @ `0x8ea8f`, `HasPlayedBootFlow` @ `0x8ac87`, `ShouldPlayBootFlow` @ `0x8ac98`, `NeedsFirstLanguageSelect` @ `0x92c72`, `SaveCurrentLanguageIfNotSaved` @ `0x92cd1`, `DeleteSavedLanguage` @ `0x92c04` | No PS4-side reading of any UE `.sav`; boot flow reimplemented in C++ (`boot_sequence.cpp`, `boot_slice.cpp`) | Confirms first-run/save-flag semantics are real original logic; port must wire its own state |
| Main pak directory index (`…-Windows.pak`, 592,471,391 B sha `5ce71aed…`) | Full v12 index parsed: footer magic `0x5a6f12e1`, primary index 592,148,378 / 76,402 B, path-hash 592,224,780 / 135,227 B, full dir index 592,360,007 / 111,163 B (consumed 111,163/111,163); **364 dirs, 4,633 files**; 85 `Content/Bacchus/Movie/**` entries incl. `Movie/Logo/T_PRERENDER_OP_EN/JP/SC.mp4` and `Movie/Event/T_PRERENDER_TITLE.mp4`; 6 project `Config/Default*.ini` entries (`DefaultEngine/Game/GameplayTags/Input/Scalability/UINavSettings.ini`) live inside the pak | `analysis/video/prepared_movies_manifest.json` stages 85 movie slots `movie_00..84.mp4`; boot config keeps logical URIs `Movie/Logo/T_PRERENDER_OP_{EN,JP,SC}.mp4` | Logical URIs preserved; payload identity differs see M3 |
| Main IoStore `.utoc` (849,459 B sha `6a4290fe…`) | Boot/Bacchus names present: `Boot.umap` @ `0x9b88c`, `BP_GameMode_Boot` @ `0x8c00a`, `BP_PlayerController_Boot` @ `0x92124`, `WB_Boot` @ `0xa4cf4`, `WB_LanguageSelect` @ `0x8c199`, `WB_Title`/`WB_Title_Logo` @ `0x8d5e8`, `WB_Setting` 8× (first `0x8167b`), `CS_Title_NewGame/Continue/Settings/Exit` @ `0x910bd/0xab53f/0x82fa0/0xa2721`, `MP_Logo` 3× @ `0x85eb8`, `T_PRERENDER_OP_EN` @ `0x921c3`, `T_PRERENDER_TITLE` @ `0x9d8e4`, `DA_ComicMovie_Title` @ `0x92d87` | Staged `analysis/gameplay/blueprint_probe.json` (`f65d1295…`, 119,926 B), `title.json` (`f393fbe3…`, 8,457 B), 6 converted layouts (`WB_Boot`, `WB_LanguageSelect`, `WB_Title`, `WB_Title_Logo`, `WB_Setting` + index); all present | PASS (static input presence) |
| Main `.ucas` (390,163,568 B sha `03a5b87e…`) | Marker strings also appear inside container data (`T_PRERENDER_TITLE` 4×, `T_PRERENDER_OP_EN` 3×, `DA_ComicMovie_Title` 2×, `CS_Title_NewGame` 2×, `MP_Logo` 6×, etc.) | Video metadata in `video_inventory.json` (`a706f8b9…`) + boot config | Recorded |
| Engine configs / app id | `Engine/Config/StagedBuild_PUKEY_GODDESS_SHOT_TRICK.ini` = 3 B UTF-8 BOM only (`efbbbf`, sha `f1945cd6…`); `steam_appid.txt` = `4150720\n` (8 B, sha `f609cbc5…`); 10 SteamInput VDFs (e.g. `ps4_controller.vdf` 7,989 B `5cf44683…`, `game_actions_4150720.vdf` 2,961 B `008b6a2e…`) | Staged `data/input/steaminput_manifest.json` (19,354 B, filesystem-only, not packed) and `data/config/input_map.json` (255,568 B, packed in `core` + staged loose); neither is opened by RuntimeEngine/ports on the static PS4 path | Input data present, not wired into RuntimeEngine |
| Cooked config / boot sequence contract (committed derivation, cross-checked against strings) | `DefaultEngine.ini` `GameDefaultMap=/Game/Bacchus/Maps/Boot.Boot`; `DefaultGame.ini` `bSkipMovies=False`, 15 `+CulturesToStage` (`en, ja, zh-Hans, zh-Hant, ko, ru, fr, de, es-ES, es-419, it, pt-BR, pl, tr, th`), `SaveGames/%s.sav`, `TitleMap=Boot.Boot`, `MainGameMap=LV_Sandbox_MainGame`; boot notice keys `SYS_ATTENTION_010/020`; 15-language select; logo variant by language (EN default / JP ja / SC zh-Hans) | Staged `data/config/boot_config.json` (`79292385…`, 43,321 B) 15 languages matching exactly, `notice_text` keys `SYS_ATTENTION_010/020`; staged `data/localization/localization.json` (`ce6fbc26…`, 1,489,004 B) contains those keys + `SYS_05BTN_LNG_000..140`; `data/localization/index.json` (`476c8019…`, 24,281 B) 15 language codes (uses `es` with alias for `es-ES`) | PASS for data; see M1/M2 for state persistence and media decode |

**First-run vs subsequent-run contract (original, confirmed symbol names + committed boot_sequence analysis):**
first run = notice (`BCS_BootNoticeWidget` / `SYS_ATTENTION_*`) + localized logo movie (`T_PRERENDER_OP_{EN,JP,SC}`)
+ first language select (`WB_LanguageSelect`, 15 languages, because `NeedsFirstLanguageSelect` is true) → language and
`HasPlayedBootFlow=true` saved to `BCS_SystemSaveGame` → `WB_Title`. Subsequent runs skip the one-time flow when
`HasPlayedBootFlow` is true and a language is saved (`SaveCurrentLanguageIfNotSaved` / `DeleteSavedLanguage` exist in
`global.ucas`). The notice text is guarded; exact save-slot filename is not confirmed beyond the `SaveGames/%s.sav`
pattern.

### B. Port RuntimeEngine `/app0` data-input closure vs canonical staging (`c1d9a22a…`)

Staging inventory (`package-report.json`): **423 files, 2,762,861,862 B**; kinds = `extra` 314, `loose` 85,
`pack` 10, `shader` 7, `toolchain-sample` 3, `app` 1, `manifest` 1, `icon` 1, `generated-sfo` 1; top dirs =
`analysis` 184, `assets` 104, `movies` 86, `data` 43, `sce_sys` 3, `sce_module` 2, `eboot.bin` 1.
Staging totals decompose exactly: assets 96 files/2,564,321,471 B + extras 321 files/191,388,946 B + eboot 6,904,240 B
+ 3 prx 208,480 B + icon 38,221 B + param.sfo 504 B = 423 files/2,762,861,862 B.

**Closure result: 364 expected reads → 364 present, 0 missing (359 unique paths).** Breakdown:
20 root reads + 5 boot layouts (subset of the 101 layout outputs, so 5 duplicates) + 3 manifest candidates +
7 GNM shaders + `assets/manifest.json` + 101 layout widget outputs + 47 font atlas pages + 10 packs +
85 loose asset videos + 85 `movies/movie_XX.mp4` runtime payloads = 364.

How the read map was derived (p95 head `2c594d42`; build source pin `5ad3c14a`):

- `src/ps4_app/ps4_entry.cpp:441-457` — PS4 `RuntimeEngineConfig`: `repo_root`, `asset_root` (`/app0/assets`),
  `save_root`, `movies_manifest_path`, `language` default `en`, `system_language = launch.language`,
  `write_boot_outputs=false`, `replay_boot_flow=false`, **`allow_missing_assets=false`** (fail-fast),
  `enable_*` from ports + boot_slice/UI/story/gameplay/overlay_render true.
- `ps4_entry.cpp:173-190` — movie manifest candidate order: `/app0/movies/prepared_movies_manifest.json`
  (staged, selected) → `/app0/assets/prepared_movies_manifest.json` (staged) → `/app0/prepared_movies_manifest.json`
  (absent, not needed) → `/app0/analysis/video/prepared_movies_manifest.json` (staged).
- `src/ps4_app/runtime_engine.cpp:302-321` assets mount (`manifest.json`, `verify_pack_sha256=true`, fail-fast);
  `324-340` persistence (`resolve_persistence_paths` + `ensure_directories`); `342-377` fonts
  (`analysis/fonts/font_atlas_manifest.json`, `data/ui/font_manifest.json`, pages dir `analysis/fonts/atlas`)
  and textures (`DgTextureLibrary::open(asset_root, analysis/ui/runtime/ui_texture_index.json)`);
  `379-417` UI (`WidgetCatalog::load_repo`, `analysis/ui/runtime/p18_flow_bindings.json`);
  `419-446` story (`analysis/gameplay/story_bundle.json`); `448-486` gameplay/profile import;
  `488-509` audio (`data/audio/audio_cue_manifest.json`); `511-531` video manifest; `534-537` input;
  `646-707` boot-to-title (`run_boot_slice` then UI `title_default` scenario).
- `src/bootslice/boot_slice.cpp` — constants `data/config/boot_config.json`, `analysis/gameplay/blueprint_probe.json`,
  `analysis/gameplay/extracted/event_scripts/title.json`, `analysis/video/video_inventory.json`;
  5 converted boot layouts (`analysis/ui/layouts/widgets/Bacchus/Art/UI/{Boot,Title,Logo,Setting}/…`);
  LocUi via `load_repo(repo_root)`; `ConvertedBootMediaPlayer` loads `video_inventory.json` + `boot_config.json`.
- `src/loc_ui/loc_ui_runtime.h:133-147` defaults — `data/localization/index.json`,
  `data/localization/localization.json`, `data/ui/font_manifest.json`, `data/ui/font_cmap_ranges.json`,
  `analysis/fonts/font_atlas_manifest.json`, optional `analysis/fonts/font_atlas_coverage.json`
  (verified when present — staged), optional `atlas_pages_dir` (empty default; RuntimeEngine separately
  opens pages dir for `FontAtlasRuntime`).
- `src/ui/runtime/ui_catalog.cpp:271-299,301-411` — required `analysis/ui/layouts/index.json`; warning-only
  `analysis/ui/widget_inventory.json`, `analysis/gameplay/extracted/text/DA_LocalizeTextData_{UI,System}.json`,
  `analysis/ui/layouts/screens.json`, `data/localization/localization.json`; widget layout JSONs on demand.
- `src/ui/flow/ui_flow_runtime.cpp` — `analysis/ui/inputs/p44/ui_nav_rules.json` derived from bindings path
  (optional fallback when absent; staged).
- `src/runtime/video_catalog.cpp:377-493` — `resolvePreparedMoviePath` joins `app0Root=/app0` +
  `output_relpath=movies/movie_XX.mp4`, rejects traversal, checks `fs::is_regular_file`; all 85 staged.
- `src/platform/ps4...` (`ps4_gnm_device.h:30`) — shaders from `/app0/assets/shaders` (7 `.sb` staged).

Key staged inputs (full 364-row table in `reports/evidence/par01/agent-5/input_closure.json`):

| Staged `/app0` path | Bytes | sha256 (16 hex) | Read by |
|---|---:|---|---|
| `assets/manifest.json` | 1,131,680 | `e74af7a2dbd5a71e` | `AssetRegistry::mount` |
| `data/localization/index.json` | 24,281 | `476c8019b6c2a829` | LocUi / boot slice |
| `data/localization/localization.json` | 1,489,004 | `ce6fbc26cec84b8e` | LocUi + WidgetCatalog |
| `data/ui/font_manifest.json` | 57,142 | `b5d3d6244db9f186` | FontAtlasRuntime + LocUi |
| `data/ui/font_cmap_ranges.json` | 249,590 | `696b0a15ea2269ff` | LocUi |
| `analysis/fonts/font_atlas_manifest.json` | 4,096,679 | `85f200d7a74f738e` | FontAtlasRuntime + LocUi |
| `analysis/fonts/font_atlas_coverage.json` | 51,827 | `be1c8e82bc13f62f` | LocUi optional cross-check (present) |
| `analysis/fonts/atlas/font_atlas_000..046.r8` | 49,283,072 total | manifest sha per page, 47/47 match | FontAtlasRuntime pages |
| `analysis/ui/runtime/ui_texture_index.json` | 56,881 | `4da351c239d851a8` | DgTextureLibrary |
| `analysis/ui/runtime/p18_flow_bindings.json` | 294,157 | `33400a83c4982088` | UiFlowRuntime |
| `analysis/ui/inputs/p44/ui_nav_rules.json` | 34,993 | `493e71edfe2f0023` | UiFlowRuntime nav |
| `analysis/ui/widget_inventory.json` | 1,085,431 | `737f664951681bd7` | WidgetCatalog (warning-only) |
| `analysis/ui/layouts/index.json` | 106,729 | `dc46786499a60363` | WidgetCatalog (required) |
| `analysis/ui/layouts/screens.json` | 102,621 | `22aa8b3531093d90` | WidgetCatalog (warning-only) |
| `analysis/ui/layouts/widgets/.../WB_Boot.json` | 38,330 | `52460b28317e60ef` | boot slice |
| `…/WB_LanguageSelect.json` | 12,439 | `e29e34ec6ef72df4` | boot slice |
| `…/WB_Title.json` | 218,373 | `1be7cd6585759885` | boot slice/title |
| `…/WB_Title_Logo.json` | 7,396 | `b2fb8aba7e763809` | title |
| `…/WB_Setting.json` | 81,331 | `569cd6d9cd49346c` | boot slice |
| `analysis/gameplay/extracted/text/DA_LocalizeTextData_UI.json` | 98,405 | `8597dcdc42094e83` | WidgetCatalog text (warning-only) |
| `…/DA_LocalizeTextData_System.json` | 22,549 | `b4c3582c4426274c` | WidgetCatalog text (warning-only) |
| `analysis/gameplay/story_bundle.json` | 3,475,630 | `07185bc0632f4bce` | Story library |
| `data/audio/audio_cue_manifest.json` | 125,487 | `2d0a4858e2355180` | CueController |
| `data/config/boot_config.json` | 43,321 | `79292385cd714a69` | boot slice |
| `analysis/gameplay/blueprint_probe.json` | 119,926 | `f65d1295f70028d7` | boot slice asset source |
| `analysis/gameplay/extracted/event_scripts/title.json` | 8,457 | `f393fbe3eca5bf17` | boot slice CS_Title_* |
| `analysis/video/video_inventory.json` | 491,557 | `a706f8b9012a70c7` | boot slice media metadata |
| `movies/prepared_movies_manifest.json` (+ 2 copies) | 292,017 | `370f53cf05afeefb` | VideoService manifest |
| `assets/shaders/*.sb` (7 stages) | 240–384 each | see closure JSON | GNM backend |
| `assets/packs/{core,data,fonts,ui,audio,audio_bgm,audio_se,audio_voice,textures,misc}.dgpack` | 952,163 … 1,064,824,576 | 10/10 match `bundle_lock.json` | AssetRegistry / texture/audio reads |
| `assets/video/movie_00..84.mp4` (loose) and `movies/movie_00..84.mp4` (runtime) | 118,386,369 each set | 85/85 match lock, 85/85 byte-identical between the two dirs | manifest loose entries / VideoService |

Cross-checks:

- **Bundle v2 integrity:** `bundle_lock.json` `build_id=game-bundle-v2`, `complete=true`; manifest
  `1,131,680 B / e74af7a2dbd5a71e31aa850bffa21bca8d87d45befd6f89010824fddc0754953` equals staged
  `assets/manifest.json` and equals repo `analysis/bundle_v2/manifest.json` at `5ad3c14a`, `d8d0a25f`,
  `2c594d42` (all identical). `packs 10/10` and `loose 85/85` bytes+sha match; manifest entries 2,681
  (2,596 packed + 85 loose; types texture 1,225 / audio 890 / data 375 / raw 89 / video 85 / font 17).
  `analysis/bundle/manifest.json` (game-bundle-v1, 1,111,625 B `2e4720f6…`) is a different older bundle
  and is not the staged one.
- **Font atlas:** manifest 47 pages; staged pages 47/47 match page bytes+sha256; total page bytes 49,283,072.
- **Layouts:** staged layout index sha equals p95 `analysis/ui/layouts/index.json`; 101 widget outputs all
  staged (staged layout JSON count = 103 = `index.json` + `screens.json` + 101 widgets), boot layouts present.
- **UI texture index binding:** `ui_texture_index.json` 91 entries; **91/91** match current `bundle_v2` manifest
  entries on `(pack, pack_path, sha256, raw_size)`; summary `entries 91, layout_textures 93, resolved 93,
  unresolved 0`. Its `sources.bundle_manifest.sha256` = `03cb6a21…` is a historical build-time manifest pin
  (provenance note only; no broken references today).
- **Loose `data/**` vs packed manifest:** 43 staged loose data files — 30 map to packed manifest entries with
  identical bytes+sha (5 `data/config/*`, 25 `data/gameplay/*`; 25 gameplay files are packed in `data`/`core`);
  13 are filesystem-only: `data/audio/audio_catalog.json`, `data/audio/audio_cue_manifest.json`,
  `data/config/boot_harness_scenarios.json`, `data/config/index.json`, `data/gameplay/index.json`,
  `data/input/steaminput_manifest.json`, `data/localization/index.json`, `data/localization/localization.json`,
  `data/text/localization_extract_subset.{compact,coverage,manifest}.json`, `data/ui/font_cmap_ranges.json`,
  `data/ui/font_manifest.json`. Of those, RuntimeEngine/boot slice read only `audio_cue_manifest.json`,
  `localization/{index,localization}.json`, `ui/font_{manifest,cmap_ranges}.json`; the rest are staged for
  host/other consumers (not opened by the PS4 RuntimeEngine source).
- **Repo drift of staged files (230 staged files under `analysis/`, `data/`, or 3 manifest paths):**
  vs build pin `5ad3c14a`: 179 match, 1 diff (`analysis/video/prepared_movies_manifest.json`), 50 absent
  (47 atlas pages + `assets/manifest.json` + `assets/prepared_movies_manifest.json` + `movies/prepared_movies_manifest.json`
  — delivered binaries generated from bundle_v2, not git-tracked). vs p95 head `2c594d42`: 154 match, 26 diff
  (25 `data/gameplay/*.json` + the video manifest) — those 25 gameplay files were refreshed after the build pin
  and the staged copies pin `5ad3c14a` as declared in build-info. vs p93 head `d8d0a25f`: 175 match, 1 diff,
  54 absent (the 50 above + 4 files not present on the p93 branch: `analysis/ui/inputs/p44/ui_nav_rules.json`,
  `analysis/ui/runtime/p18_flow_bindings.json`, `analysis/ui/runtime/ui_texture_index.json`,
  `data/config/boot_harness_scenarios.json`). No line-ending-only drift.
- **Duplicates / unreferenced:** 86 duplicate-content groups, wasted 118,970,403 B: 85 × (`movies/movie_XX.mp4`
  == `assets/video/movie_XX.mp4`, 118,386,369 B) + 3 copies of the prepared movies manifest (584,034 B wasted).
  Unreferenced-by-RuntimeEngine staged files: 64 files / 14,865,501 B = platform (eboot 6,904,240; 2 `sce_module`
  prx 105,616; `sce_sys` 3 files 141,586; subtotal 7,151,445 B) + 57 analysis/data files 7,714,056 B
  (20 analysis: 14 extra `DA_LocalizeTextData_*.json` tables + `index.json`, 4 font corpus/fragment/inventory
  files, `analysis/ui/layouts/README.md`; 37 data: `audio_catalog`, 6 config, 26 gameplay, 1 input, 3 text —
  details in JSON).
- **Packaging count note:** `build-info.txt` has `extra_file_list_count=313` (input TSV) while
  `package-report.json` has `staging.extra_asset_file_count=321` (= 314 `extra` + 7 `shader`, internally
  consistent with `extras` list and `files`). The 8-file delta between the TSV and delivered extras is not
  explained in the evidence; non-blocking but worth reconciling in the release gate.

### C. Original-vs-port mismatches / risks (actionable)

- **M1 — Boot-flow state persistence and subsequent-run skip (MISMATCH).** Original: `HasPlayedBootFlow` /
  `ShouldPlayBootFlow` / `NeedsFirstLanguageSelect` strings in Shipping exe + Blueprint bytecode symbols in
  `global.ucas`; `SaveGames/` path literal in exe; committed boot config records `SaveGames/%s.sav` and
  `BCS_SystemSaveGame`. Port: `RuntimeEngine::run_boot_to_title` sets `options.write_outputs = config.write_boot_outputs`
  (`false` at `ps4_entry.cpp:452`) and `options.use_persistence_save = false` (`runtime_engine.cpp:658`);
  `boot_slice.cpp:1916-1917` computes `want_persistence = write_outputs && use_persistence_save` → always
  `save_mode="memory"` (`MemoryBootSaveStore`). The PS4 packaged path therefore never reads the system save to
  decide `ShouldPlayBootFlow` / language, and never writes `HasPlayedBootFlow=true`; every launch repeats
  notice/logo/language-select. Meanwhile DGRS persistence writes `/data/DrunkenGoddessReflux/save/{profile,system,challenge}.sav`
  (`src/persistence/src/paths.cpp:23-31`; `ps4_runtime_ports.cpp:39` app name; `paths_ps4.cpp` home `/data`,
  temp `/temp0`), not the original UE SaveGame format. Clean first boot still runs; second-run boot contract
  is not met until boot state persistence is wired (or explicitly accepted as a gap).
- **M2 — Boot logo movie is metadata/timer-only in the RuntimeEngine boot path (MISMATCH/gap).** Original:
  `Movie/Logo/T_PRERENDER_OP_{EN,JP,SC}.mp4` are real pak entries (dir index entries 75640/75652/75664),
  UTOC marker `T_PRERENDER_OP_EN`, exe `LogoMovieEN/JP/SC` strings, `MP_Logo` 3× UTOC / 6× UCAS. Port:
  `ConvertedBootMediaPlayer` (`boot_slice.cpp:1051-1366`) validates `video_inventory.json` + `boot_config.json`
  metadata for the 3 logos and simulates playback by accumulating `dt` until duration; `play()` (line 1295)
  never opens a file. `RuntimeEngine` loads the prepared movie manifest into `VideoService` and only calls
  `video_service->update(dt)` (`runtime_engine.cpp:280`); there is no `VideoService::play` call on the
  boot-to-title path. Staged payloads for the logos do exist (`/app0/movies/movie_68..70.mp4` + `/app0/assets/video/`),
  so wiring the boot phase to real video presentation is a runtime-wiring task, not a missing-asset failure.
- **M3 — Movie payload identity and stale tracked manifest (MISMATCH, known uniform720 policy).** The tracked
  repo `analysis/video/prepared_movies_manifest.json` (165,744 B sha `1df0c144…`, policy old: copy 18 /
  remux_faststart 1 / transcode 66, output sum 376,766,973 B) is stale vs staging: 3 staged copies are the
  regenerated uniform720 manifest (`370f53cf…`, 292,017 B, 85/85 transcode 1280×720 High@L4.0, output bytes
  118,386,369 matching bundle_v2 loose bytes; agent12 regeneration evidence
  `reports/evidence/p93/agent12/uniform720_manifest_regeneration.json` records 85/85 payload sha match and
  `pack_digest a670e088…`). Staged `movies/movie_XX.mp4` matches the tracked manifest for 66/85; the 19
  mismatches are exactly the old `copy` (18) + `remux_faststart` (1) entries, including `movie_07`
  (`T_PRERENDER_TITLE`), `movie_68/69/70` (`T_PRERENDER_OP_EN/JP/SC`), `movie_83/84` (crime/punishment) and
  the other event/prender copies. Effect: boot/title movies are 720p re-encodes rather than byte-identical
  original MP4s; runtime uses the staged manifest so closure is consistent, but repo-tracked manifest and
  staged manifest diverge and should be reconciled (refresh tracked manifest or pin/declare the uniform720
  manifest in repo).
- **M4 — Staging duplication / extra count mismatch (WARN).** 118.97 MB of duplicate payloads
  (85 duplicated movie copies + 3 manifest copies) and 64 staged files outside the RuntimeEngine filesystem
  closure; `extra_file_list_count=313` vs delivered 321 extras. Not runtime-breaking under the 2.5 GiB bundle
  budget (bundle total 2,563,189,791 B ≤ 2,684,354,560 B, headroom 121,164,769 B), but a release-cleanliness
  issue; removing `assets/video/` duplicates would shrink the PKG by ~118 MB if nothing reads them
  (`AssetRegistry` loose entries `video/movie_XX.mp4` resolve under `asset_root=/app0/assets`, so the
  `assets/video/` copies are the ones the manifest uses; the `movies/` copies are the ones `VideoService`
  resolves under `/app0/movies/` — both are currently used by different consumers, so removal needs care).
- **M5 — Manifest provenance pin drift (PASS with note).** `ui_texture_index.json` records source manifest
  `03cb6a21…` while the staged manifest and repo bundle_v2 manifest are `e74af7a2…`; all 91 index entries still
  match current manifest entries byte-for-byte. No action required unless provenance strictness is enforced.
- **M6 — Original save compatibility (MISMATCH, documented).** No reader/writer for original
  `SaveGames/%s.sav` (`UBCS_SystemSaveGame` / `SaveDataVersion`, `CultureName` confirmed reflected fields;
  slot filename list empty in committed boot config). Port saves are DGRS binary under
  `/data/DrunkenGoddessReflux/save/`; cross-version save migration is not implemented (fresh console install
  starts clean, so not a first-boot failure; combined with M1 it means boot flags/language are session-local).
- **Not re-checked here (owned by peers):** launch-arg/environment/cooked-config path resolution (a36),
  original exe entry/xref dynamic trace (a32/a49), full `/app0` inventory diff and original boot requirements
  (a10), port launch-args/wiring summary (a37). This report is the data-input closure + original input
  contract slice only.

## Changes

Branch `agent-5/help-par01` (no source changes; evidence + report only):

- `reports/evidence/par01/agent-5/audit_input_closure.py` — reproducible static closure auditor
  (`--package-report`, `--bundle-v2`, `--p95-worktree`, `--p93-worktree`, `--out`).
- `reports/evidence/par01/agent-5/input_closure.json` — full audit output (423 staged records, 364 closure rows,
  230 repo-drift rows, duplicates, unreferenced list, manifest/lock/texture-index/video cross-checks).
- `reports/evidence/par01/agent-5/scan_original_contract.py` — original-side contract scanner (PE headers,
  marker scans, full pak v12 directory index parse, IoStore marker scans; hashes/offsets only).
- `reports/evidence/par01/agent-5/original_contract_scan.json` — scan output (108 loose file inventory,
  key hashes, PE details, marker counts/offsets, 4,633 pak entries parsed, 364 dirs).
- `reports/helpers/par01-agent-5.md` — this report.

## Verification

Commands run (from `C:\dgps4-a5`, Python 3.12.10, `PYTHONIOENCODING=utf-8`):

```powershell
python repo\reports\evidence\par01\agent-5\audit_input_closure.py `
  --package-report work\p93-candidate\reports\evidence\p93\release_metadata\package-report.json `
  --bundle-v2 work\p93-candidate\analysis\bundle_v2 `
  --p95-worktree work\p95-candidate --p93-worktree work\p93-candidate `
  --out repo\reports\evidence\par01\agent-5\input_closure.json

python repo\reports\evidence\par01\agent-5\scan_original_contract.py `
  --original-root C:\dgps4-cache\original `
  --out repo\reports\evidence\par01\agent-5\original_contract_scan.json
```

Observed output (closure audit):

```text
staged files: 423 kinds: {'app': 1, 'toolchain-sample': 3, 'icon': 1, 'manifest': 1, 'pack': 10, 'loose': 85, 'shader': 7, 'extra': 314, 'generated-sfo': 1}
bundle_v2 manifest match: True packs: 10 / 10 loose: 85 / 85
runtime closure expected: 364 present: 364 missing: 0 unique paths: 359
unreferenced staged: 64 files 14865501 bytes
font atlas pages match: 47 / 47 manifest_match: True
layout index match: True widget_outputs: 101 staged_layout_jsons: 103
duplicate content groups: 86 wasted bytes: 118970403
repo staged files: 230 drift counts: {'build_source:absent': 50, 'p95_head:absent': 50, 'p93_head:absent': 54, 'main_ref:absent': 54, 'build_source:diff': 1, 'p95_head:diff': 26, 'p93_head:diff': 1, 'main_ref:diff': 1}
data loose mapped: 30 sha match: 30 filesystem_only: 13
ui_texture_index entries matched in bundle_v2 manifest: 91 / 91
staged movies vs tracked prepared manifest: match 66 mismatch 19 actions {'copy': 18, 'remux_faststart': 1} staged manifest sha 370f53cf05afeefb
```

Observed output (original contract scan):

```text
loose files: 108 bytes: 1195382739
launcher: 0x8664 entry 0x2848 import dlls: 6
shipping: 0x8664 entry 0x67cb628 import dlls: 41 funcs: 963
pak dir parse ok: True dirs: 364 files: 4633 interesting: 23 movie entries: 85
```

Additional read-only checks (inline Python/Select-String, outputs quoted in Findings):
language codes (`data/localization/index.json` 15, `boot_config.json` 15, identical after `es`/`es-ES` alias);
presence of `SYS_ATTENTION_010/020`, `SYS_05BTN_LNG_000/140` in `localization.json`;
`boot_config.json` `logo_movies`, `engine_media_notes.runtime_decode_performed=false` (analysis note);
`analysis/bundle_v2/manifest.json` sha equal at `5ad3c14a`/`d8d0a25f`/`2c594d42`;
`build-info.txt` counts vs `package-report.json` staging counts; source line reads as cited (ps4_entry.cpp,
runtime_engine.cpp, boot_slice.cpp, ps4_runtime_ports.cpp, ui_catalog.cpp, loc_ui_runtime.h, video_catalog.cpp,
persistence paths.cpp, paths_ps4.cpp).

Limits / not run:
- No PS4 console and no local copy of the canonical 2.78 GB PKG; closure was verified against the committed
  staged inventory (`package-report.json` sha/bytes per file) and repo bundle_v2 pins, not by re-hashing the
  PKG payload here. On-console boot/title/logo/save persistence is **PENDING/BLOCKED**.
- Host binaries/tests were not rebuilt or rerun by this helper; p95 owner evidence (boot slice host rc0,
  ticks=2482, trace hash `f476557f2ade1144`, 12/12 assets; negative control fails at tick 1 AssetMissing
  `8aa089cfd8f274bd`) is referenced, not re-verified in this slice.
- The original-side scan is static (PE/pak/IoStore marker evidence); UE Blueprint/bytecode semantics beyond
  symbol names rely on committed `analysis/gameplay/boot_sequence.json` (b15/a44) and are labelled inferred
  where applicable.

## Handoff / Next steps

- **Owner agent-3 / integrator:** record M1 (boot-flow persistence / subsequent-run skip) and M2 (logo movie
  metadata-only on boot-to-title path) as open parity gaps; they are runtime-wiring fixes, not missing staged
  inputs. M3 needs a release decision: refresh tracked `analysis/video/prepared_movies_manifest.json` or commit
  the uniform720 manifest/pin note; M4 duplicate removals must keep both `/app0/movies/` (VideoService) and
  `/app0/assets/video/` (AssetRegistry loose manifest) paths valid unless both consumers are updated.
- **a37 / a36:** wire or explicitly scope `use_persistence_save`/`write_boot_outputs` for boot-flow flags
  (`HasPlayedBootFlow`, saved language); check whether the interactive title flow replays prerender videos via
  the ports' `VideoService` (the boot slice alone does not).
- **a10:** combine this closure matrix with the `/app0` inventory diff; the 64 unreferenced staged files and
  the 313-vs-321 extra list discrepancy are candidate no-op/size findings.
- **a32 / a49:** original contract anchors for entry/xrefs/dynamic trace: entry RVA `0x67cb628`,
  `-NoEOS` @ `0x7554ae0`, `-language` @ `0x807b52e`, `HasPlayedBootFlow` @ `0x784a058`,
  `ShouldPlayBootFlow` @ `0x784a480`, `NeedsFirstLanguageSelect` @ `0x79290d0`, `SaveGames/` @ `0x705ecb8`,
  pak dir index and UTOC/global.ucas marker offsets are in `original_contract_scan.json`.
- **Next probe for M1/M2:** on a real PS4 (or a host run of the packaged-staging root), run two consecutive
  launches to observe whether the second launch skips notice/logo/language-select and whether any logo MP4
  frame presents; confirm the port's `/data/DrunkenGoddessReflux/save/system.sav` is written.
