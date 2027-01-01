# par01-agent-10 — P01-A: independent original boot/entry requirements vs canonical port `c1d9a22a`

## Summary

**Assignment:** par01 helper (P01-A), independent original-side boot/entry derivation from the raw Windows shipping build and cooked containers, compared with the canonical PS4 `/app0` inventory, launch handling and `RuntimeEngine`/boot-slice wiring. This deliberately does **not** use the repo's derived analysis JSON as the original source of truth.

**Pinned inputs**

| Item | Value |
|---|---|
| Canonical artifact | `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`, 2,784,952,320 B, SHA-256 `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755` |
| Build source commit | `5ad3c14af19980e608cbaf7f840f82773c52d967` (from `reproduce.sh` and p93 report) |
| Candidate branch pinned | `origin/agent-2/p95` @ `2c594d427ecd8ce812937b0572227aa940326d69` |
| Checked head | `a520f1f1` (no `src/`, `data/`, `analysis/`, `movies/` changes vs `2c594d42`; changes are reports/release metadata) |
| Built ELF | 8,561,560 B, SHA-256 `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7` |
| Shipped `eboot.bin` | 6,904,240 B, SHA-256 `38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70` |
| Candidate `/app0` extract | 422 files, 2,762,823,233 B (`D:\p01a_a10\uroot`) |

**Provenance of the `/app0` extract:** the raw canonical PKG is not on this RDP. The 422-file uroot was copied from agent-37's extraction of canonical `c1d9a22a`; I independently re-hashed its key pins and cross-checked `eboot.bin` (6,904,240 B), the build-info values and the package-report values. This is weaker than re-extracting the PKG from scratch and is stated as a limitation, not hidden.

**Verdicts**

| Verdict | Scope |
|---|---|
| **PASS** | Canonical `/app0` input completeness against original boot requirements: all 12 required original boot assets have converted data present; 15 original supported languages match; all 85 original `.pak` movie basenames match; 10/10 packs and 85/85 movies match their manifests; 7 `.sb` shaders are present and `render_ps4_gnm=ON`; required boot pins/config are present and hash-pinned. |
| **PASS (static/default wiring)** | Default no-arg PS4 entry uses `/app0`, `/app0/assets`, `en`, sets `enable_boot_slice=true`, `allow_missing_assets=false`, calls `run_boot_to_title`, requires the boot slice to reach title, and refuses a missing pin (fail-closed). Host positive/negative execution is peer-reproduced and labeled as such below. |
| **MISMATCH** | Launch-switch surface (`-NoEOS`/`NOSPLASH` and other original UE switches are rejected by the PS4 entry; declared aliases are not consumed by production wiring); save layout/class/boot persistence parity unproven; logo/video inputs are downscaled to 1280x720 and the final ELF has no H.264 decoder; tracked repo movie manifest is stale; 25 candidate provenance JSONs differ from the build source; 237 generated `/app0` app files are outside git and 321 staged extras are not reproducible from plain source; 118,386,369 B duplicate `/app0/assets/video` payload. |
| **BLOCKED** | No PS4 hardware run: install, entry, GNM presentation, video decode and first frame on console remain unverified. The canonical PKG was not re-extracted on this RDP. |

The artifact is complete and hash-consistent enough to boot the host boot-slice path, but it is **not** a faithful original-equivalent boot on every contract: startup command-line handling, save-system wiring, boot-logo media fidelity/decoding, and repo-to-artifact reproducibility still need fixes or explicit platform exceptions.

## Findings

### 1. Original-side raw inputs (independently read from `C:\dgps4-cache\original`)

Original inventory observed: 108 files, 1,195,382,739 B.

| Original file | Bytes | SHA-256 |
|---|---:|---|
| `PUKEY_GODDESS_SHOT_TRICK.exe` (launcher) | 736,048 | `dfbaba080d024d80800c4b28fb36b13369e474a72083ab16439cbe0223a7c41a` |
| `PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` | 151,393,064 | `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082` |
| `Content\Paks\PUKEY_GODDESS_SHOT_TRICK-Windows.pak` | 592,471,391 | `5ce71aed856d5d417ae661e52989a24842a5222c9a825f3c8b416287e12664bb` |
| `Content\Paks\PUKEY_GODDESS_SHOT_TRICK-Windows.ucas` | 390,163,568 | `03a5b87ed0fb7629b01eb1ec83505112cb2949485d56c89b75fd157a1b198d4b` |
| `Content\Paks\PUKEY_GODDESS_SHOT_TRICK-Windows.utoc` | 849,459 | `6a4290fe24af158daa1630ae76bb4a34b855ae01df088b4e911c7aec40ba89e0` |
| `Content\Paks\global.ucas` | 3,485,872 | `40c9c3bb050cf4eaf2c863e80603dae1b67347465b276fccf5de6bcacef17412` |
| `Content\Paks\global.utoc` | 842 | `df13f8e852adcf1deefc024e1507c7e576e9f81c246750a4428d9696ff2d6ada` |

Loose originals were extracted to the work area for excerpting only (not committed): `DefaultEngine.ini` 31,594 B `ac22925a...`, `DefaultGame.ini` 52,843 B `186f5735...`, `DefaultGameplayTags.ini` `bea22fc4...`, `DefaultInput.ini` `846ec092...`, `DefaultScalability.ini` `1dec35ea...`, `DefaultUINavSettings.ini` `caaceb01...`, and `PUKEY_GODDESS_SHOT_TRICK.uproject` 14,006 B `d86affad...`.

Container checks with the pinned tools:

