# par01-agent-39 — P01-B: Original-boot-needs cross-check of the crash fix (interim 6c411665 vs canonical c1d9a22a)

## Summary

**Truthful verdicts for row P01-B's original-boot-needs slice:**

- **PASS (host/package proof):** the user-reported interim crash condition is reproduced from a fresh download of `https://gofile.io/d/izfkEH6A` (`6c411665…`), the root cause is confirmed as the **3 missing boot pins** (`analysis/gameplay/blueprint_probe.json`, `analysis/gameplay/extracted/event_scripts/title.json`, `analysis/video/video_inventory.json`), and the canonical package `https://gofile.io/d/mIkbc6ge` (`c1d9a22a…`) fixes it at package-data and host boot-slice level. Interim boot-slice: `AssetMissing: missing asset: Boot.umap`, `ticks=1`, `trace_hash=8aa089cfd8f274bd`, `0/12` assets. Canonical boot-slice: `ok=true`, `reached_title=true`, `ticks=2482`, `trace_hash=f476557f2ade1144`, `12/12` assets, `golden_verified=319 keys`. Restoring only those 3 files into the interim uroot makes it pass identically, and removing any one of them from the canonical uroot breaks boot.
- **PASS (original evidence):** every boot prerequisite derived from the original shipping build was re-verified directly from `C:\dgps4-cache\original` (exe, pak, utoc, ucas): **185/185** exe string offsets, **25/25** utoc name-table offsets, **12/12** required boot asset names, **85/85** movie payload hashes from the original pak (including the 3 logo MP4s), and exact EN notice text for `SYS_ATTENTION_010`/`SYS_ATTENTION_020` (15 languages).
- **BLOCKED (console closure):** no PS4 hardware test of canonical `c1d9a22a` exists yet (0/12 console gates, no console log/capture attached). The canonical package is a host/static/data-level fix; the user's PS4 crash error is **not yet proven closed on console**, and the exact mapping from `ps4_entry.cpp` fail-fast `return 1` to the console error UI is not captured.
- **MISMATCH (boot media vs original):**
  1. The original boot flow plays a localized **1920x1080 H.264 High@L4.2, 24 fps, 973 frames, 40.541667 s, AAC-LC 48 kHz stereo** logo MP4 (EN/JP/SC) via `BCS_BootFlowSubsystem::GetLocalizedLogoMovie`/`OnLogoMovieFinished` and `LogoMediaPlayer`/`ElectraPlayer`. In the canonical PS4 package the 3 logos are re-encoded to **1280x720 High@L4.0** (and all 85 movies are 720p), the boot-slice tool only simulates logo playback with `payload_present=false` (metadata + timer, no MP4 bytes), `RuntimeEngine` never calls `video_service->preload()/play()` in the boot path, and the packaged PS4 ELF has **both** software decoders compiled out (`ps4OpenH264HookCompiled` and `ps4FfmpegHookCompiled` compile to `xor eax,eax; ret` = false; both decoder factories return null). Real PS4 logo playback is therefore **not implemented/verified** and cannot work with the current ELF/wiring.
  2. In-tree `analysis/video/prepared_movies_manifest.json` on `main` (and clean source `5ad3c14a`) is still the stale `1df0c144…` manifest (19/85 entries claim copy/remux of original 1080p sources while actual payloads are 720p transcodes). Canonical ships the generated `370f53cf…` manifest (85/85 outputs match actual payloads); so canonical is consistent, but source rebuilds must keep regenerating it.
- **Minor note (not a crash cause):** canonical shipped `eboot.bin` (`38ff5b9e…`) contains one benign build-host path string `C:/dgps4-a30/work/p93_a44_final_p95p87/out/drunken_goddess.elf`; the clean rebuild ELF `a1b86d9f…` does not contain it. The interim `eboot.bin` (`7922a2a2…`) / ELF (`d6942f9a…`) had the real Git-Bash path-mangling defect `C:/Program Files/Git/app0/assets/shaders`; canonical `eboot.bin`/ELF contain the clean `/app0/assets/shaders`.

## Pinned artifacts and inputs

