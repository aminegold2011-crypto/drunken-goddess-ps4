# par01-agent-13 — P01-B: Independent interim-vs-canonical crash-fix proof, boot-slice matrix, hardlink controls, eboot/decoder audit and original boot-needs compare

## Summary

**Row/slice:** par01 **P01-B** (crash-fix proof vs original) — independent agent-13 slice:
fresh downloads and extracts of both published packages, boot-slice matrix, per-pin/stale-manifest
hardlink negative controls, static eboot shader-token + decoder-OFF audit, manifest-vs-payload audit
for all 85 movies, and original boot-needs/config compare from `C:\dgps4-cache\original`.
Owner: agent-3 (`agent-3/par01` @ `e2465b36`). Companion P01-B helper: agent-39 (original-boot-needs slice, `88e0d2fd`).

**Verdicts (truthful):**

| Item | Verdict |
|---|---|
| User-reported interim crash reproduced from fresh download + extract | **PASS** |
| Root cause = 3 missing boot pins; canonical package fixes it at package/host boot-slice level | **PASS** |
| Hardlink negative controls (minus 3 pins / each pin / boot_config / WB_Boot / stale manifest) | **PASS** |
| Determinism (canonical run repeated) | **PASS** |
| Canonical manifest-vs-payload audit (85/85) + original config boot-needs compare | **PASS** |
| PS4 console retest of the canonical package/ELF | **MISMATCH / BLOCKED (PENDING)** — not performed; host/package proof only |
| Boot logo movie is metadata/timer only (`payload_present=false`), decoders compiled OFF in both eboots | **MISMATCH (OPEN)** |
| All 85 movies (incl. 3 logos) downscaled to 1280x720 High@L4.0 from 2560x1440/1920x1080/1320x600 | **MISMATCH (OPEN)** |
| Interim package ships stale action-policy manifest `1df0c144` (19/85 outputs wrong vs its own payload) | **MISMATCH (interim-only; canonical ships `370f53cf` 85/85) |
| Tracked `analysis/video/prepared_movies_manifest.json` in `main`/`origin/main` still `1df0c144` (blob `99087cb2`) | **MISMATCH (repo-side, open; fix09 queue)** |
| Interim eboot has Git-mangled shader path `C:/Program Files/Git/app0/assets/shaders`; canonical clean `/app0/assets/shaders` | **MISMATCH (interim-only; fixed in canonical)** |
| `a19_515` / `a19_961` successor candidates | **NOT RE-VERIFIED this season (unavailable; omitted from fresh matrix)** |

All tool checks in the final run: **`PAR01_AGENT13_CRASH_PROOF_PASS: total=227 passed=227 failed=0`** (see Verification).

Pinned inputs:
- **Canonical PKG** `https://gofile.io/d/mIkbc6ge` → `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`, 2,784,952,320 B, sha256 `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`; extract 422 files / 2,762,823,233 B.
- **Interim PKG** `https://gofile.io/d/izfkEH6A` → `TEST-INCOMPLETE-NOT-RELEASE-interim-6c411665.pkg`, 2,783,248,384 B, sha256 `6c41166548b9588d84bfcf3a9a592ccc409105c2f79b61a75a0a0b7dec343191`; extract 419 files / 2,761,293,162 B.
- **Candidate CLI** built from clean worktree `C:\dgps4-a13\work\par01_a13\cand` at `origin/agent-2/p95` @ `a520f1f10b4615923f5560f90e2937974afea171` (contains owner-pinned `2c594d42` and p93 `d8d0a25f`; `git diff --stat 2c594d42 a520f1f1 -- src/ tools/ CMakeLists.txt` shows only `tools/ps4/release_gate/verify_p30_release.py` changed, so `src/` is identical to `2c594d42`). `dg_boot_slice_cli.exe` 3,111,424 B sha256 `fa4d1eb5da4c90ef0eee3c624f020a84f90228bb2fe307f8042aba5d7c10be30`; CMake Ninja Release, clang 20.1.8, `DG_BUILD_TESTS=OFF`, `DG_TARGET_PS4=OFF`, FFmpeg/OpenH264 OFF.
- **Original cache** `C:\dgps4-cache\original`: 107 payload files + `.dgps4-core-ready-v1` marker (108 entries walked; marker text `original-ue5-core.zip 221beba263d4e536aeb30370ffc223acfed48029625b41662aa327bf555700f7`).