- `repak.exe info` on the original `.pak`: version `V11` (`Fnv64BugFix`), not encrypted, `Oodle`, mount `../../../`, **4,633 file entries**, including **85 `.mp4`** files.
- `retoc.exe info` on the original `.utoc`: container `PUKEY_GODDESS_SHOT_TRICK-Windows`, `5970` chunks, `4201` packages, flags `Compressed | Indexed`, compression `[Oodle]`.
- `python tools\iostore\utoc_parser.py parse` on that `.utoc`: `utoc=849459 ucas=390163568 chunks=5970 blocks=24930`, `validation=OK`, all 20 checks PASS (`ExportBundleData` 4201, `BulkData` 1162, `ContainerHeader` 1, `ShaderCodeLibrary` 2, `ShaderCode` 604). The full validation output is recorded in `orig_container_summary.txt`; I did not accept the container or game config on trust from repo analysis JSON.

### 2. Original boot/entry requirements

**Launcher and shipping executable**

- Launcher entry RVA `0x2848` / file offset `0x1c48`, 6 sections. It embeds UTF-16 `Binaries\Win64` (`0xaeb86`), `PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` (`0xaeba4`), uses `CreateProcessW`/`GetModuleFileNameW`, and contains no boot switches. So the original launch chain starts another process; no special console/launch argument is required.
- Shipping executable entry RVA `0x67cb628` / file offset `0x67cac28`, 8 sections. Raw entry-stage labels present in `.rdata`/`.text` include `FEngineLoop::PreInitPreStartupScreen` (`0x7552b00`, xref `0x44679f3`), `FEngineLoop::Init` (`0x7553fe8`), `ProcessCommandLineOptions()` (`0x755448c`), `LaunchSetGameName` (`0x7552b70`), `LoadProjectFile` (`0x7552f07`), `FPlatformSplash::Show` (`0x75534b0`), matching the UE boot chain. `DefaultEngine.ini` and `DefaultGame.ini` config keys are present as ASCII (`GameDefaultMap` `0x6c14a10`, `TitleMap` `0x78a5288`, `GameInstanceClass` `0x6c149f8`, `ServerDefaultMap` `0x6c14a20`, `GlobalDefaultGameMode` `0x6c14a38`).
- **Zero occurrences** of `Boot.Boot`, `Boot.umap`, `/Game/Bacchus/Maps/Boot`, `BP_GameMode_Boot`, `BP_PlayerController_Boot`, `WB_Boot`, `WB_LanguageSelect`, `WB_Title`, `WB_Title_Logo`, `WB_Setting`, `CS_Title_NewGame`, `MP_Logo`, or the logo video names in the shipping exe (checked ASCII and UTF-16LE). Boot asset identity is therefore data/config-driven, not hard-coded in the executable; the port staging converted JSON/layouts is the correct mechanism, not copying asset-name strings from the exe.

**Config (`DefaultEngine.ini` / `DefaultGame.ini` / `.uproject`)**

- `DefaultEngine.ini` L2 `GameDefaultMap = /Game/Bacchus/Maps/Boot.Boot`; L3 `EditorStartupMap` same; L79 `GameUserSettingsClassName = /Script/Bacchus.BCS_GameUserSettings`; L268 `SaveGameSystemModule = MySaveModule`.
- `DefaultGame.ini` L5 ProjectID `75CA79D8415260606CCAB1A6919772E3`; L6 ProjectName `PUKEY GODDESS SHOT TRICK`; L10 ProjectVersion `1.0.2`; L295-296 `+MapsToCook` Boot and `LV_Sandbox_MainGame`; L526 `TitleMap=/Game/Bacchus/Maps/Boot.Boot`; L527 `MainGameMap=/Game/Bacchus/Maps/Sandbox/MainGame/LV_Sandbox_MainGame.LV_Sandbox_MainGame`; L533-547 the 15 `SupportedLanguages` (`en`, `ja`, `zh-Hans`, `zh-Hant`, `ko`, `ru`, `fr`, `de`, `es-ES`, `es-419`, `it`, `pt-BR`, `pl`, `tr`, `th`).
- `.uproject` L3 `EngineAssociation` = `5.8`. No `GameInstanceClass` override was found in the extracted inis; `GameInstanceClass` exists as an engine string in the exe.
- **Resolution evidence limit:** the extracted original inis contain no explicit default render resolution. `DefaultGame.ini:459` `VClipper` capture resolution `X=1920,Y=1080` is the only explicit 1920x1080 setting I confirmed; the original default window/render resolution is **unresolved**, so I do not claim original default 1920x1080.

**Boot package map from the original `.utoc`**