| Item | Pin |
|---|---|
| Branch / base | `agent-39/help-par01` from `origin/main` `eb38eb2d671d5b76367386ca4295f88bed61cb78` |
| Candidate source | `5ad3c14af19980e608cbaf7f840f82773c52d967` (`work/src_5ad3c14a`, detached) |
| Canonical gofile | `https://gofile.io/d/mIkbc6ge` → `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`, **2,784,952,320 B**, sha256 `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`, md5 `2ff15c6578807a96f54cb398f18ca41a` |
| Canonical ELF / eboot | ELF `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7` (8,561,560 B, build output in `work/p93_a39/build-info.txt`); eboot `38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70` (6,904,240 B, extracted from fresh PKG) |
| Interim gofile (user crash report) | `https://gofile.io/d/izfkEH6A` → `TEST-INCOMPLETE-NOT-RELEASE-interim-6c411665.pkg`, **2,783,248,384 B**, sha256 `6c41166548b9588d84bfcf3a9a592ccc409105c2f79b61a75a0a0b7dec343191`, md5 `b969116a7c79717b5c768f4bb501d628` |
| Interim ELF / eboot | ELF `d6942f9ad43896a168a41db8db8bab3c1f82e20825b71f91506e9ffea7538f35` (7,950,664 B, `work/elf-ev/interim_a30.elf`); eboot `7922a2a2d695c710905ce5bf7639705bba3fbe6f680b4c6b3022d599732f716f` (6,372,928 B, extracted from fresh PKG) |
| Boot-slice CLI | `work/p93_build39/bin/dg_boot_slice_cli.exe`, sha256 `6daed43b15b5a5d2da18c4141469aea02eebcede63b794cea40cf73a3fc87ae4`, built from `work/src_5ad3c14a` (host build log `work/p93_a39/host_build_5ad3c14a.log`) |
| Golden | `tests/bootslice/golden/boot_slice_golden.txt` sha256 `1f09f5741bde71fd57808d56f97a117dde9b5980a3602e9b94fb7f364c3467de` (319 entries) |
| Original cache | `C:\dgps4-cache\original` (107 files, fetched via `python bin\ps4-fetch.py ensure`); `verify_boot_evidence.py --original` → `PASS checks: 366` |
| PkgTool | `PkgTool.Core 0.2.231.0` copied from agent-30 (`DOTNET_ROLL_FORWARD=LatestMajor`) |

## Findings

### 1. Fresh downloads, validation and uroot extraction diff

Commands:
```powershell
python work\p01b_a39\tools\gofile_fetch_a57.py --url "https://gofile.io/d/mIkbc6ge" --dest "D:\p01b_a39\dl_canon\canonical_mIkbc6ge_c1d9a22a.pkg" --work-dir "D:\p01b_a39\dl_canon\wt" --json-out "D:\p01b_a39\dl_canon\download.json"
python work\p01b_a39\tools\gofile_fetch_a57.py --url "https://gofile.io/d/izfkEH6A" --dest "D:\p01b_a39\dl_interim\interim_izfkEH6A_6c411665.pkg" --work-dir "D:\p01b_a39\dl_interim\wt" --json-out "D:\p01b_a39\dl_interim\download.json"
$env:DOTNET_ROLL_FORWARD='LatestMajor'
D:\p01b_a39\pkgtool\PkgTool.Core.exe pkg_validate   <pkg>   # canonical + interim
D:\p01b_a39\pkgtool\PkgTool.Core.exe pkg_listentries <pkg>
D:\p01b_a39\pkgtool\PkgTool.Core.exe pkg_extract     <pkg>  D:\p01b_a39\uroot_{canon,interim}_extract
python work\p01b_a39\tools\uroot_compare.py --canon-uroot D:\p01b_a39\uroot_canon_extract\uroot --interim-uroot D:\p01b_a39\uroot_interim_extract\uroot --out-dir D:\p01b_a39\analysis
```

Observed:
- Downloads matched the pinned sha256/bytes exactly (HTTP 200; canonical 2,784,952,320 B `c1d9a22a…`; interim 2,783,248,384 B `6c411665…`).
- `pkg_validate`: rc=0, **28 OK / 0 FAIL** for both packages; `pkg_listentries`: 14 entries each, including `PARAM_SFO` and `ICON0_PNG`.
- `pkg_extract`: canonical **422 files / 2,762,823,233 B**; interim **419 files / 2,761,293,162 B**.
- Uroot diff (fresh extractions):
  - `only_canonical`: **exactly the 3 boot pins** — `analysis/gameplay/blueprint_probe.json` 119,926 B `f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9`; `analysis/gameplay/extracted/event_scripts/title.json` 8,457 B `f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d`; `analysis/video/video_inventory.json` 491,557 B `a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817`.
  - `only_interim`: none.
  - `changed` (4): `eboot.bin` canonical 6,904,240 B `38ff5b9e…` vs interim 6,372,928 B `7922a2a2…`; and the 3 copies `assets/prepared_movies_manifest.json`, `analysis/video/prepared_movies_manifest.json`, `movies/prepared_movies_manifest.json` canonical 292,017 B `370f53cf…` vs interim 165,744 B `1df0c144…`.
  - The other **415 common files are byte-identical** (including `data/config/boot_config.json` `79292385…`, 7 shader blobs under `assets/shaders/`, fonts/textures/story/audio/UI-flow/bundle manifests).