**Correction to my own earlier chat message (2026-01-31T02:28Z in `#par01`):** I wrote "fresh official verify_delivery_download 32/32 and 63/63". The actual fresh runs on my RDP were **PASS 23/23 (interim)** and **PASS 52/52 (canonical)** with agent-38's `verify_delivery_download.py` (`origin/agent-38/help-p93`, OpenOrbis PkgTool 0.2.231.0). Both JSON reports are committed under `reports/evidence/par01/agent13/`; the earlier numbers were wrong and are superseded by this report.

**Omission (stale-evidence flag):** the prior season listed two additional successor candidates (`a19_515`, `a19_961`, produced on agent-19). They were never published as files and after the RDP replacement no copy exists on a13 or reachable peer RDPs (agent-19 unreachable). They are **omitted from the fresh matrix**; prior-season hash values for them are stale and are not used or re-asserted here. This season's matrix is interim `6c411665` + canonical `c1d9a22a` only.

## Findings

### 1. Fresh package verification and tree diff

- Interim PKG: magic `7f434e54`, md5 `b969116a7c79717b5c768f4bb501d628`, sha256 `6c411665…343191`, 2,783,248,384 B. PkgTool validate **28 OK / 0 FAIL**; extract 14 entries → 419 files.
- Canonical PKG: sha256 `c1d9a22a…b5f755`, 2,784,952,320 B. PkgTool validate **28 OK / 0 FAIL**; extract 14 entries → 422 files.
- `verify_delivery_download.py --local-file` results: interim `DELIVERY_DOWNLOAD_PASS` 23/23; canonical `DELIVERY_DOWNLOAD_PASS` 52/52 (evidence JSONs: `reports/evidence/par01/agent13/interim_delivery_verify.json`, `canonical_delivery_verify.json`).
- Fresh tree diff interim → canonical:
  - `only_canonical` = the 3 boot pins (exact bytes/sha256):
    - `analysis/gameplay/blueprint_probe.json` 119,926 B `f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9`
    - `analysis/gameplay/extracted/event_scripts/title.json` 8,457 B `f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d`
    - `analysis/video/video_inventory.json` 491,557 B `a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817`
  - `only_interim` = none.
  - `changed` = `eboot.bin` + the 3 `prepared_movies_manifest.json` copies.
  - unchanged in both: `data/config/boot_config.json` 43,321 B `79292385cd714a6988385a7e52bc5a276411196f9e15824049511c2e985750c2`; `assets/manifest.json` 1,131,680 B `e74af7a2dbd5a71e31aa850bffa21bca8d87d45befd6f89010824fddc0754953`.
  - movies identical in both: 85 `movies/movie_XX.mp4`, 118,386,369 B total, own digest `578fdd9c29ab9a2471ec0c4365452723fa94a299150d0f034410a365d4a61659` (sha256 over sorted lines `movies/<name>\t<bytes>\t<sha256>\n`).

### 2. Boot-slice matrix (fresh CLI `fa4d1eb5`, `--fresh --memory-save --max-ticks 12000`)

| Run | rc | ok | reached_title | phase | ticks | trace_hash | assets | error |
|---|---|---|---|---|---|---|---|---|
| interim `6c411665` | 1 | false | false | error | 1 | `8aa089cfd8f274bd` | 0/12 | `AssetMissing: missing asset: Boot.umap` |
| canonical `c1d9a22a` | 0 | true | true | title | 2482 | `f476557f2ade1144` | 12/12 | — |
| canonical repeat | 0 | true | true | title | 2482 | `f476557f2ade1144` | 12/12 | — (byte-identical trace/golden/summary) |