| Original package/asset | `.utoc` chunk bytes | Chunk ID | Converted canonical input observed |
|---|---:|---|---|
| `Boot.umap` | 12,347 | `c0961f9b9485d7ed00000001` | `analysis/gameplay/blueprint_probe.json`, `data/config/boot_config.json` |
| `Entry.umap` | 2,115 | `d31cf458faf4915200000001` | no direct `/app0` copy (it is the engine map `Engine/Content/Maps/Entry.umap`, not the game boot map, which is explicitly `Boot.Boot`; not scored as missing) |
| `BP_GameMode_Boot` | 1,535 | `96150d720414cbef00000001` | `analysis/gameplay/blueprint_probe.json`, `boot_config.json` |
| `BP_PlayerController_Boot` | 10,146 | `06fc7d0f1270825500000001` | `analysis/gameplay/blueprint_probe.json` |
| `WB_Boot` | 15,073 | `116d7ee2077e16e400000001` | `analysis/ui/layouts/widgets/Bacchus/Art/UI/Boot/WB_Boot.json` |
| `WB_LanguageSelect` | 3,709 | `2a0001789200e31c00000001` | `.../Boot/WB_LanguageSelect.json` |
| `WB_Title` | 84,060 | `2748a54ae0775c4600000001` | `.../Title/WB_Title.json` |
| `WB_Title_Logo` | 4,587 | `3ac9dbb58a01f21000000001` | `.../Logo/WB_Title_Logo.json` |
| `WB_Setting` | 18,261 | `eac79930053bf21d00000001` | `.../Setting/WB_Setting.json` |
| `CS_Title_NewGame` | 820 | `4ef59bec4a3fb16900000001` | `analysis/gameplay/extracted/event_scripts/title.json` |
| `CS_Title_Continue` | 2,339 | `24ebd342ff24e6f500000001` | `event_scripts/title.json` |
| `CS_Title_Settings` | 2,344 | `1dec97b3b618329700000001` | `event_scripts/title.json` |
| `CS_Title_Exit` | 2,667 | `d647bf7769a620a000000001` | `event_scripts/title.json` |
| `MP_Logo` | 314 | `da062d3d4db7fa7200000001` | no standalone `/app0` binary; UE MoviePlayer/media helper represented through converted media/audio metadata |
| `BP_TitleMediaSound` | 2,023 | `1a3ac046e6ff694b00000001` | no standalone `/app0` binary; title/logo media helper represented through converted media/audio metadata |

`Entry.umap` is present in the original container but is not in the original `GameDefaultMap`/`TitleMap` config and the port deliberately boots `Boot.Boot`; I record it as informational coverage, not a failure. The original utoc also contains 92 Movie packages and the pak contains 85 `.mp4` files; the full 12-asset boot mapping is in `reports/evidence/par01/agent10/boot_asset_map.json`.

**Save-system raw evidence**

- UTF-16LE strings: `SaveGames/` at `0x705ecb8`/`0x705ece4`, `%sSaveGames/%s.sav` at `0x705ece0`, `%s.sav` at `0x705ecf8` and `0x7e4c410`, `*.sav` at `0x705ecd0`, `DrunkenGoddessReflux` at `0x7e4c3e0`, `MySaveModule` at `0x7e4c468`.
- Xrefs: `SaveGames/` from `0x2c7ce66`; `%sSaveGames/%s.sav` from `0x2c7cfca`; `DrunkenGoddessReflux` from `0x61b10cc`; `%s.sav` from `0x61b1156`; `MySaveModule` from `0x113ae34`.
- Therefore the original uses native UE save-system behavior with `SaveGameSystemModule=MySaveModule` and path shapes `SaveGames/` and `%sSaveGames/%s.sav`; `DrunkenGoddessReflux` is exposed as a save-related UTF-16 string in the same cluster. Exact slot names/keys are not answered by the raw strings and remain unresolved.

**Launch switches and the `-language` correction**

- Confirmed raw UTF-16LE original strings: `NoEOS` at `0x7554ad0` and `0x7554ae4`, ` -NoEOS` at `0x7554ae0`, `NOSPLASH` at `0x69e8698`.
- Confirmed code xrefs (Capstone, `.text`):
  - `NOSPLASH` at `0x15cdd3d`: `lea rdx, [rip+0x541b754]` -> `call 0x12d38c0`, then `cmp al,1` / `je 0x15cdefd` (branch skips splash path). Path xref also at `0x446c698`/`0x446c6a8` for `NoEOS` (`call 0x12d38c0`, `test al,al`/`jne`, then `call 0x1278dd0` for ` -NoEOS`) and `0x59574ca` for `NoEOS`.
  - Other raw UE switches exist in the executable: `-nullrhi` UTF-16 `0x6965bf2`/`0x6a1507c`, `-log` 4 UTF-16 hits, `-fullscreen` `0x692d77e`, `-d3d11`, `-d3d12`, `-dx12`, `-vulkan`, `-SkipStartupPaksWildCard=`.
- **Correction to an earlier assumption / peer statement:** ASCII hits for `-language` at `0x807b52e` and `0x807b5cf` are substrings of HTTP header strings `accept-language` (`0x807b528`) and `content-language` (`0x807b5c8`), not command-line switches. There are zero `-language=`/`-language ` ASCII or UTF-16 hits, zero `-culture`, zero `language=`, zero `culture=`, and the only `-locale` hit is CRT DLL-name context (`api-ms-win-crt-locale-l1-1-0.dll`). Do not claim `-language=...` is a recovered original launch switch.
- Likewise, search of the raw exe for `ReplayBootFlow`, `replay-boot-flow`, `replaybootflow`, `nosplash`, `no-splash`, `skip-splash`, `noeos`, `no-eos` returned **zero** ASCII and UTF-16 hits. The canonical `boot_config.switches` aliases for `replay_boot_flow` and lower-case `nosplash`/`noeos` are therefore a port-side projection/config surface, not raw strings recovered from the original exe. Only `NoEOS`/` -NoEOS`/`NOSPLASH` are directly evidenced in the original binary.

**Original logo/video inputs**

| Movie | Input bytes / SHA-256 | Input resolution (manifest metadata) | Canonical output |
|---|---|---|---|
| `T_FAM_STANDBY_A_TYPEC_07.mp4` | 445,146 / `b57ec5a2016607b621cbc5a67393239d507b7798499c686ae933e189ccb62550` | 2560x1440 | `movies/movie_60.mp4` 84,073 B, 1280x720, `559eeef4...` |
| `T_PRERENDER_OP_EN.mp4` | 83,715,183 / `3fa300817f7a11313616ba2a15ac6532c5d9fb3531c2098c23875c90f2882423` | 1920x1080 | `movies/movie_68.mp4` 20,567,661 B, 1280x720, `6badd1ba...` |
| `T_PRERENDER_OP_JP.mp4` | 83,685,215 / `d71372d4e483d77fd1582645b803f3b211ab374acb88a4b33c1e3f9bb267ca57` | 1920x1080 | `movies/movie_69.mp4` 20,693,764 B, 1280x720, `a72717ad...` |
| `T_PRERENDER_OP_SC.mp4` | 53,918,832 / `a9d4badb1d4dcdb2698e224b5076de2b89723ca939bb36353a4e62d1b98f8d0a` | 1920x1080 | `movies/movie_70.mp4` 20,171,956 B, 1280x720, `bf404489...` |