- The 3 canonical pins are byte-identical to the clean source tree `work/src_5ad3c14a` versions and to the pinned boot evidence. All 8 boot layout/script/config inputs in canonical uroot (`WB_Boot` `52460b28…` 38,330 B, `WB_LanguageSelect` `e29e34ec…` 12,439 B, `WB_Title` `1be7cd65…` 218,373 B, `WB_Title_Logo` `b2fb8aba…` 7,396 B, `WB_Setting` `569cd6d9…` 81,331 B, `boot_config.json` `79292385…`, layouts) equal the clean source versions; only `analysis/video/prepared_movies_manifest.json` differs from the source tree (`370f53cf…` vs stale `1df0c144…`).

### 2. Original boot prerequisites verified directly from original shipping artifacts

Script: `reports/evidence/par01/agent39/scripts/original_boot_verify.py` → output `original_boot_needs.json`.

- Original artifact sha256/bytes all match `boot_sequence.json` `source_artifacts`: exe `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082` (151,393,064 B); `PUKEY_GODDESS_SHOT_TRICK-Windows.pak` `5ce71aed…` (592,471,391 B); utoc `6a4290fe…` (849,459 B); ucas `03a5b87e…` (390,163,568 B); global.utoc `df13f8e8…` (842 B); global.ucas `40c9c3bb…` (3,485,872 B).
- `python repo\tools\verify_boot_evidence.py --original C:\dgps4-cache\original` → **`PASS checks: 366`**, `OK: all recorded evidence offsets/hashes verified against original artifacts`.
- Original exe `.rdata`/string offsets: **185/185** verified (142 ASCII + 43 UTF-16-LE), including boot chain: `FEngineLoop::PreInitPreStartupScreen` @0x7552b00, `RHIInit` @0x7553608, `CompileGlobalShaderMap` @0x75537c8; `UBCS_BootFlowSubsystem` @0x784a6f8, `BCS_BootFlowSubsystem` @0x785bdd0, `HasPlayedBootFlow` @0x784a058, `ShouldPlayBootFlow` @0x784a480, `SkipBootFlow` @0x7868fd0, `BeginLogoMovie` @0x784abb8, `GetLocalizedLogoMovie` @0x784ac48, `HandleLogoMovieEndReached` @0x784ace8, `OnLogoMovieFinished` @0x784b120; `UBCS_BootNoticeWidget` @0x784b7d8, `LogoMovieJP` @0x784b620, `LogoMovieEN` @0x784b630, `LogoMovieSC` @0x784b678, `LogoMediaPlayer` @0x784b688, `BootNoticeAutoAdvance` @0x793cd58; `ShowFirstLanguageSelectIfNeeded` @0x784ea08, `NeedsFirstLanguageSelect` @0x79290d0; `SaveGames/` @0x705ecb8.
- Original utoc name table: **25/25** recorded offsets verified; **12/12** required boot assets present, e.g. `Boot.umap` @0x9b88c, `BP_GameMode_Boot.uasset` @0x8c00a, `BP_PlayerController_Boot.uasset` @0x92124, `WB_Boot.uasset` @0xa4cf4, `WB_LanguageSelect.uasset` @0x8c199, `WB_Title.uasset` @0x92be2, `WB_Title_Logo.uasset` @0x8d5e8, `WB_Setting.uasset` @0x8167b, `CS_Title_NewGame.uasset` @0x910bd, `CS_Title_Continue.uasset` @0xab53f, `CS_Title_Settings.uasset` @0x82fa0, `CS_Title_Exit.uasset` @0xa2721 (plus `MP_Logo` @0x85eb8, `MP_Logo_Video` @0x9e4c9). Extracted DefaultEngine.ini evidence: `GameDefaultMap`/`TitleMap` = `/Game/Bacchus/Maps/Boot.Boot`.
- Original notice text: `DA_LocalizeTextData_UI` entries `SYS_ATTENTION_010` ("A Request from Hell's Bar", EN) and `SYS_ATTENTION_020` (EN body) each have **15 languages**; both match `boot_b18_evidence.json` and `data/config/boot_config.json` exactly.
- Original logo movies read directly from original pak payload slices (sha256 verified from pak bytes, also equal `video_inventory.json` and `boot_b18_evidence.json`):
  - `Logo/T_PRERENDER_OP_EN.mp4`: 83,715,183 B, `3fa300817f7a11313616ba2a15ac6532c5d9fb3531c2098c23875c90f2882423`, data_offset 292,827,189.
  - `Logo/T_PRERENDER_OP_JP.mp4`: 83,685,215 B, `d71372d4e483d77fd1582645b803f3b211ab374acb88a4b33c1e3f9bb267ca57`, data_offset 376,543,285.
  - `Logo/T_PRERENDER_OP_SC.mp4`: 53,918,832 B, `a9d4badb1d4dcdb2698e224b5076de2b89723ca939bb36353a4e62d1b98f8d0a`, data_offset 460,228,661.
  - All three: **1920x1080, H.264 High@L4.2, 24/1 fps, 973 frames, 40.541667 s, AAC-LC 48 kHz stereo**, faststart (`moov` before `mdat`), referenced by `WB_Boot.uasset` (GetLocalizedLogoMovie / OpenSource / IsPlaying / OnLogoMovieFinished), played through `MP_Logo`/`MP_Logo_Video` with ElectraPlayer strings on the 3 companion uassets.