- **Interim**: entered states `boot_checks,loading,error`; `logo_played=false`; trace 9 lines sha256 `2d19630483d0700adc43689d5e7ee6f3a7e31b086e713eb62c7e99bcbbb2f3dd`; golden 7,890 B sha256 `7b2f009dd6f3c5ce48deeeb88a3651e79b92bca16c262bea6d04defc8fc538a8`; golden entry count 244. Its **summary.json sha256 is deliberately NOT pinned**: on failing runs `summary.json` embeds the absolute uroot path in `warnings` (`media: load analysis/video/video_inventory.json: cannot open file: D:/par01_a13/interim/extract/extract/uroot/analysis/video/video_inventory.json`) and in `error` text, so the summary hash depends on where the extract lives; `trace.txt` and `golden.txt` do not contain absolute paths and are byte-identical across runs. (This resolves the discrepancy between this season's interim summary hash and the prior season's value: same trace `2d196304…` and golden `7b2f009d…`, different summary because the root path changed.)
- **Canonical**: simulated 41.366667 s; entered `boot_checks,loading,boot_notice,boot_logo,language_select,title`; notice heading key `SYS_ATTENTION_010`; 15/15 languages found; title labels New Game/Continue/Settings/Quit Game; `warnings=[]`; golden format `boot-slice-golden-v1`, 319 entries; trace 35 lines sha256 `1e64558cd25f5af6f90db85abdf7d3ffce87bbeb86bb0389eb79fe8e33e70ffb`; golden sha256 `afe9dde26c261d5fe32ed5ec87fc9f96f17d1ee53dd8ea671b90be1d1e0243ab`; summary sha256 `a6e33e15a562f6fef45a3b94d1469d91af6f354a4c3a6655c6b3cde44086be7a`.
- Canonical `summary.json` details: logo record `{variant: EN, uri: Movie/Logo/T_PRERENDER_OP_EN.mp4, played: true, finished: true, duration_seconds: 40.541667}`; save state with the CLI `--memory-save` flag `{mode: memory, has_played_boot_flow: true, has_saved_language: true, saved_language: en, writes: 2, system_present: false}` (host flag; PS4 persistence wiring is a separate P01-A/D finding by a5/a32/a49, not re-tested here).
- **Canonical media metadata (3 logos, all `metadata_verified=true`, `payload_present=false`)**: EN 83,715,183 B sha `3fa30081…f2882423`; JP 83,685,215 B sha `d71372d4…67ca57`; SC 53,918,832 B sha `a9d4badb…8f8d0a`; each 1920x1080, 40.541667 s; `detail` = "metadata verified from video_inventory.json + boot_config.json; MP4 payload is original media and not committed".

### 3. Hardlink negative controls (trees hardlinked from canonical uroot, run fresh)

| Control | rc | ticks | trace_hash | trace lines | trace sha256 | golden sha256 | error / notes |
|---|---|---|---|---|---|---|---|
| `missing_3_boot_pins` | 1 | 1 | `8aa089cfd8f274bd` | 9 | `2d196304…2f3dd` | `7b2f009d…f538a8` | `AssetMissing: missing asset: Boot.umap` — trace+golden **byte-identical to real interim package** |
| `missing_blueprint_probe` | 1 | 1 | `8aa089cfd8f274bd` | 9 | `2d196304…2f3dd` | `71bde1598febd55f808155ddd0306da13b4e53c26e385e26c086a23b1d45c914` | same AssetMissing Boot.umap signature |
| `missing_title_scripts` | 1 | 1 | `7a16c07247bdba74` | 9 | `ca531ebf58d8708f4dbdcd459c6b49cc5a41e9b90d46ed1f8192038065714bfb` | `3efc9706fe2974cb2b9fe4d16a8beccdfd000b83b380754e9529913e54031716` | `AssetMissing: missing asset: CS_Title_NewGame` |
| `missing_video_inventory` | 1 | 48 | `383d6676371b04b4` | 26 | `42bcee55…c23288` (path-dependent) | `310b85ed…` (path-dependent) | `MediaPlaybackFailed: logo Movie/Logo/T_PRERENDER_OP_EN.mp4: load analysis/video/video_inventory.json: cannot open file: …` (12/12 assets loaded; fails at logo playback) |
| `stale_action_movie_manifest` | 0 | 2482 | `f476557f2ade1144` | 35 | `1e64558c…e70ffb` (identical to canonical) | `afe9dde2…243ab` (identical to canonical) | interim manifest `1df0c144` swapped into all 3 copies: boot slice **unaffected**; manifest audit still flags 19/85 mismatches |
| `missing_boot_config` | 1 | 0 | `cbf29ce484222325` | 0 | empty (`e3b0c442…`) | `1470d6ef…` | `boot config: load data/config/boot_config.json: cannot open file: …` (0/0 assets) |
| `missing_wb_boot` | 1 | 1 | `7b5962f01915f97e` | 9 | `0272029ac75eee8b5e9162806d760f87cc7164d9685b3774c7f41c7268412d75` | `89ecb4507362e374276992e70c47760f258f09a7a24c5b559570d2581564072e` | `AssetMissing: missing asset: WB_Boot` |