The 4 extracted original `.mp4` hashes match those in the canonical prepared manifest's `input.sha256`; the resolution columns come from the manifest's input metadata (no local ffprobe/ffmpeg decoder run in this session). All 85 manifest outputs are 1280x720 High@L4.0 `transcode` results.

### 3. Canonical `/app0` inventory and integrity

Observed tree (`D:\p01a_a10\uroot`, 422 files, 2,762,823,233 B):

| Top-level | Files | Bytes |
|---|---:|---:|
| `analysis/` | 184 | 65,050,395 |
| `assets/` | 104 | 2,564,615,540 |
| `data/` | 43 | 7,366,096 |
| `movies/` | 86 | 118,678,386 |
| `sce_module/` | 2 | 105,616 |
| `sce_sys/` | 2 | 102,960 |
| `eboot.bin` | 1 | 6,904,240 |

Platform files are `eboot.bin`, `sce_module/libc.prx` (52,800 B), `sce_module/libSceFios2.prx` (52,816 B), `sce_sys/keystone` (96 B), `sce_sys/about/right.sprx` (102,864 B). `sce_sys/param.sfo` is package-level metadata (package-report `has_param_sfo=true`), not an `/app0` app file; its absence from the uroot is expected and not scored as missing.

Key hash checks (all independently recomputed from the uroot bytes):

| Path | Bytes | SHA-256 |
|---|---:|---|
| `eboot.bin` | 6,904,240 | `38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70` |
| `assets/manifest.json` | 1,131,680 | `e74af7a2dbd5a71e31aa850bffa21bca8d87d45befd6f89010824fddc0754953` |
| `data/config/boot_config.json` | 43,321 | `79292385cd714a6988385a7e52bc5a276411196f9e15824049511c2e985750c2` |
| `analysis/gameplay/blueprint_probe.json` | 119,926 | `f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9` |
| `analysis/gameplay/extracted/event_scripts/title.json` | 8,457 | `f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d` |
| `analysis/video/video_inventory.json` | 491,557 | `a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817` |
| `movies/prepared_movies_manifest.json` | 292,017 | `370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f` |
| `assets/prepared_movies_manifest.json` | 292,017 | `370f53cf...` (byte-identical) |
| `analysis/video/prepared_movies_manifest.json` | 292,017 | `370f53cf...` (byte-identical) |
| `analysis/fonts/font_atlas_manifest.json` | 4,096,679 | `85f200d7a74f738e80521fa01b5c737e90313b645600d1e8cbf8f94a0a818a7f` |
| `data/ui/font_manifest.json` | 57,142 | `b5d3d6244db9f1866a293555e95b15df6dc62d181ca02d751fb67fd3aa2056f6` |
| `analysis/ui/runtime/ui_texture_index.json` | 56,881 | `4da351c239d851a8e5c0b574eda3d0730b66601150a1477c3f67760a4d674694` |
| `analysis/ui/runtime/p18_flow_bindings.json` | 294,157 | `33400a83c4982088ff95917b4bec00e843b061e33ecf8e16cd6e59bedaa8adb4` |
| `analysis/gameplay/story_bundle.json` | 3,475,630 | `07185bc0632f4bceee3849624b2385bfb8a5233f96ec7f51a8c7437f9c444e70` |
| `data/audio/audio_cue_manifest.json` | 125,487 | `2d0a4858e23551807c5533aa64a36a3396aaf4e8909f71bda5042e98bafc4fa3` |

Boot UI layouts verified present with hashes: `WB_Boot` 38,330 B `52460b28...`, `WB_LanguageSelect` 12,439 B `e29e34ec...`, `WB_Title` 218,373 B `1be7cd65...`, `WB_Title_Logo` 7,396 B `b2fb8aba...`, `WB_Setting` 81,331 B `569cd6d9...`. `boot_config.json` declares schema `dg.config.boot_config/1`, default language `en`, `show_splash=false`, `splash_skippable=true`, and the 12 required boot assets above; its `save_system_class.class` is `BCS_SystemSaveGame` with `slot_filenames_observed: []`.

Manifest/container checks on `/app0`:

- `assets/manifest.json`: 2,681 entries (2,596 pack entries + 85 loose movie entries), 10/10 packs match bytes and SHA-256, 0 entries out of bounds. Entries by pack: core 6, data 371, fonts 15, ui 178, textures 1,047, audio 6, audio_se 144, audio_bgm 31, audio_voice 709, misc 89, loose movies 85. Pack total: 2,444,803,422 B (individual pack hashes in `check_canonical.json`).
- Prepared movies: 85 declared, 85 present, 0 missing, 0 mismatches, 85 outputs 1280x720 High@L4.0, 484,012,981 B input -> 118,386,369 B output (ratio 0.244593), 84 input audio tracks, pack digest `a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa`. All 85 original `.pak` basenames equal the prepared manifest's 85 filenames exactly (no only-original, no only-prepared).
- Original 15 `SupportedLanguages` codes exactly equal the port `boot_config` languages set.
- `assets/shaders` contains 7 `.sb` files (total 2,052 B; `clear.frag.sb`, `dg_2d.frag.sb`, `dg_2d.vert.sb`, `dg_scene3d.frag.sb`, `dg_scene3d.vert.sb`, `tri_static.frag.sb`, `tri_static.vert.sb`) and `check_canonical` reports their full hashes. `build-info.txt` says `render_ps4_gnm=ON`; the shipped eboot contains 148 `sceGnm` string occurrences and 23 `sceVideoOut` occurrences.
- Movie-manifest duplicate copies: `/app0/movies/prepared_movies_manifest.json`, `/app0/assets/prepared_movies_manifest.json`, and `/app0/analysis/video/prepared_movies_manifest.json` are byte-identical (`370f53cf...`). `/app0/assets/video/movie_00..84.mp4` are 85 byte-identical copies of `/app0/movies/movie_00..84.mp4` (118,386,369 B duplicate payload).

### 4. Candidate entry / `RuntimeEngine` wiring at `2c594d42`

| Area | Verified source behavior | Comparison to original |
|---|---|---|
| Default roots | `ps4_entry.cpp:57-59` default repo `/app0`, assets `/app0/assets`, language `en` | Fits PS4 `/app0` layout and original default `en` |
| Launch parsing | `ps4_entry.cpp:92-165` accepts only `--replay`, `--save-root`, `--asset-root`, `--repo-root`, `--movies-manifest`, `--language` before/after `--`; all other args pass to `dg::core::parse_cli` | Mismatch: original `-NoEOS`/` -NoEOS`/`NOSPLASH` and UE switches are not handled |
| Unknown dash args | `src/core/cli.cpp:192` returns `unknown option: <arg>`, `ps4_entry.cpp:309-315` exits 2 | `-NoEOS` etc. would fatal-exit before boot rather than being ignored/consumed |
| Boot-slice switches | `boot_config.switches.aliases` and defaults exist; `parse_boot_switches()` at `boot_sequence.cpp:145-166` has no production caller (unit tests only); `ps4_entry.cpp:453` hardcodes `replay_boot_flow=false`; `skip_splash` uses `RuntimeEngineOptions` default `true` (`runtime_engine.h:159`) | Config surface is not wired into PS4 production launch; `--skip-splash`/`--replay-boot-flow` are handled only by host `boot_slice_main`/`harness_main`, not `ps4_entry` |
| Boot wiring | `ps4_entry.cpp:444-467` sets roots/viewport/language, `write_boot_outputs=false`, `replay_boot_flow=false`, `allow_missing_assets=false`, `enable_boot_slice=true`; `ps4_entry.cpp:510-522` fails initialize/start on missing assets; `runtime_engine.cpp:643-698` runs boot slice when enabled, sets `use_persistence_save=false` (`:658`), requires `boot_result.ok` and `reached_title`, then mounts title UI (`WB_Title`) | Default path is fail-closed and reaches Title logically; original persistence/boot-history behavior is bypassed by `use_persistence_save=false`, and no frames are presented by the boot slice (peer P01-D/E evidence) |
| Manifest selection | `ps4_entry.cpp:173-190` tries `/app0/movies/prepared_movies_manifest.json`, `<asset_root>/prepared_movies_manifest.json`, `/app0/prepared_movies_manifest.json`, then `<repo>/analysis/video/prepared_movies_manifest.json` | Canonical first-choice path exists and is `370f53cf`; stale repo copy is only reached if packaged paths are absent |
| Save paths | `ps4_runtime_ports.cpp:39` app name `DrunkenGoddessReflux`; `paths_ps4.cpp:71-90` (PS4 branch) and `:213-233` host compile-check fallback: `/app0/eboot.bin`, `/data`, `/temp0`, save root `/data/<app>/save`; `ps4_runtime_ports.cpp:166-175` constructs `PersistenceService` with `app_name` | Root is a legitimate PS4 path transform, but original `SaveGames/%s.sav` / `MySaveModule` slot/class parity is not established; `boot_config` names `BCS_SystemSaveGame` and leaves slot names empty |
| Video decode | `ps4_decode_hook.cpp:78,108,135-140` checks `ps4OpenH264HookCompiled()`/factory; `ps4_openh264_hook.cpp:532-547` compiles ON or OFF; canonical p93 report + eboot string scan shows OFF build (`DG_VIDEO_ENABLE_OPENH264=OFF` at `0x54e5e4`, ON literal also present at `0x509623`, but 0 hits for `[OpenH264]`, `Wels`, `SDecodeFrame`, `ISVCDecoder`, `OpenH264 version`) | Final artifact has no OpenH264 internals; boot-slice logo playback is metadata/timer only, not real H.264 decode of original 1080p/1440p clips |
| Viewport | `ps4_runtime_ports.h:55-56` default `render_width=1280`, `render_height=720`; `ps4_entry.cpp:417-418,450-451` applies these to viewport; boot-slice probe can run independently of this viewport | Original clips are 1920x1080 / 2560x1440; port render/UI viewport defaults to 720p. Original default desktop resolution is unresolved, so this is recorded as a confirmed port default/transcode difference, not proof of original default resolution |
| Codec/build symbols | Canonical eboot strings: `/app0/assets/shaders` ×1, `/app0/movies/prepared_movies_manifest.json` ×1, `/app0/assets/prepared_movies_manifest.json` ×1, `/app0/prepared_movies_manifest.json` ×1, `/app0/analysis/video/prepared_movies_manifest.json` ×0, `/app0/repo-root` ×0, `/data/DrunkenGoddessReflux` ×0; magic `4f153d1d`, ELF magic at `0x120` | Confirms shipped binary uses `/app0/movies` manifest path and does not embed absolute `/data/...` save path literal |