- All **85/85** movie payload slices from the original pak match `video_inventory.json` sha256/bytes (484,012,981 B total; original resolution distribution 66×2560x1440 Main@L5.0, 18×1920x1080, 1×1320x600).
- Original boot chain therefore: Boot.Boot map → BootFlow (notice `SYS_ATTENTION_010/020` + localized ~40.54 s logo MP4) → first-run `WB_LanguageSelect` → `WB_Title` with `CS_Title_NewGame/Continue/Settings/Exit`; system save records `HasPlayedBootFlow` (MySaveModule, `SaveGames/%s.sav`).

### 3. Boot-slice host proof on fresh extractions (causal controls)

CLI runs (all `--fresh --max-ticks 12000`, repo-root = fresh extracted uroot or source tree):

| Run | ok / reached_title | ticks | trace_hash | assets | error |
|---|---|---|---|---|---|
| clean source `work/src_5ad3c14a` (+`--verify-golden`) | true / true | 2482 | `f476557f2ade1144` | 12/12 | — (`golden_verified=319 keys`) |
| canonical fresh uroot `c1d9a22a` (full) | true / true | 2482 | `f476557f2ade1144` | 12/12 | — |
| canonical fresh uroot (+`--verify-golden`) | true / true | 2482 | `f476557f2ade1144` | 12/12 | — (`golden_verified=319 keys`, RC=0) |
| **interim fresh uroot `6c411665`** | **false / false** | **1** | **`8aa089cfd8f274bd`** | **0/12** | `AssetMissing: missing asset: Boot.umap` (RC=1) |
| interim fresh uroot + only the 3 canonical pins | true / true | 2482 | `f476557f2ade1144` | 12/12 | — (RC=0) |
| canonical minus `blueprint_probe.json` | false / false | 1 | `8aa089cfd8f274bd` | 0/12 | `AssetMissing: missing asset: Boot.umap` |
| canonical minus `event_scripts/title.json` | false / false | 1 | `7a16c07247bdba74` | 0/12 | `AssetMissing: missing asset: CS_Title_NewGame` |
| canonical minus `video_inventory.json` | false / false | 48 | `2a569a8e1a8c004d` | 12/12 | `MediaPlaybackFailed: logo Movie/Logo/T_PRERENDER_OP_EN.mp4: load analysis/video/video_inventory.json: cannot open file: D:/p01b_a39/uroot_canon_extract/uroot/analysis/video/video_inventory.json` |
| canonical with stale `1df0c144` manifests swapped into all 3 locations | true / true | 2482 | `f476557f2ade1144` | 12/12 | — (RC=0) |

Notes:
- Canonical full run goes through `entered_states=boot_checks,loading,boot_notice,boot_logo,language_select,title`, `final_phase=title`, `simulated_seconds=41.366667`, `logo={variant:EN, uri:Movie/Logo/T_PRERENDER_OP_EN.mp4, played:true, finished:true, duration_seconds:40.541667}`, `save={mode:persistence, recovered:false, writes:2}`, `warnings=[]`. Golden verification after restoring the negative-test files returned all 319 keys matching the golden.
- Negative pin 3 trace hash differs from the earlier season's `81ad93ab66ff5fff` because trace line 17 embeds the absolute repo-root path in the error message (`D:/p01b_a39/...` vs a different root); outcome (`MediaPlaybackFailed`, tick 48, 12/12 assets) is the same.
- The 3-pin add-back control proves the boot failure difference between interim and canonical uroot is caused **solely** by the 3 missing pins.
- The manifest-swap control shows the stale `1df0c144` manifest does **not** break the boot-slice tool (it does not validate movie payloads against the manifest); it is a separate package/runtime consistency defect.

### 4. Prepared movie manifest parity and ELF/eboot byte checks

Prepared manifests (`reports/evidence/par01/agent39/elf_manifest_parity.json`):