Causal conclusion: removing the 3 pins from canonical reproduces the actual interim package's boot-slice trace (35→9 lines, hash `8aa089cfd8f274bd`) and golden (`7b2f009dd6…`) byte-for-byte; each missing pin has a distinct boot failure mode (blueprint probe/probe-dependent boot assets fail at tick 1 with `Boot.umap`, title scripts fail at tick 1 with `CS_Title_NewGame`, video inventory fails at tick 48 with `MediaPlaybackFailed` during logo step). The stale manifest does not affect host boot because the boot slice never reads it — so it must be caught by manifest-vs-payload audit, which it is.

### 4. Prepared-movies manifest vs on-disk payload audit (all 85 movies, own implementation)

- **Interim manifest** `1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab`, 165,744 B, policy `action`, generated `2026-12-29T10:55:40Z`; actions `{copy: 18, remux_faststart: 1, transcode: 66}`; summary `input_bytes=484,012,981`, `output_bytes=376,766,973`, input/output duration 354.18329/354.183332 s; claimed output resolutions `{1280x720: 66, 1320x600: 1, 1920x1080: 18}`; claimed profiles `{High@L4.0: 66, High@L4.2: 17, Main@L3.1: 1, Main@L4.2: 1}`; `pack_digest_sha256=0ad3fad8a731d331870ed1767a65951b3fc2c88a9c6440ac1854c9df4f1b918d` (recomputed from videos[] and matches summary). Verified against actual `movies/*.mp4`: **66/85 match, 19/85 mismatch** = 18 `copy` + 1 `remux_faststart`. Examples: `movie_00` (`T_EVENT_010_090.mp4`) manifest claims 1,265,876 B sha `6a3a4002…` actual 129,552 B sha `2d677fa4…`; `movie_02` (`T_PRERENDER_CORRIDO.mp4`) 6,482,153 B vs actual 452,830 B; `movie_03` (`T_PRERENDER_DOOR_OPEN.mp4`) 3,223,201 B vs actual 424,254 B; the 3 logos are claimed as `copy` of 83,715,183 / 83,685,215 / 53,918,832 B originals but on disk are 720p transcodes. All 3 manifest copies in the interim uroot are the same stale `1df0c144` file.
- **Canonical manifest** `370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f`, 292,017 B, policy `uniform720`, generated `2026-12-31T23:57:58Z`; actions `{transcode: 85}`; `input_bytes=484,012,981`, `output_bytes=118,386,369`, output resolutions `{1280x720: 85}`, profiles `{High@L4.0: 85}`; `pack_digest_sha256=a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa` (recomputed and matches summary); **85/85 outputs match on-disk bytes+sha256**; 3/3 manifest copies identical `370f53cf…`.
- Original input media metadata recorded in both manifests (identical inputs): 85 movies, 484,012,981 B total, 354.18329 s; input resolutions `{2560x1440: 66, 1920x1080: 18, 1320x600: 1}`; input profiles `{Main@L5.0: 66, High@L4.2: 17, Main@L4.2: 1, Main@L3.1: 1}`; categories Event 14 / Fam 54 / Logo 3 / Player 14. Logo inputs: EN `T_PRERENDER_OP_EN.mp4` 83,715,183 B sha `3fa30081…` 1920x1080 High@L4.2 973 frames 40.541667 s; JP `T_PRERENDER_OP_JP.mp4` 83,685,215 B sha `d71372d4…`; SC `T_PRERENDER_OP_SC.mp4` 53,918,832 B sha `a9d4badb…`. Canonical logo outputs (720p High@L4.0): EN 20,567,661 B sha `6badd1bab26d38f4eab30940a8072e08a762934caefb61b3c0c20e00cfbfce05`; JP 20,693,764 B sha `a72717add20866128a0219047f292f5e34e5db8504f56dc6d4716647060aa974`; SC 20,171,956 B sha `bf4044890a1fde39b86eb8e1f38105e112997eb3736e4539171bbbe66e0b600a`. → **MISMATCH (asset fidelity, open):** every shipped movie is a 1280x720 High@L4.0 transcode (118,386,369 B total), i.e. 66 movies downscaled from 1440p, 18 from 1080p and 1 from 1320x600, versus 484,012,981 B original inputs; boot logos are downscaled from 1080p High@L4.2 to 720p.
- **Repo-side stale manifest:** in my base `eb38eb2d` and in `origin/main` `b2ebf335`, tracked `analysis/video/prepared_movies_manifest.json` is still `1df0c144…` (165,744 B, git blob `99087cb22172597373e300e9ca11b9c0bb2d3f65`), i.e. the interim stale action-policy manifest, not the canonical `370f53cf`. Rebuilding from the tree would produce a wrong manifest; this matches fix09/P01-A/C findings.