### 5. Canonical artifact vs repo / source provenance

Direct same-path comparison of uroot's 417 app files (excluding 5 platform files) against git trees:

| Tree | Identical | Differs | Missing at same path | Notes |
|---|---:|---:|---:|---|
| Build source `5ad3c14a` | 179 | 1 | 237 | Only diff: `analysis/video/prepared_movies_manifest.json` (canonical `370f53cf`, 292,017 B vs repo `1df0c144`, 165,744 B) |
| Candidate `2c594d42` | 154 | 26 | 237 | Same stale manifest + 25 `data/gameplay/*.json` provenance-only diffs |
| Checked head `a520f1f1` | 154 | 26 | 237 | Same as `2c594d42` for all uroot app paths |
| `origin/main` `eb38eb2d` | 175 | 1 | 241 | Lacks `src/ps4_app/runtime_engine.cpp` and 4 runtime/data files present in candidate (`analysis/ui/inputs/p44/ui_nav_rules.json`, `analysis/ui/runtime/p18_flow_bindings.json`, `analysis/ui/runtime/ui_texture_index.json`, `data/config/boot_harness_scenarios.json`) |

The 237 same-path absences are build-generated/outside-git artifacts: 47 `analysis/fonts/atlas/*.r8`, 1 `assets/manifest.json`, 10 `assets/packs/*.dgpack`, 7 `assets/shaders/*.sb`, 85 `assets/video/movie_*.mp4`, 85 `movies/movie_*.mp4`, and 2 extra manifest copies. With logical path mapping (`movies/` and `assets/` manifests -> `analysis/video/prepared_movies_manifest.json`; `assets/video/*` -> `movies/*`), candidate comparison becomes 154 identical, 28 differ, 235 missing; build source becomes 179 identical, 3 differ, 235 missing. The 25 `data/gameplay` diffs are only provenance hash fields (all 25 have `/source/censusSha256` and `/source/extractedIndexSha256`; `diagnostics.json` also `/data/census/*` and `/data/e08Index/extractedIndexSha256`; `index.json` also 25 `/datasets[]/sha256`). Canonical matches `5ad3c14a`; the candidate changed those provenance fields after the build source, while runtime wiring source is otherwise identical.

Canonical `build-info.txt` (2,776 B, git blob at `a520f1f1` sha256 `2f973fc08064ad81e73277c2a3b7f681da523a23ce2077e4524194f5923181dc`) records: `openorbis_version=v0.5.4`, `render_ps4_gnm=ON`, `compiler=unused`, `linker=unused`, `cmake=unused`, `package_mode=full`, bundle dir `/c/dgps4-a30/work/p93/bundle_v2`, shader dir `/c/dgps4-a30/work/p93_a48/shaders`, prepared manifest `/c/dgps4-a30/work/p93/final_inputs/prepared_movies_manifest.uniform720.agent12-370f53cf.json` (`370f53cf...`), `extra_file_count=321`, `extra_file_list_count=313`, extra asset bytes `191,388,946`, bundle manifest `e74af7a2...`, package SHA `c1d9a22a...`; package report sha at `a520f1f1` is `acecfb6f...` and p93 report sha is `e873096f...`. The stale tracked manifest is identical at `5ad3c14a`, `2c594d42`, `a520f1f1` and `origin/main` (`1df0c144...`, 165,744 B), so plain rebuilds from repo defaults do not reproduce the canonical manifest unless the external override and extra-file list are supplied. p93 report itself records OpenH264 OFF, console pending, repo manifest stale, and extras outside git.

### 6. Mismatch register

| ID | Severity | Evidence in original vs port | Verdict / fix |
|---|---|---|---|
| M01 Launch switches | Medium (parity/launcher); low for no-arg console boot | Original raw `NoEOS`/` -NoEOS`/`NOSPLASH` strings + code xrefs, plus UE switches; port parses only its `--*` runtime options and fatal-exits on unknown single-dash args; declared switch aliases not consumed by production entry; raw `ReplayBootFlow`/lowercase aliases not in original exe | **MISMATCH**. Consume/ignore/route known original switches in `parse_launch_options` (or document strict PS4-only CLI carve-out); wire or remove dead `boot_config.switches` claims; remove unsupported `-language=` claim. |
| M02 Save path/class/boot persistence | Medium / parity unproven | Original `SaveGames/%s.sav`, `%sSaveGames/%s.sav`, `%s.sav`, `MySaveModule` config/strings/xrefs; port `/data/DrunkenGoddessReflux/save` with `BCS_SystemSaveGame`, empty observed slot filenames; boot slice `use_persistence_save=false` | **MISMATCH/UNPROVEN**. Map exact original slot/key contract (or document PS4 exception); exercise persistent boot history in device path rather than memory-only boot slice. |
| M03 Video transcode/viewport resolution | Medium | Original inputs 1920x1080 (EN/JP/SC logos) and 2560x1440 (Fam), original config has no explicit default desktop resolution confirmed; port outputs all 1280x720 and default render/UI viewport 1280x720 | **MISMATCH (confirmed transcode/default difference)**. Decide target output resolution using real original runtime capture; do not claim original 1920x1080 default without capture evidence; if restored, regenerate manifest without downscale. |
| M04 Boot video decode absent | High for video/boot fidelity | Original ships H.264/AAC MP4 logo clips; final ELF built `DG_VIDEO_ENABLE_OPENH264=OFF`, zero OpenH264 library internals, boot media player metadata/timer only, decode factory returns null | **MISMATCH**. Adopt OpenH264 ON/working decoder build, verify real boot logo frames/audio on console and host; keep metadata timer only as explicit fallback. |
| M05 Stale tracked manifest | Medium (reproducibility) | Canonical `/app0` manifest `370f53cf` 292,017 B vs tracked `analysis/video/prepared_movies_manifest.json` `1df0c144` 165,744 B at build source, candidate, head and main | **MISMATCH**. Commit canonical 370f53cf manifest + 313/321 extra-file inputs or reproducible generation script; fail build if default override absent. |
| M06 Candidate provenance diffs | Low/medium (truthfulness/provenance) | `2c594d42` differs from `5ad3c14a` and canonical in 25 `data/gameplay/*.json` only by provenance hashes (`/source/censusSha256`, `/source/extractedIndexSha256`, etc.) | **MISMATCH**. Reconcile candidate tree to build source or document/update provenance intentionally; don't claim repo head byte-matches artifact. |
| M07 Generated files outside git | Medium (build reproducibility) | 237/417 app files absent at same path from build source, including 10 packs, 85 movies, 47 atlas pages, 7 shaders, 2 manifests; 321 staged extras outside git; canonical handoff records bundle/staging dirs on another machine | **MISMATCH/PROCESS**. Make packaging inputs/recipes reproducible in repo; retain provenance manifest and rerun fresh package extraction in CI. |
| M08 Duplicate movie payload | Low (size only) | Original pak has 85 `.mp4` once; canonical `/app0/movies` 85 + `/app0/assets/video` same 85 byte-identical files (118,386,369 B) + 2 extra identical manifests | **MISMATCH (packaging efficiency)**. Drop unreferenced `assets/video` payload/copies or formally document why both must ship; no boot blocker observed. |