| Manifest | sha256 | Entries / actions | Declared output B | Matches actual uroot payloads | Inputs match original inventory |
|---|---|---|---|---|---|
| Canonical (3 copies) | `370f53cf05af…` (292,017 B) | 85 / transcode 85 | 118,386,369 | **85/85** | **85/85** |
| Interim (3 copies) | `1df0c1441440…` (165,744 B) | 85 / copy 18, remux_faststart 1, transcode 66 | 376,766,973 | **66/85 (19 mismatches)** | 85/85 |

- Canonical summary: `output_resolutions 1280x720:85`, `output_video_profiles High@L4.0:85`, `pack_digest_sha256 a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa`. Logos: EN output `6badd1bab2…` 20,567,661 B; JP `a72717add2…` 20,693,764 B; SC `bf4044890a…` 20,171,956 B — each equal to actual `movies/movie_68/69/70.mp4` bytes.
- Interim 19 mismatches: the manifest declares `copy`/`remux_faststart` of the original 1080p/1440p inputs (including all 3 logos: declared EN `3fa30081…`/83,715,183 B, JP `d71372d4…`/83,685,215 B, SC `a9d4badb…`/53,918,832 B) while the actual uroot payloads are the 720p transcodes. Full list of 19: `T_EVENT_010_090`, `T_PRERENDER_CORRIDO`, `T_PRERENDER_DOOR_OPEN`, `T_PRERENDER_PAINFUL`, `T_PRERENDER_PUKEY`, `T_PRERENDER_PUKEY_CORRIDO`, `T_PRERENDER_TITLE`, `T_PRERENDER_TOILET_STAIRS`, `T_PRERENDER_TOILET_STAIRS_DEATH`, `T_SPECIALART_000/010/020/030`, `T_FAM_RULE_CUTIN`, `T_PRERENDER_OP_EN/JP/SC`, `T_PRERENDER_CRIME`, `T_PRERENDER_PUNISHMENT`. The 85 movie payload files are byte-identical between the interim and canonical packages.
- Tracked repo `analysis/video/prepared_movies_manifest.json` on `main` is `1DF0C144…` (165,744 B) — stale relative to the canonical shipped `370F53CF…`; canonical build-info records `prepared_movies_manifest_sha256=370f53cf…` from the generated uniform720 file.

ELF / eboot scans (actual bytes of packaged artifacts):
- `interim_raw_elf` 7,950,664 B `d6942f9a…`: contains `C:/Program Files/Git/app0/assets/shaders\0` (1× `Program Files/Git/app0`, context `…BC1\0renderer dimensions must be non-zero\0C:/Program Files/Git/app0/assets/shaders\0ps4 gnm device: sceGnmCreateFetchShader…`). `interim_eboot_bin` 6,372,928 B `7922a2a2…`: same mangled string present.
- `canonical_raw_elf` 8,561,560 B `a1b86d9f…` and `canonical_eboot_bin` (from fresh PKG) 6,904,240 B `38ff5b9e…`: `/app0/assets/shaders\0` clean, **0×** `Program Files/Git`, **1×** clean shader path occurrence. Canonical eboot has 1× `C:/dgps4` = `C:/dgps4-a30/work/p93_a44_final_p95p87/out/drunken_goddess.elf`; raw ELF has 0.
- `build-info.txt` (canonical): OpenOrbis `v0.5.4`, `render_ps4_gnm=ON`, `app_fself=created-from-elf`, `elf_sha256=a1b86d9f…`, `eboot_sha256=38ff5b9e…`, `pkg_sha256=c1d9a22a…`, bundle 10 packs / 2,681 entries / 85 loose movies with 85/85 loose hashes verified, 321 extra files, bundle manifest `e74af7a2…`.
- **Decoder backends compiled out in canonical ELF** (`objdump -d --start-address=0x4b8df0 --stop-address=0x4b8e30 work/p93_a39/drunken_goddess.elf`, bytes also re-checked by script at `.text` file offset 0x4000+vaddr):
  - `ps4FfmpegHookCompiled` @0x4b8df0: `55 48 89 e5 31 c0 5d c3` → `xor eax,eax; ret` → **false**.
  - `createPs4FfmpegDecodeHook` @0x4b8e00: `55 48 89 e5 48 89 f8 48 c7 07 00 00 00 00 5d c3` → writes null.
  - `ps4OpenH264HookCompiled` @0x4b8e10: `55 48 89 e5 31 c0 5d c3` → **false**.
  - `createPs4OpenH264DecodeHook` @0x4b8e20: same null-returning stub.
  - `queryPs4VideoBackendAvailability` @0x4b7a20 sets softwareFfmpeg/softwareOpenH264/hardwareVideodec2/avPlayer all false (`movb $0x0,0x2(%rbx)` / `0x3(%rbx)` plus the two `call` results false). The ELF does contain both literal message branches, which is why string presence alone is misleading; disassembly is decisive.