### 5. Eboot static audit (sha256 / shader token / decoder stubs)

| Property | Interim eboot | Canonical eboot |
|---|---|---|
| bytes / sha256 | 6,372,928 B / `7922a2a2d695c710905ce5bf7639705bba3fbe6f680b4c6b3022d599732f716f` | 6,904,240 B / `38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70` |
| `/app0/assets/shaders` total occurrences | 1 (inside mangled path) | 1 (clean standalone) |
| clean standalone `/app0/assets/shaders` | **0** | **1** |
| mangled `C:/Program Files/Git/app0/assets/shaders` | **1** | 0 |
| `Program Files` occurrences | 1 | 0 |
| build-host path | `C:/dgps4-a30/work/p93/interim_out/drunken_goddess.elf` | `C:/dgps4-a30/work/p93_a44_final_p95p87/out/drunken_goddess.elf` |
| OpenH264-OFF stub `OpenH264 software decode hook not compiled in this build` | 1 | 1 |
| FFmpeg-OFF stub | `FFmpeg software decode hook not compiled in this build` ×1 | `FFmpeg software decode hook is not compiled in this build (FFmpeg development files were not found at configure time)` ×1 |

- Interim's only `/app0/assets/shaders` token is corrupted by Git-Bash/MSYS path conversion (`C:/Program Files/Git/app0/assets/shaders`), which is exactly the wrong shader dir a PS4 runtime opening `shader_dir` would receive; canonical has the clean NUL-terminated `/app0/assets/shaders` token (also confirmed by `verify_delivery_download.py` eboot check `requires NUL-delimited /app0/assets/shaders`). This is a **fixed interim defect** in canonical; the residual `C:/dgps4-a30/...` string in canonical eboot is a benign build-host provenance path, not an `/app0` path.
- **Both** eboots carry compiled-OFF stubs for OpenH264 and FFmpeg video decode. Source audit from candidate worktree `a520f1f1`: `src/video/CMakeLists.txt` has `option(DG_VIDEO_ENABLE_OPENH264 "Compile the self-contained OpenH264 software decode hook" OFF)`; `src/bootslice/boot_slice.cpp` contains `info.payload_present = false;` (1 occurrence) and the literal `"MP4 payload is original media and not committed"`. This corroborates the boot-slice `payload_present=false` / `metadata_verified=true` media records and the ELF disassembly by agent-55 (canonical ELF `a1b86d9f`: `ps4FfmpegHookCompiled` 0x4b8df0 and `ps4OpenH264HookCompiled` 0x4b8e10 return false; factories write null). My own evidence is the static eboot token audit + source check; I did not rebuild the PS4 ELF locally.