**PASS / informational items (not defects):**

- Original boot map/config/language/movie-name closure is present in canonical `/app0`; all 12 required boot assets have converted inputs and all original supported languages match.
- Original `.pak` 85 movie filenames == prepared manifest 85 filenames; 85/85 movie hashes/bytes match manifest and 85/85 output metadata.
- Canonical `/app0` contains all four boot pins with matching hashes; host negative-control evidence from peers (canonical minus the 3 pins fails with `AssetMissing: missing asset: Boot.umap`; interim `6c411665` failed tick 1) is consistent with `allow_missing_assets=false` and `run_boot_to_title` code reviewed here. I did not rerun those host probes in this session.
- GNM support is compiled (`render_ps4_gnm=ON`, 148 `sceGnm` string hits, 7 shaders), but console presentation is not verified, so this is a compile/link PASS, not a rendering PASS.
- `sce_sys/param.sfo` is not an `/app0` file; its absence from the uroot is expected.
- Original exe has zero boot-asset-name strings; the absence of original `.umap`/`.uasset` bytes in `/app0` is by design because the port consumes converted JSON/data bundles, and all required converted inputs are present.

## Changes

- Added helper report `reports/helpers/par01-agent-10.md` (this file).
- Added 24 derived evidence files (246,085 B, including `sha256sums.txt`) under `reports/evidence/par01/agent10/`:
  - `scan_orig_exe.py/.json`, `scan_orig_exe_output.txt`, `xref_scan.py/.json`, `original_raw_probes.json`, `orig_entry_xrefs.txt`, `string_context.txt`, `dump_string_context.py`, `dis_ctx.py` — independent raw original exe/launcher scans, xref/disassembly context and switch/save/language probes.
  - `orig_key_inventory.json`, `orig_container_summary.txt`, `original_config_excerpts.json`, `boot_asset_map.json` — original file hashes, container tool outputs, config line excerpts, original boot package -> chunk -> converted canonical input map.
  - `check_canonical.py/.json`, `canonical_eboot_probe.json`, `candidate_build_facts.json`, `compare_uroot_repo.py`, `uroot_vs_repo.json`, `uroot_vs_repo_summary.json`, `uroot_vs_git_commits.json`, `gameplay_provenance_diff.json` — canonical inventory/manifest/movie/sha checks, eboot string probe, build provenance facts and repo/candidate comparison.
- No runtime source was modified on this helper branch. No original binaries, raw movie/audio, full original ini files, keys or secrets were committed; only hashes, short excerpts, disassembly snippets and derived manifests are stored.

## Verification

Environment: Windows PowerShell, Python `3.12.10` (`C:\hostedtoolcache\windows\Python\3.12.10\x64\python.exe`), Capstone `5.0.7`; pinned UE tools `repak-v0.2.3`, `retoc-v0.1.5`; repo parser `tools\iostore\utoc_parser.py`; git clone worktree at `D:\p01a_a10\cand`; canonical uroot extract at `D:\p01a_a10\uroot`.

**Commands actually used (representative exact invocations; all outputs are persisted in the evidence files listed above):**

```powershell
# original cache / container checks
python bin\ps4-fetch.py ensure
& 'C:\dgps4-cache\tools\ue5\repak-v0.2.3\repak.exe' info 'C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Content\Paks\PUKEY_GODDESS_SHOT_TRICK-Windows.pak'
& 'C:\dgps4-cache\tools\ue5\retoc-v0.1.5\retoc.exe' info 'C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Content\Paks\PUKEY_GODDESS_SHOT_TRICK-Windows.utoc'
python tools\iostore\utoc_parser.py parse 'C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Content\Paks\PUKEY_GODDESS_SHOT_TRICK-Windows.utoc'

# independent original exe scans, xrefs and string probes
python reports\evidence\par01\agent10\scan_orig_exe.py reports\evidence\par01\agent10\scan_orig_exe.json
python reports\evidence\par01\agent10\xref_scan.py
python reports\evidence\par01\agent10\check_canonical.py reports\evidence\par01\agent10\check_canonical.json
python reports\evidence\par01\agent10\compare_uroot_repo.py reports\evidence\par01\agent10\uroot_vs_repo.json

# source/provenance cross-checks (candidate worktree at 2c594d42)
git -C D:\p01a_a10\cand show a520f1f1:reports/evidence/p93/release_metadata/build-info.txt
git -C D:\p01a_a10\cand show a520f1f1:reports/evidence/p93/release_metadata/package-report.json
git -C D:\p01a_a10\cand show a520f1f1:reports/tasks/p93.md
git -C D:\p01a_a10\cand diff --name-only 5ad3c14a 2c594d42 -- data/gameplay
```