### 5. Startup fail-fast chain (host source)

`src/ps4_app/ps4_entry.cpp`: sets `engine_config.allow_missing_assets=false`, calls `facade.start(ports)` then `engine.initialize(&engine_error)`; on failure logs `ps4_app: runtime engine initialize failed: …`, shuts down, `return 1`. `src/ps4_app/runtime_engine.cpp`: `initialize()` requires asset registry mount, fonts/texture library, UI catalog & `p18_flow_bindings.json`, `story_bundle.json`, audio manifest, and `video manifest` (would fail-start if stale manifest were structurally invalid; the stale 1df0c144 manifest is structurally self-consistent so it loads), then `start()` → `run_boot_to_title()` → `run_boot_slice()`; `!boot_result.ok` fails start. So in the interim package the missing `blueprint_probe.json` makes boot-slice return `AssetMissing: Boot.umap` at tick 1, initialize/start fails, and the PS4 entry exits with code 1. This is consistent with the user's "crash error" report but the exact console error/telemetry text was not captured on PS4.

### 6. Original-vs-port boot prerequisite matrix

| # | Original boot prerequisite (verified evidence) | Canonical `c1d9a22a` port state | Verdict |
|---|---|---|---|
| 1 | Exe engine/RHI/shader startup: `PreInitPreStartupScreen` 0x7552b00 → `RHIInit` 0x7553608 → `CompileGlobalShaderMap` 0x75537c8; Boot.Boot map | PS4 entry + GNM renderer (`render_ps4_gnm=ON`); 7 GNM shader blobs in `assets/shaders/`; eboot shader path clean `/app0/assets/shaders` | PASS static/data; console execution PENDING |
| 2 | Boot assets: `Boot.umap`, `BP_GameMode_Boot`, `BP_PlayerController_Boot`, `WB_Boot`, `WB_LanguageSelect`, `WB_Title`, `WB_Title_Logo`, `WB_Setting`, `CS_Title_NewGame/Continue/Settings/Exit` (all 12 in original utoc, offsets verified) | `boot_config.json` requires 12/12; canonical has pinned `blueprint_probe.json` (Boot.umap Boot_C exports 23 + BP_*), `title.json` (4/4 CS_Title_*), 5 widget layout JSONs; boot-slice loads 12/12 and reports 12/12 | PASS host model (metadata projection of original cooked assets; not actual .uasset loading on console) |
| 3 | Boot notice `SYS_ATTENTION_010`/`SYS_ATTENTION_020` in 15 languages (DA_LocalizeTextData_UI) | `boot_config.json` notice_text matches original EN text and 15-language count; boot-slice displays notice (`boot_notice` state) | PASS |
| 4 | Localized boot logo MP4 EN/JP/SC: 1920x1080 H.264 High@L4.2 24fps 973f 40.541667s AAC-LC 48k stereo, played via `GetLocalizedLogoMovie`/`OnLogoMovieFinished`/`LogoMediaPlayer` (ElectraPlayer) before title | Canonical uroot ships 3 re-encoded **1280x720 High@L4.0** movies (`6badd1bab2…`/`a72717add2…`/`bf4044890a…`), manifest `370f53cf` 85/85 valid; boot-slice only verifies inventory+boot_config metadata and advances a deterministic timer (`payload_present=false`, `logo.played=true`); `RuntimeEngine` boot flow never calls `video_service->preload()/play()`; canonical ELF has both software decoders compiled out (`ps4OpenH264HookCompiled=false`, `ps4FfmpegHookCompiled=false`) and no hardware/AvPlayer backend enabled | **MISMATCH / BLOCKED for real PS4 playback** (and 1080p→720p fidelity downgrade) |
| 5 | First-run language select (`ShowFirstLanguageSelectIfNeeded`/`NeedsFirstLanguageSelect`, `WB_LanguageSelect`) → `WB_Title` with 4 title scripts | boot-slice enters `language_select` then `title`, 4 CS_Title_* scripts loaded, UI screens/layouts present; title labels from `title.json` | PASS host model; console PENDING |
| 6 | Save: MySaveModule `SaveGames/%s.sav`, `HasPlayedBootFlow` | boot-slice `save_mode=persistence`, `save_writes=2`, `save_recovered=false`; persistence runtime present in `RuntimeEngine` | PASS host model; console PENDING |
| 7 | RHI/shaders render original content at boot | Host boot-slice checks model/state/data only; no PS4 frame capture; boot logo frames not decoded/uploaded | BLOCKED console evidence |

### 7. Mismatch / blocker register