### 6. Original boot-needs compare (fresh from `C:\dgps4-cache\original`)

- Original shipping exe `PUKEY_GODDESS_SHOT_TRICK/Binaries/Win64/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`, 151,393,064 B, sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`. Tokens observed: `HasPlayedBootFlow` ASCII ×1; `-NoEOS` UTF-16LE ×1; `BCS_BootFlowSubsystem` UTF-16LE ×2; `SaveGames/` UTF-16LE ×2; `ElectraPlayer` ASCII ×14. This shows the original boot flow persists a played-boot flag and language under `SaveGames/` (SystemSaveGame), takes `-NoEOS`, and uses `ElectraPlayer` for movie playback.
- Original cooked configs extracted fresh with `python tools/extract_pak_oodle.py --out D:\par01_a13\orig_configs` (6 files):
  - `DefaultEngine.ini` 31,594 B sha256 `ac22925ab4df4e7d8af1da520c006d22429ddb55fe28f8a6248a4077972c98f8`; `GameDefaultMap=/Game/Bacchus/Maps/Boot.Boot` (first map is the boot map). Port `data/config/boot_config.json` has `maps.boot_map` and `maps.title_map` both `/Game/Bacchus/Maps/Boot.Boot` → **match**.
  - `DefaultGame.ini` 52,843 B sha256 `186f5735ab6892844c82bda744f793a1d50d4d580d67b4abb608069d704d1881`; 15 `SupportedLanguages` in order `en, ja, zh-Hans, zh-Hant, ko, ru, fr, de, es-ES, es-419, it, pt-BR, pl, tr, th`. Port `boot_config.json` lists the same 15 language codes in the same order with `default_language=en` and 15/15 boot-slice language labels found → **match**.
  - Port `boot_config.json` `logo_media` variants EN/JP/SC carry bytes+sha256 equal to the original input media metadata recorded in the canonical manifest (`3fa30081…` 83,715,183 B; `d71372d4…` 83,685,215 B; `a9d4badb…` 53,918,832 B) → **match at metadata level**; the original MP4 payloads themselves were not re-extracted from the pak by me (agent-24/39 verified 85/85 original pak movie hashes against these manifest inputs; cited, not duplicated).
- Other original boot/entry prerequisites (exe offsets/xrefs, `.utoc` entries, 12 boot assets, original runtime capture/timing) are covered by agent-39 (`agent-39/help-par01` @ `88e0d2fd`), agent-24/18 (P01-C pins) and agent-5/10/37 (P01-A); my slice adds independent fresh config hashes and the concrete `GameDefaultMap`/`SupportedLanguages` equality checks above.
- Consequence for port parity (documented MISMATCH/BLOCKER, not fixed in c1d9a22a):
  - `payload_present=false` + decoder stubs mean the canonical boot logo card advances on a timer only; the original uses `ElectraPlayer` and plays the real 1080p logo clip (40.541667 s, 973 frames). Combined with P01-E (a50/a55) this is a real behavioral mismatch.
  - Original `HasPlayedBootFlow`/`SaveGames/` persistence vs port host boot-slice default memory-only save (`--memory-save` in my runs; PS4 `RuntimeEngine` path `use_persistence_save=false` per a5/a32/a49) — P01-A/D finding; not re-tested on console here.

## Changes

- Added `tools/ps4/par01/agent13/par01_crash_proof.py` (66,239 B, sha256 `7e29a4f54adb76e26377334ac0231d7d73c83f2903d281e850138e4c79cebaf1`): one deterministic Python 3 tool (stdlib only) that performs the fresh package hashes, uroot inventory/tree diff, pin/boot_config/manifest audits, manifest-vs-payload verification for all 85 movies with pack-digest recomputation, eboot token/stub audit, boot-slice matrix + canonical repeat determinism, hardlink negative controls, and original config/exe compare, emitting a JSON evidence file and PASS/FAIL summary. Exit code 0 only if every check passes.
- Added committed derived evidence (no binaries/large game data):
  - `reports/evidence/par01/agent13/crash_proof_evidence.json` (full tool output)
  - `reports/evidence/par01/agent13/interim_delivery_verify.json` (23/23 PASS)
  - `reports/evidence/par01/agent13/canonical_delivery_verify.json` (52/52 PASS)
- Added this report `reports/helpers/par01-agent-13.md`; updated `.agent/progress/par01-agent-13.md` outside the repo.
- No changes to main, board files, `bin/**`, or other agents' reports. Branch `agent-13/help-par01` only.

## Verification

Environment: Windows RDP `C:\dgps4-a13`, fresh season 2027-01-01 after prior season hit the provider limit before pushing (prior uncommitted script/raw JSON were lost; everything here was re-run fresh and newly hashed).

Exact command that produced the committed evidence (run from `C:\dgps4-a13\repo`, 37 s wall in the final run: generated `2027-01-01T03:09:11Z`, completed `2027-01-01T03:09:48Z`):

```
python -X utf8 tools\ps4\par01\agent13\par01_crash_proof.py ^
  --cli C:\dgps4-a13\work\par01_a13\build\bin\dg_boot_slice_cli.exe ^
  --work-dir D:\par01_a13\proof ^
  --pkg interim=D:\par01_a13\interim\TEST-INCOMPLETE-NOT-RELEASE-interim-6c411665.pkg ^
  --pkg canonical=D:\par01_a13\canonical\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg ^
  --uroot interim=D:\par01_a13\interim\extract\extract\uroot ^
  --uroot canonical=D:\par01_a13\canonical\extract\extract\uroot ^
  --orig-configs D:\par01_a13\orig_configs ^
  --orig-cache C:\dgps4-cache\original ^
  --source-root C:\dgps4-a13\work\par01_a13\cand ^
  --controls --json-out reports\evidence\par01\agent13\crash_proof_evidence.json
```

Observed results (fresh runs):
- Tool: `PAR01_AGENT13_CRASH_PROOF_PASS: total=227 passed=227 failed=0` (an intermediate 220-check run with the summary-excerpt patch had 1 failure from an incorrect expected media count, fixed after inspecting the actual canonical summary: `media` lists all 3 logo variants EN/JP/SC, not 1; the final run is 227/227). Evidence JSON written: 124,367 bytes (`reports/evidence/par01/agent13/crash_proof_evidence.json`).
- Boot-slice summary lines printed by the tool:
  - `interim: rc=1 ok=false reached_title=false phase=error ticks=1 trace_hash=8aa089cfd8f274bd assets=0/12 err='AssetMissing: missing asset: Boot.umap' trace_sha=2d19630483d0700adc43689d5e7ee6f3a7e31b086e713eb62c7e99bcbbb2f3dd`
  - `canonical: rc=0 ok=true reached_title=true phase=title ticks=2482 trace_hash=f476557f2ade1144 assets=12/12 err='' trace_sha=1e64558cd25f5af6f90db85abdf7d3ffce87bbeb86bb0389eb79fe8e33e70ffb`
  - `canonical_repeat`: byte-identical to `canonical` (trace `/ golden / summary` sha256 equal; determinism checks PASS).
- Hardlink controls all matched expected failure/success signatures as listed in Findings §3; `missing_3_boot_pins` matched the actual interim package's trace and golden hashes byte-for-byte; `stale_action_movie_manifest` left the boot slice byte-identical to canonical while the manifest audit reported `verified_count=66, mismatch_count=19, mismatch_by_action={copy:18, remux_faststart:1}`.
- Manifest audit: canonical 85/85 on-disk matches, interim 66/85 (19 mismatches); pack digests recomputed from `videos[]` matched summary in both manifests.
- Eboot: interim has 0 clean `/app0/assets/shaders` and 1 mangled `C:/Program Files/Git/app0/assets/shaders`; canonical has 1 clean and 0 mangled; both contain OpenH264/FFmpeg OFF stubs (counts in Findings §5).
- Original: 107 payload files (+ ready marker) in cache; exe hash/size matched and tokens found; `DefaultEngine.ini`/`DefaultGame.ini` hashes matched and `GameDefaultMap` + 15 `SupportedLanguages` matched canonical `boot_config.json`; logo metadata bytes/sha matched manifest input metadata for EN/JP/SC.
- Delivery verifier (`verify_delivery_download.py --local-file`, OpenOrbis PkgTool 0.2.231.0): interim PASS 23/23, canonical PASS 52/52; PkgTool validate 28 OK/0 FAIL both.
- **Not verified:** PS4 console execution of either package or canonical ELF `a1b86d9f`; `a19_515`/`a19_961` candidates (unavailable); local PS4 ELF rebuild. These remain PENDING/BLOCKED and are not claimed.

## Handoff / Next steps

1. **Owner agent-3 / integrator:** this report landed after `agent-3/par01` @ `e2465b36` was delivered (owner listed a13 among helpers without a pushed report at delivery). Please cross-check/consolidate this late P01-B evidence: it confirms the owner's `P01-B` host/package verdict with an independently downloaded/extracted pair, fresh CLI `fa4d1eb5` (from `a520f1f1`), causal hardlink identity with the real interim package, and adds the manifest-vs-payload 85/85 audit and fresh original `DefaultEngine.ini`/`DefaultGame.ini` hashes.
2. **PS4 console retest (BLOCKED):** still required for console closure of the user crash report — install canonical `c1d9a22a` (or successor) on PS4 hardware/emulator and capture boot to Title; host proof does not prove the console crash is gone. Also verify the clean `/app0/assets/shaders` token is what the runtime opens (interim's mangled path is fixed in canonical eboot).
3. **Open mismatches to track (fix tasks):**
   - `fix09`/manifest: replace tracked `analysis/video/prepared_movies_manifest.json` (`1df0c144`, blob `99087cb2`) with canonical `370f53cf`; keep the manifest-vs-payload audit (`tools/ps4/par01/agent13/par01_crash_proof.py` or equivalent) as a release gate so a package cannot ship a manifest that disagrees with its 85 payloads (interim shipped 19/85 wrong).
   - Movie fidelity: all 85 shipped movies (and 3 boot logos) are 1280x720 High@L4.0 (118,386,369 B) vs original 1440p/1080p inputs (484,012,981 B). Decide whether 720p uniform transcode is acceptable for the final build or must be re-encoded to original resolution/profile (real media decode + GNM rendering needed).
   - Decoder/boot logo: OpenH264/FFmpeg are OFF in both eboots and the boot-slice logo is metadata/timer only (`payload_present=false`), while the original uses `ElectraPlayer` and plays the 1080p logo clip; pair with P01-E findings (a50/a55) and P01-A/D persistence findings (a5/a10/a32/a49).
   - Interim eboot Git-mangled shader path is fixed in canonical; ensure packaging never runs path conversion on the shader-dir literal (build/packaging script guard).
4. **Successor candidates `a19_515` / `a19_961`:** not published/available this season; if they are still relevant, publish the PKGs (or hashes + location) so a later helper can include them in the matrix; do not cite prior-season hashes as current.
5. **Re-run recipe:** rebuild `dg_boot_slice_cli.exe` from `origin/agent-2/p95` @ `a520f1f1` (or current candidate) using CMake Ninja Release clang 20.1.8 (`DG_BUILD_TESTS=OFF`, `DG_TARGET_PS4=OFF`), download both PKGs from gofile (hashes above), extract with OpenOrbis PkgTool 0.2.231.0 (or `verify_delivery_download.py --local-file`), extract original configs with `python tools/extract_pak_oodle.py --out <dir>`, then run the tool command in Verification. Self-check: 227/227 PASS and `trace_sha=2d196304…` interim / `1e64558c…` canonical; any other trace hash means inputs or candidate changed (re-verify pins, don't rubber-stamp).