**Observed outputs / checks:**

- `check_canonical.py`: `uroot files: 422 bytes: 2762823233`; assets manifest `e74af7a2...` entries `2681`, `packs: 10 all_match: True`, 0 entries out of bounds; movies `85` present, `0` missing, `0` mismatches; all 85 output resolutions `1280x720`; duplicate assets-video vs movies `85` identical, `0` diff/missing; 7 shaders present and valid hashes; `required_inputs` 20 total, only `sce_sys/param.sfo` absent (PKG-level metadata, expected).
- Original scans: shipping exe `151393064 B`, `9c657b78...`, entry `0x67cb628`/offset `0x67cac28`, 8 sections; launcher `736048 B`, `dfbaba08...`, entry `0x2848`/offset `0x1c48`, 6 sections; 0 hits for any boot asset identity string in the exe; `NoEOS`/` -NoEOS`/`NOSPLASH`/save/config strings and xrefs exactly as listed above; `-language` false-positive contexts confirmed `accept-language`/`content-language`; 0 hits for `ReplayBootFlow`/lowercase boot-policy aliases.
- Original container validation: `utoc_parser.py parse` `validation=OK`, all 20 checks PASS, 5,970 chunks / 24,930 blocks / 390,163,568 B ucas; `repak info` 4,633 entries; `retoc info` 4,201 packages.
- Canonical eboot probe: 6,904,240 B hash matches build-info; 148 `sceGnm` + 23 `sceVideoOut`; `/app0/movies/...` manifest literal present, `/app0/assets/shaders` present, `unknown option:` present; `DG_VIDEO_ENABLE_OPENH264=OFF` literal present and no OpenH264 library internals (`[OpenH264]`, `Wels`, `SDecodeFrame`, `ISVCDecoder`, `OpenH264 version`, `WelsTrace`, `WelsCreateDecoder`, `DecodeFrameNoDelay` all 0).
- Repo/artifact comparison: `5ad3c14a` vs uroot app files direct = 179 identical / 1 differs / 237 missing; `2c594d42` = 154 / 26 / 237; `a520f1f1` = 154 / 26 / 237; `origin/main` = 175 / 1 / 241; staged manifest stale hash identical across those commits; 25 `data/gameplay` diffs are provenance-only paths; build-info extra-file metadata 321 extras / 313 listed / 191,388,946 B; bundle totals 10 packs 2,444,803,422 B + 85 loose 118,386,369 B = 2,563,189,791 B.
- **Not run in this session:** no PS4 hardware, no fresh PKG extraction from the canonical file (not present on this RDP), no ffprobe/ffmpeg decode of original movies (resolution metadata read from canonical prepared manifest while the 4 extracted original logo/Fam file hashes were verified). Host `RuntimeEngine` positive boot-slice ticks (2,482 ticks, 12/12 assets), negative controls and first-frame findings are peer evidence from agents 37/49/50 and the owner report, not rerun here.

## Handoff / Next steps

1. **P01-A owner consolidation:** cite M01-M08 as the independent original-side mismatches; retain PASS for canonical `/app0` completeness, manifest/hash closure, language/movie-name parity and default fail-closed boot wiring. Record the two evidence corrections explicitly: `-language=` is not an original switch, and original default 1920x1080 resolution is not established by extracted inis (only the 1080p input logo clips are measured).
2. **Entry/CLI fix (M01):** in `parse_launch_options`/`parse_cli`, ignore or route known engine switches (`-NoEOS`, `-NOSPLASH`, `-NULLRHI`, `-LOG`, etc.) rather than exiting with `unknown option`; either wire `boot_config.switches` in `ps4_entry` or mark the aliases as host-tool-only. Add host tests for `-NoEOS`, `-NoSplash`, unknown single-dash args, and `--` passthrough.
3. **Save parity (M02):** recover `MySaveModule`/`BCS_SystemSaveGame` property and slot names from the original UE save code/data; document a PS4 path mapping into `/data/DrunkenGoddessReflux/save`; run boot with persistence enabled (not only `use_persistence_save=false`) to verify first-run/subsequent-run state.
4. **Video/resolution fix (M03/M04):** adopt a build with working OpenH264 decode or document/route another real decoder; verify actual logo MP4 decode (not metadata timer) and audio; use a console/host capture to decide 1280x720 vs 1920x1080 output/viewport before replacing the canonical manifest.
5. **Reproducibility fixes (M05-M08):** commit the canonical `370f53cf` manifest and extra-file recipe/list into the repo, reconcile the 25 provenance JSON diffs or record them as intentional post-build metadata, re-extract the final PKG in CI to prove 422-file equality, and remove or justify the 118.4 MB duplicate `/app0/assets/video` payload.
6. **Console gate still open:** install and boot canonical `c1d9a22a` on PS4, capture entry/exit code, framebuffer/first frame and video decode/log evidence, and keep console status **BLOCKED/PENDING** until that evidence exists.