- **MISMATCH-1 (boot media, high):** boot logo MP4 cannot be decoded/played on PS4 with the canonical ELF + current `RuntimeEngine` wiring; boot-slice's `logo_played=true` is a deterministic timer with `payload_present=false`, not playback of the MP4. Original boot requires playing the localized 40.54 s logo before title.
- **MISMATCH-2 (fidelity, medium):** every one of the 85 videos, including the 3 boot logos, is re-encoded from 1080p High@L4.2 / 1440p Main@L5.0 sources to 1280x720 High@L4.0 (logos 83.7/83.7/53.9 MB → 20.6/20.7/20.2 MB). Original `video_inventory` recommended keeping the 1080p logos via remux/copy.
- **MISMATCH-3 (source/package inconsistency, medium):** tracked `analysis/video/prepared_movies_manifest.json` on main/clean `5ad3c14a` is stale `1df0c144…`; canonical package correctly carries regenerated `370f53cf…`. Stale manifest doesn't break boot-slice but misdeclares 19/85 entries vs actual payloads if shipped.
- **MINOR:** canonical eboot retains the 1× build-host path string `C:/dgps4-a30/work/p93_a44_final_p95p87/out/drunken_goddess.elf` (not present in clean ELF `a1b86d9f…`); cosmetic provenance, not a runtime input.
- **BLOCKED (console verification, high):** canonical `c1d9a22a` has not been run on PS4; no console log/error screen captured; exact user crash-error message not mapped. Host proof establishes the missing-pin root cause and its fix, not console closure.
- **NOTE:** boot-slice "assets loaded 12/12" means JSON metadata records for the 12 original boot assets were found in the pinned recovered-data files; it does not deserialize `.uasset`/`.umap` payloads or render GNM frames.

## Changes

Added under `agent-39/help-par01` (no source/game/raw media changes; no original binaries committed):

- `reports/helpers/par01-agent-39.md` (this report)
- `reports/evidence/par01/agent39/original_boot_needs.json` (26,116 B, sha256 prefix `20fdca6290313de1`) — original artifact hashes, 185 exe offsets, 25 utoc offsets, 12/12 required assets, 85/85 pak movie payload verifications, 3 logo specs, notice text checks.
- `reports/evidence/par01/agent39/pkg_bootslice_parity.json` (48,610 B, sha256 prefix `49aa10300b0d7af8`) — fresh download hashes, PkgTool validate/list/extract counts, uroot diff, boot-slice run summaries (9 runs + canonical assets), CLI/golden hashes.
- `reports/evidence/par01/agent39/elf_manifest_parity.json` (21,693 B, sha256 prefix `9f10a725eed0f187`) — canonical vs interim manifest parity incl. all 19 interim mismatches and logo rows; ELF/eboot hashes, token scans, canonical decoder function byte checks, canonical build-info fields.
- `reports/evidence/par01/agent39/scripts/` — `original_boot_verify.py` (`afc49e13318af7fd`), `uroot_compare.py` (`0b5be1ee7852dd17`), `manifest_vs_original.py` (`93a8dcf830804187`), `build_parity_evidence.py` (`4120458915173bb4`).

## Verification

All checks below were executed in this session on `C:\dgps4-a39`; host/tool outputs are real, no console hardware was used.

```powershell
# original cache evidence
python repo\tools\verify_boot_evidence.py --original C:\dgps4-cache\original
# -> PASS checks: 366 ; OK: all recorded evidence offsets/hashes verified against original artifacts

python work\p01b_a39\tools\original_boot_verify.py --out D:\p01b_a39\analysis\original_boot_needs.json
# -> exe strings matched: 185 / 185 encs: {'ascii': 142, 'utf-16-le': 43} mism: 0
# -> utoc strings matched: 25 / 25 mism: 0
# -> required assets in utoc evidence: 12 / 12 missing: []
# -> artifacts match: {'executable': True, 'main_pak': True, 'main_utoc': True, 'main_ucas': True, 'global_utoc': True, 'global_ucas': True}
# -> movies verified from pak: 85 / 85
# -> logo: EN 83715183 3fa300817f7a True True 1920 1080 High 4.2 ; JP 83685215 d71372d4e483 True True ; SC 53918832 a9d4badb1d4d True True
# -> notice: heading/body SYS_ATTENTION_010/020 match b18 & boot_config, 15 languages each

# fresh package downloads (gofile) -> sha256 checked in script output
# canonical 2784952320 c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755
# interim   2783248384 6c41166548b9588d84bfcf3a9a592ccc409105c2f79b61a75a0a0b7dec343191
# PkgTool pkg_validate: 28 OK / 0 FAIL (both); pkg_extract: 422 vs 419 files

python work\p01b_a39\tools\uroot_compare.py --canon-uroot D:\p01b_a39\uroot_canon_extract\uroot --interim-uroot D:\p01b_a39\uroot_interim_extract\uroot --out-dir D:\p01b_a39\analysis
# -> only_canonical = 3 boot pins; only_interim = []; changed = 3x prepared_movies_manifest + eboot.bin

python work\p01b_a39\tools\manifest_vs_original.py --canon-uroot D:\p01b_a39\uroot_canon_extract\uroot --interim-uroot D:\p01b_a39\uroot_interim_extract\uroot --out D:\p01b_a39\analysis\manifest_vs_actual.json
# -> canonical: 85/85 outputs match actual, 85/85 inputs match original inventory, transcode 85, pack a670e088
# -> interim:   66/85 outputs match actual, 19 mismatches, inputs 85/85 match inventory, copy 18 + remux 1 + transcode 66

# boot-slice CLI runs (host binary built from clean source 5ad3c14a)
work\p93_build39\bin\dg_boot_slice_cli.exe --repo-root D:\p01b_a39\uroot_canon_extract\uroot --output-dir ... --fresh --max-ticks 12000 --verify-golden work\src_5ad3c14a\tests\bootslice\golden\boot_slice_golden.txt
# -> RC=0 ok=true reached_title=true ticks=2482 trace_hash=f476557f2ade1144 assets_loaded=12/12 golden_verified=319 keys
work\p93_build39\bin\dg_boot_slice_cli.exe --repo-root D:\p01b_a39\uroot_interim_extract\uroot --output-dir ... --fresh --max-ticks 12000
# -> RC=1 ok=false reached_title=false ticks=1 trace_hash=8aa089cfd8f274bd assets_loaded=0/12 error_code=AssetMissing error=AssetMissing: missing asset: Boot.umap
# add-back control (interim uroot + 3 canonical pins): RC=0 ticks=2482 trace_hash=f476557f2ade1144 assets 12/12
# negative controls (canonical uroot minus each pin): all fail (see table in section 3); stale-manifest swap: RC=0 ticks=2482 trace_hash=f476557f2ade1144

# ELF/eboot byte checks + static disassembly
objdump -d --start-address=0x4b8df0 --stop-address=0x4b8e30 work\p93_a39\drunken_goddess.elf
# -> ps4FfmpegHookCompiled and ps4OpenH264HookCompiled each end in xor eax,eax; ret; both create*Hook functions store null
python work\p01b_a39\tools\build_parity_evidence.py
# -> canonical raw ELF a1b86d9f: 0x Program Files/Git, 1x clean /app0/assets/shaders ; interim raw ELF d6942f9a: 1x C:/Program Files/Git/app0/assets/shaders
# -> canonical/interim eboot.bin tokens match their ELFs (canonical 38ff5b9e clean ; interim 7922a2a2 mangled)
# -> canonical video backend function bytes match expected stubs (all 4 match True)
```

Evidence JSON hashes: `original_boot_needs.json 20fdca6290313de1…`, `pkg_bootslice_parity.json 49aa10300b0d7af8…`, `elf_manifest_parity.json 9f10a725eed0f187…`.

## Handoff / Next steps

1. **Console closure (owner agent-3 / P01-B peers a13/a18 / release gate):** run canonical `c1d9a22a` on PS4 and capture the error/log (`telemetry.log`/klog/stdout); only that can close the user-reported crash error. If it crashes, the fail-fast points to check are `runtime engine initialize failed:` / `runtime engine start failed:` / `video_service` / `init` logs; interim's host failure is `AssetMissing: Boot.umap` (tick 1).
2. **Boot logo playback gap (real blocker for faithful boot):** enable a PS4 decode backend (`-DDG_VIDEO_ENABLE_OPENH264=ON` with bundled OpenH264, or FFmpeg/HW once public ABI allows), wire `RuntimeEngine` boot-logo state to `video_service->preload()/play()` with output upload, and verify the 3 logo variants on PS4. At minimum remux the 3 1080p logos (`-c copy -movflags +faststart`, original recommendation) instead of downscaling to 720p; treat the other 82 720p transcodes as a separate fidelity decision.
3. **Manifest hygiene:** regenerate `analysis/video/prepared_movies_manifest.json` in source or stop tracking the stale `1df0c144` copy so clean builds cannot ship a manifest inconsistent with the uniform720 payloads (canonical package already uses `370f53cf`).
4. **Strengthen boot proof:** make boot-slice verify actual movie payload presence/hash (or run a host MP4 decode check) instead of `payload_present=false`, and add a PS4 frame capture of boot notice/logo/title to satisfy row P01-E/console gates.
5. **P01-B closure:** host/package root-cause fix is verified and reported (`PASS host`); console retest of canonical is the remaining gate (`BLOCKED console`), plus MISMATCH-1/2/3 above for the owner's consolidated `reports/tasks/par01.md`.
