# par01 — Original-vs-port parity: boot, entry, crash & runtime wiring

## Summary

Owner report for parity track **par01** (rows **P01-A..P01-E**), comparing the original
UE5.8 Windows shipping build (`C:\dgps4-cache\original`) against the current PS4
port candidate. This track is an audit: it changes no gameplay/runtime source; it
consolidates real original-vs-port evidence from 8 delivered helper reports plus
independent owner re-verification (fresh gofile download, PkgTool validate/extract,
hash checks, boot-slice positives/negatives, and a host `RuntimeEngine` first-frame
probe).

**Candidate / artifact pins**

- Canonical PS4 package: `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`, 2,784,952,320 B,
  sha256 `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`
  (gofile `https://gofile.io/d/mIkbc6ge`; re-downloaded and verified fresh by owner).
  Embedded ELF `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7`
  (8,561,560 B); `eboot.bin` `38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70`
  (6,904,240 B); extracted `/app0` uroot 422 files, 2,762,823,233 B.
- Candidate source: `origin/agent-2/p95` @ `a520f1f10b4615923f5560f90e2937974afea171`
  (supersedes `2c594d427ecd8ce812937b0572227aa940326d69`; diff touches only
  docs/scripts/tests/tools, not `src/`, `data/`, or `analysis/`) and
  `origin/agent-51/p93` @ `d8d0a25f634d0058f6997891dc3a73ffde1f6945`.
  `origin/main` is stale @ `eb38eb2d671d5b76367386ca4295f88bed61cb78` and lacks
  `RuntimeEngine`. Canonical build source pin: `5ad3c14af19980e608cbaf7f840f82773c52d967`.
- Original reference: shipping exe 151,393,064 B
  `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`; launcher
  736,048 B `dfbaba08...`; pak 592,471,391 B `5ce71aed...`; ucas 390,163,568 B
  `03a5b87e...`; utoc 849,459 B `6a4290fe...`; `global.ucas` 3,485,872 B
  `40c9c3bb...`; `global.utoc` 842 B `df13f8e8...`; 108 cache files.
- Interim TEST-ONLY package (user crash report): `TEST-INCOMPLETE-NOT-RELEASE-interim-6c411665.pkg`,
  2,783,248,384 B, sha256 `6c41166548b9588d84bfcf3a9a592ccc409105c2f79b61a75a0a0b7dec343191`,
  gofile `https://gofile.io/d/izfkEH6A`. It is superseded and must not be shipped.

**Row verdicts (truthful)**

| Row | Host / evidence verdict | PS4 console verdict |
|---|---|---|
| P01-A Boot/entry requirements vs `/app0`, launch args, `RuntimeEngine` wiring | **PASS** for `/app0` input completeness + fail-fast/start wiring; **MISMATCH** for launch switches, save path/persistence, default viewport, duplicate movies, manifest resolution order, synchronous boot flow; language default **UNPROVEN** | **BLOCKED** (no console) |
| P01-B Crash-fix proof vs original | **PASS (host/package)**: interim crash root cause reproduced and closed by 3 missing boot pins; canonical passes; **MISMATCH** for boot-logo video (720p transcode, no decoder on ELF) | **BLOCKED**: user crash on PS4 not yet verified on hardware |
| P01-C Boot pins + 321-extra staging + negative control | **PASS (host)** with caveat: 3 pins exact and regenerable, 321/321 extras exact, negative controls fail as expected; **MISMATCH** for stale tracked movies manifest (`1df0c144` vs `370f53cf`) | **PENDING** |
| P01-D Entry wiring trace | **PASS (host)** for composition/telemetry/fail-fast; original exe entry chain captured; **MISMATCH/BLOCKER** for duplicate dgpack mount (~4.55 GiB), first presented frame = Title / sync boot, memory-only boot save, metadata-only logo, language hard-pin `en`, no crash handler, doc drifts, packaging allowlist gap | **BLOCKED** |
| P01-E Startup to first frame | **MISMATCH**: original first visible frame = interactive Language Select -> Legal Notice (ENTER) -> white Alliance Arts splash -> logo video card (Skip) -> Title; port runs synchronous headless notice/logo/language/title in 41.37 simulated s with auto-advance/auto-confirm, no splash, metadata-only logo, and first rendered frame = `loading` (`dg_runtime`) or `Title` (`RuntimeEngine`) | **BLOCKED** |

No row is console-PASS. The user-reported PS4 crash fix (canonical `c1d9a22a`) is
host/package-proven, **not** console-verified; console closure remains an explicit
blocker until a physical PS4 run of the canonical package (or its successor with the
fixes below) is captured.

## Findings

### Helper coverage

Delivered helper reports (each on its own branch, not merged here; report path
`reports/helpers/par01-agent-<N>.md`):

| Agent | Branch commit | Row | Key contribution |
|---|---|---|---|
| a37 | `agent-37/help-par01` `1da36207` | P01-A | `/app0` input inventory (10/10 packs, 47/47 atlas, 85/85 movies, 2681 manifest entries), host `RuntimeEngine` probe, launch-switch/save/viewport/duplicate/manifest-order/sync-boot mismatches |
| a5 | `agent-5/help-par01` `ccff839a` | P01-A | 364-read `/app0` input closure (0 missing), original contract scan (entry `0x67cb628`, pak 4,633 entries/85 movies, `global.ucas` boot symbols), 118.97 MB duplicates, 64 unreferenced files |
| a39 | `agent-39/help-par01` `900bd193` | P01-B | Fresh download of both PKGs, PkgTool validate, interim vs canonical boot-slice proof, add-back of 3 pins, original boot prerequisites (185/185 exe offsets, 25/25 utoc, 85/85 movies, 1920x1080 logo specs), ELF decoder stubs |
| a24 | `agent-24/help-par01` `a5bb6e5d` | P01-C | Byte-identical regeneration of 3 pins from original cache (CUE4Parse 4201/4201 pkgs), 321 extras 321/321, 10/10 negative controls, stale manifest mismatch |
| a18 | `agent-18/help-par01` `f0acddcf` | P01-C | 22 PASS / 2 MISMATCH / 1 INFO; pin + stale-manifest negative controls; original 85/85 movies, IoStore 4201 pkgs |
| a32 | `agent-32/help-par01` `b24d14c9` | P01-D | Original exe entry chain addresses, duplicate dgpack mount, sync boot flow, language pin, no crash handler, tests PASS |
| a49 | `agent-49/help-par01` `422ffb09` | P01-D | Dynamic host harness `par01_trace.exe` (`7804d0e3...`), init fields, 9/9 telemetry, shutdown idempotence, 6 doc drifts, `package_full.py` allowlist gap |
| a50 | `agent-50/help-par01` `9f748d64` | P01-E | Original p49/a34/p02 startup timelines + visual verification, port boot-slice/harness/replay/first-frame host traces, host-vs-original mismatch list |

Seven additional helpers (`a7, a10, a13, a36, a43, a48, a55`) were still marked
`active` with no pushed report branch at delivery cut-off. Their intended slices
(original requirements derivation, launch args/env, duplicate P01-C/P01-E checks)
overlap the 8 delivered reports and the owner verification below; rows are covered,
but their reports should be reviewed if/when they land (e.g. a36 launch-arg/env
detail, a55/a7 extra P01-E checks) and any new mismatch appended to this track.

### P01-A — Boot/entry requirements vs port `/app0`, launch args, `RuntimeEngine`

- **Original contract (independently reproduced from `C:\dgps4-cache\original`)**:
  shipping exe PE32+ x64, entry RVA `0x67cb628`, 41 import DLLs / 963 imports;
  launcher stub 736,048 B `dfbaba08...`; `verify_boot_evidence.py --original` ->
  `PASS checks: 366`. Main pak v12 full index parsed: 364 dirs, 4,633 files, 85
  `Content/Bacchus/Movie/**` entries incl. `Movie/Logo/T_PRERENDER_OP_EN/JP/SC.mp4`
  and `Movie/Event/T_PRERENDER_TITLE.mp4`; 6 `Default*.ini` entries inside the pak.
  `.utoc` boot symbols: `Boot.umap @ 0x9b88c`, `BP_GameMode_Boot @ 0x8c00a`,
  `BP_PlayerController_Boot @ 0x92124`, `WB_Boot @ 0xa4cf4`, `WB_LanguageSelect
  @ 0x8c199`, `WB_Title @ 0x8d5e8`, `CS_Title_*`, `MP_Logo`, `T_PRERENDER_OP_EN`,
  `T_PRERENDER_TITLE`. Exe boot-flow symbols: `HasPlayedBootFlow @ 0x784a058`,
  `ShouldPlayBootFlow @ 0x784a480`, `SkipBootFlow @ 0x7868fd0`,
  `NeedsFirstLanguageSelect @ 0x79290d0`, `SaveGames/ @ 0x705ecb8`,
  `BCS_BootFlowSubsystem`, `BCS_NoticeWidget`, `BCS_LanguageSelectWidget`,
  `BCS_SystemSaveGame`; `global.ucas` in bytecode confirms first-run/save-flag
  semantics. Default map `Boot.Boot`, `SaveGames/%s.sav`, 15 candidate cultures
  (`en, ja, zh-Hans, zh-Hant, ko, ru, fr, de, es-ES, es-419, it, pt-BR, pl, tr, th`),
  `bSkipMovies=False`, notice keys `SYS_ATTENTION_010/020`.
- **Port `/app0` closure (PASS)**: 364 expected reads (359 unique paths), **0
  missing**; 10/10 dgpack + 85/85 loose asset videos match `bundle_lock.json`;
  `assets/manifest.json` `e74af7a2...` (1,131,680 B, 2,681 entries = 2,596 packed +
  85 loose); 47/47 font atlas pages match; 91/91 `ui_texture_index.json` entries
  bound to the current manifest; 101/101 layout outputs staged (incl. `WB_Boot`
  `52460b28...`, `WB_LanguageSelect` `e29e34ec...`, `WB_Title` `1be7cd65...`,
  `WB_Title_Logo` `b2fb8aba...`, `WB_Setting` `569cd6d9...`); 3 identical uniform720
  movies manifests `370f53cf...`; 2681 asset registry entries; 15-language data
  (`localization.json` `ce6fbc26...`, 1,489,004 B). Host `RuntimeEngine` probe:
  initialize/start true, 19/28/72 UI screens/scenarios/rules, story 126 scripts,
  audio 100 cues, video 85 movies, assets 12/12, boot ticks 2482, trace
  `f476557f2ade1144`, 3 ticks -> 393 draw calls.
- **Mismatches**:
  - **P01-A M3 launch-switch surface**: original accepts UE switches
    (`-unattended`, `-crashreports`, `-processaffinity`, `-noexceptionhandler`,
    `-IgnoreDebugger`, `-noinnerexception`, `-NoEOS`, `-language`, `-NOSPLASH`);
    port `parse_cli` rejects UE switches (exit 2) and `parse_boot_switches()` has
    no production caller; `-language` is not honored through the launch path
    (`boot_config.json` switches: offline true, replay false, skip_splash false).
  - **P01-A M4 / a5 M1 save path & boot-state persistence**: original persists
    `HasPlayedBootFlow` + saved language to `BCS_SystemSaveGame` under
    `SaveGames/%s.sav`; port persistence writes DGRS binary saves to
    `/data/DrunkenGoddessReflux/save/{profile,system,challenge}.sav` and the PS4
    boot path sets `use_persistence_save=false` (`runtime_engine.cpp:658`) and
    `write_boot_outputs=false` (`ps4_entry.cpp:452`), so boot state is memory-only
    and every launch repeats first-run behavior. No reader/writer for original
    `.sav`. (Standalone `dg_boot_slice_cli` writes persistence to its output dir;
    the packaged runtime path does not.)
  - **P01-A M5 viewport**: port defaults to 1280x720; original client is 1920x1080
    (and original logo videos are 1920x1080).
  - **P01-A M6 / a5 M4 duplicate payloads**: 85 movies duplicated byte-identically
    in `movies/` and `assets/video/` (+118,386,369 B; 86 duplicate groups incl. 3
    manifest copies = 118,970,403 B wasted). Both copies are currently used by
    different consumers (`AssetRegistry` loose entries under `/app0/assets`;
    `VideoService` under `/app0/movies/`), so dedupe requires consumer changes.
  - **P01-A M7 manifest resolution order**: `resolve_movies_manifest` prefers
    hardcoded `/app0/movies/prepared_movies_manifest.json` before `repo_root`
    fallbacks, unlike the host/repo layout.
  - **P01-A M8 / a32/a49 sync boot flow**: `RuntimeEngine::start()` runs
    `run_boot_slice` synchronously before the frame loop; no pre-Title frame is
    ever presented; first presented frame is Title (also P01-D/P01-E below).
  - **P01-A M9 language default**: PS4 entry pins language/system_language to
    `--language` default `en`; first-run 15-language selection cannot influence
    the session language. Not proven equivalent to original first-run behavior.
  - **Minor**: 64 staged files (14,865,501 B) are outside the RuntimeEngine
    read closure (platform files + redundant analysis/data); `build-info.txt`
    `extra_file_list_count=313` vs `package-report.json` 321 extra files
    (unexplained 8-file delta); `ui_texture_index.json` records historical
    manifest pin `03cb6a21...` though all 91 entries match current `e74af7a2`.

### P01-B — Crash-fix proof vs original

- **Fresh downloads verified** by a39 and owner: canonical PKG
  `c1d9a22a...`/2,784,952,320 B and interim `6c411665...`/2,783,248,384 B both from
  gofile; PkgTool `pkg_validate` -> 28 OK / 0 FAIL on canonical (hashes, PKG header
  digest/signature, debug RIF signature); `pkg_extract` -> 422 files,
  2,762,823,233 B; `package-report.json` 423 entries vs extraction: 421 exact
  size+sha256, 0 mismatch, 2 FPKG header-only files absent
  (`sce_sys/icon0.png`, `sce_sys/param.sfo`), extraction-only `sce_sys/keystone`;
  321 extras exact 321/321 (191,388,946 B). Interim uroot: 419 files.
- **Crash root cause reproduced and closed at host/package level**: interim boot
  slice fails tick 1 with `AssetMissing: missing asset: Boot.umap` (trace
  `8aa089cfd8f274bd`, 0/12 assets) because 3 boot pins are absent
  (`analysis/gameplay/blueprint_probe.json`, `title.json`, `video_inventory.json`);
  canonical boot slice passes (`ok=true reached_title=true final_phase=title
  ticks=2482 trace_hash=f476557f2ade1144 assets_loaded=12/12 logo_played=true
  golden_verified=319 keys`). Adding the 3 pins back into the interim payload makes
  it pass (a39). Owner negative controls confirm each pin is load-bearing (missing
  blueprint_probe -> `Boot.umap` `8aa089cfd8f274bd`; missing title.json ->
  `CS_Title_NewGame` `7a16c07247bdba74`; missing video_inventory -> tick 48
  `MediaPlaybackFailed` trace `9941fedd491c5db0` (a18/a24 saw `a2de489dbb9e647c`
  without the absolute path embedded in the error); missing boot_config -> tick 0
  config load error; missing `WB_Boot` -> `AssetMissing: WB_Boot`
  `7b5962f01915f97e`).
- **Original boot needs verified**: 185/185 exe string offsets, 25/25 utoc entries,
  12/12 boot assets, 85/85 movie payloads; original boot logos are 1920x1080 H.264
  High@L4.2, 24 fps, 973 frames, 40.541667 s, AAC-LC 48 kHz stereo. Canonical tree
  ships 1280x720 High@L4.0 transcodes (uniform720), and the canonical ELF was built
  with OpenH264/FFmpeg disabled (`ps4OpenH264HookCompiled`/`ps4FfmpegHookCompiled`
  disassemble to `xor eax,eax; ret`).
- **MISMATCH**: boot-logo media is (a) transcoded to 720p vs original 1080p and
  (b) not decodable on the canonical ELF; boot-slice logo playback is a metadata
  timer (`ConvertedBootMediaPlayer`, `payload_present=false` for all 3 logos).
- **Stale tracked manifest**: repo `analysis/video/prepared_movies_manifest.json`
  is `1df0c144...` (165,744 B) while all 3 staged copies are `370f53cf...`
  (292,017 B, 85/85 outputs 118,386,369 B, `pack_digest_sha256 a670e088...`);
  19/85 inputs differ (the old copy/remux_faststart entries, incl.
  `T_PRERENDER_TITLE`, `T_PRERENDER_OP_EN/JP/SC`).
- **Blocker**: no PS4 hardware test of canonical `c1d9a22a` exists in this track
  (0/12 console gates); the user's reported PS4 crash closure is **BLOCKED on
  console verification**, not achieved by host proof alone. Also flag the benign
  build-host path string `C:/dgps4-a30/work/p93_a44_final_p95p87/out/drunken_goddess.elf`
  in canonical eboot (not a crash cause); no `C:/Program Files/Git` contamination;
  `/app0/assets/shaders` present at 0x5452f5.

### P01-C — Boot-file pins, 321-extra staging, negative controls

- **Pins exact** (repo, canonical PKG, and reproduced by owner from fresh extract):
  - `analysis/gameplay/blueprint_probe.json` 119,926 B
    `f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9`
  - `analysis/gameplay/extracted/event_scripts/title.json` 8,457 B
    `f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d`
  - `analysis/video/video_inventory.json` 491,557 B
    `a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817`
  - bonus `data/config/boot_config.json` 43,321 B
    `79292385cd714a6988385a7e52bc5a276411196f9e15824049511c2e985750c2`
- **Regeneration from original cache (a24)**: all 3 pins regenerate byte-identically
  with committed tools (CUE4Parse 1.2.2.202612 over 4201/4201 original pkgs;
  `video_inventory.json` 85 MP4s, 484,012,981 B, 0 field diffs; original pak 85/85
  movies). 321 extras verified 321/321 (191,388,946 B) vs `package-report.json` /
  `reproduce.sh` / final payload; 423 staged vs 421 extracted + 2 header-only; full
  p93 tree audit 32/32 on 422 files.
- **Negative controls (a24 10/10; a18 22 PASS/2 MISMATCH/1 INFO; owner 5 cases)**:
  removing blueprint_probe / title.json / video_inventory / all-3 / boot_config /
  `WB_Boot` each fails the host boot slice with the concrete errors above; removing
  stale manifest payload is caught by the payload verifier (19/85 mismatch) though
  the boot slice itself does not read the manifest during boot-to-title (INFO).
- **MISMATCH (repo freshness, not package content)**: tracked
  `analysis/video/prepared_movies_manifest.json` on `main`, p95, p93 and tag
  `ps4-fake-pkg-v2.1` is stale `1df0c144...` (165,744 B) while canonical package
  carries `370f53cf...` (292,017 B). The tracked file does not match what was
  packaged. Console PENDING (host-only evidence).

### P01-D — Entry wiring trace

- **Original exe entry chain captured (a32, read-only disassembly of exe
  `9c657b78...`)**: OEP `0x1467cb628`, CRT `0x1467cb4b4`, main `0x14446c5c0`,
  wrapper `0x144464d10` (switches `-unattended`, `-crashreports`,
  `-processaffinity[physical]=`, `-noexceptionhandler`, `-IgnoreDebugger`,
  `-noinnerexception`; SEH handlers `0x1444639e0`/`0x1444636c0`), GuardedMain
  `0x1444636c0`, PreInitPreStartupScreen `0x1444679b0`, PreInitPostStartupScreen
  `0x144465c70`, Init `0x144463a20`, tick loop `0x14446b0a0`, Exit `0x144462f70`.
- **Port host composition PASS**: a49 dynamic harness `par01_trace.exe` (sha
  `7804d0e3...`) observed initialize (assets 2681 entries, UI 18 screens/28
  scenarios/72 rules, story 126 scripts, audio 100 cues, video 85 movies, fonts/
  textures loaded), start (boot slice ticks 2482), 3 ticks, 9/9 state telemetry,
  idempotent shutdown; `dg_ps4_runtime_engine_tests`, `dg_ps4_app_tests`,
  `dg_ps4_runtime_real_flow_tests` 9/9 (round_hash `be9a6e1aeb039f74`), entry flow
  tests pass; PS4-only `ps4_entry.cpp` / `ps4_runtime_ports.cpp` pass
  `clang++ -fsyntax-only -DDG_TARGET_PS4=1 -DDG_PS4_GNM=1` (compile-only PASS;
  console BLOCKED). Overlay rendering in the host checkout without dgpack fails
  with an explicit error (`overlay render unavailable: textures: cannot open
  .../assets/ui.dgpack`); with real extracted `/app0` assets the owner probe renders
  (see P01-E).
- **Mismatch / blocker list**:
  - **BLOCKER duplicate dgpack mount (memory risk, unmeasured on console)**:
    `Ps4RuntimePorts::preparePackage` (ELF `0xd93cc`) mounts `/app0/assets` (10
    packs, 2,444,803,422 B) and `RuntimeEngine::Impl::initialize` (ELF `0xbb064`)
    mounts the same packs again; both registries retain pack bytes in memory ->
    4,889,606,844 B (~4.55 GiB) touched before GNM/UI/fonts/audio. Host tests miss
    this because the checkout lacks `assets/`.
  - **BLOCKER boot-flow parity**: boot slice runs synchronously inside
    `RuntimeEngine::start()` before `facade.pump()`; `use_persistence_save=false`,
    `write_outputs=false`, `ConvertedBootMediaPlayer` metadata timer; first
    presented frame = Title; `StartupComplete` / `facade.start()` emitted before
    `engine.initialize()`/`start()` as well.
  - Language hard-pinned `en`; no PS4 crash/exception handler or crash-report path;
    redundant second `VideoService`; minor host test harness has no real dgpack.
  - **Doc drifts (6)** in `docs/ps4/runtime_entry_v2.md` vs candidate code (a49):
    code is source of truth; refresh the doc.
  - **Packaging reproducibility mismatch**: `scripts/ps4/package_full.py`
    `ALLOWED_EXTRA_STAGE_PREFIXES=("assets/","movies/")` rejects `analysis/` and
    `data/` extras that the canonical final PKG actually carries; re-running the
    script on candidate fails to reproduce canonical layout. Tracked movies
    manifest also stale (P01-C).

### P01-E — Startup to first rendered frame

- **Original reference (p49 + a34 fresh-userdata WARP captures, 960x540 client,
  exe `9c657b78...`; p02 supplementary raw trace)**: black window startup until
  ~+33.6 s (p49) / +35.8 s (a34) after process launch; first visible frame =
  **Language Select** (+34.1 s / +36.1 s; user Confirm click at +40.6 / +41.2 s)
  -> **Legal Notice** "A Request from Hell's Bar" (+41.5 / +42.0 s; waits for ENTER
  at +43.2 / +43.8 s) -> **white Alliance Arts splash** (~4.0-4.8 s after ENTER;
  luma ~249) -> **boot logo video card** with Skip (~+58.9 / +61.6 s) -> user Skip
  click (+61.5 / +65.7 s) -> **Title** (+63.6 s p49 / +69.1 s a34; New Game,
  Continue disabled, Settings, Quit Game, Ver.1.0.2). Original requires three user
  inputs; logo duration 40.541667 s is confirmed video metadata.
  Documentation flag: `reports/tasks/p75.md` prose (splash before notice) conflicts
  with the raw p49/a34/p02 traces + visually inspected screenshots; raw traces are
  authoritative and p75 ordering needs reconciliation.
- **Port boot slice (host, standalone CLI)**: `boot_checks` tick 1 -> `loading`
  tick 3 (12/12 assets) -> `boot_notice` tick 3, auto-advances at tick 48
  (`hold_time` 0.75 s synthetic, no ENTER wait) -> `boot_logo` tick 48
  (`Movie/Logo/T_PRERENDER_OP_EN.mp4`, metadata timer, `payload_present=false`) ->
  `logo_finished elapsed=40.550000` tick 2481 -> `language_select` tick 2481 ->
  auto-confirm `language_selected en` tick 2482 with **zero input** ->
  `title` tick 2482; 2,482 ticks = 41.366667 simulated s; `splash=skip`
  (`show_splash=false` in shipped `boot_config.json`, raw original shows the white
  Alliance Arts splash); entered states `boot_checks, loading, boot_notice,
  boot_logo, language_select, title`. Owner fresh build reproduced identical
  trace hash `f476557f2ade1144`, trace file sha256
  `1e64558cd25f5af6f90db85abdf7d3ffce87bbeb86bb0389eb79fe8e33e70ffb`, golden
  sha256 `1f09f5741bde71fd57808d56f97a117dde9b5980a3602e9b94fb7f364c3467de`
  (319 keys).
- **Other host boot paths disagree with each other (a50)**: boot harness
  `--scenario first_run` does `boot_checks -> language_select (scripted) ->
  boot_notice (scripted skip) -> boot_logo (JP, scripted skip) -> title`
  (no splash); `dg_runtime` replay of original p49 golden consumes golden
  ENTER@43536 at Language Select (original ENTER dismissed Legal Notice) and
  SPACE@98124 triggers Title New Game (original SPACE advanced opening quote) —
  deterministic trace sha `ba36a83f...` does not mean input/state parity;
  `dg_runtime --ticks 1 --backend software` first rendered frame is state
  `loading` (960x540, 38 draws/76 tris, mean luma 34.612, framebuffer sha256
  `6085683dcacf...`, PPM sha `f7b15005...`).
- **Owner `RuntimeEngine` first-frame probe (fresh `/app0` extraction)**: probe
  compiled from `reports/evidence/par01/owner/par01_owner_frame_probe.cpp`
  (mirrors `ps4_entry.cpp` config: `allow_missing_assets=false`, `language=en`,
  `skip_splash=true`, default 1280x720; also run at 1920x1080) against the
  extracted canonical uroot. Observed: initialize ok (15,220.071 ms @1280x720;
  13,085.098 ms @1920x1080), 2681 entries, 18 screens/28 scenarios/72 rules, 126
  scripts, 100 cues, 85 movies; `start()` ok in 211.477/179.362 ms, already
  `boot_slice_ok=1 reached_title=1 boot_phase=title boot_ticks=2482
  ui_scenario=title_default top_asset=WB_Title`, 0 frames rendered before tick 1;
  tick 1 state=title frames=1, own `renderOverlay` 131 draws, fnv1a64
  `1cda019998f956e8` @1280x720 (mean luma 28.946, 476,629/921,600 non-bg, PPM
  sha256 `22f3289a...`) and `53c3b5e0b57c33fb` @1920x1080 (mean luma 28.866,
  1,068,584/2,073,600 non-bg, PPM sha256 `d5ddf809...`); engine default overlay
  callback drew 2x131 calls by tick 1; shutdown idempotent (388.984/135.888 ms).
  Thus the PS4 `RuntimeEngine` path would present **Title as the very first
  frame**, not Language Select, and no boot notice/logo/splash frame is presented.
- **MISMATCH list**: state order differs across boot slice/replay/harness and from
  original; Alliance Arts splash absent; Legal Notice auto-advances in 0.75 s
  instead of waiting for ENTER (original `notice_timeline` 0.5/4.5/0.5 s from
  `WB_Boot Start_INST export 41`); Language Select auto-confirms with no input;
  Title reached in 41.37 s virtual / 0.2-0.3 s host wall with zero input vs
  original +63.6/+69.1 s with 3 inputs; first render is `loading` (`dg_runtime`)
  or `Title` (`RuntimeEngine`), never Language Select; p89 replay input mapping
  wrong; logo playback timer-only (`payload_present=false`, `summary_video videos=0`,
  `audio_nonzero_blocks=0`); UI glyph gaps for non-Latin labels/Skip button
  (`???`/`????`, e.g. ja/zh/ko/ru/th/fr accents) in boot-slice summary. Original
  WARP timings are not console targets; host timings are not comparable to WARP;
  only order/state/input/first-frame differences are parity findings.
- **PS4 console**: GNM presentation, actual first presented frame, hardware boot
  timing, shader/first-frame behavior all **BLOCKED** (no hardware). Source
  analysis (a50 + a32/owner): by construction the first frame that could be
  presented is Title.

## Changes

Only audit artifacts, no runtime/source changes (this track documents mismatches
for follow-up fixes; it does not claim fixes):

- Added `reports/tasks/par01.md` (this consolidated owner report).
- Added `reports/evidence/par01/owner/owner_verification.json` (pins, owner fresh
  download/extract/hash results, boot-slice positive/negative results, probe
  timings/hashes, helper commit refs).
- Added `reports/evidence/par01/owner/par01_owner_frame_probe.cpp` (host first-frame
  probe source, 6,520 B, sha256 `50be938b...`).
- Added `reports/evidence/par01/owner/frame_probe_1280.txt`,
  `frame_probe_1920.txt`, `neg_results.json`, `boot_slice_trace.txt` (small text
  outputs; no binaries, PPMs, media, or original game files committed).
- Helper reports/evidence remain on their own branches (listed above); not merged
  into this branch. Helper branch EVIDENCE (e.g. a5 `reports/evidence/par01/agent-5/*`,
  a50 `reports/evidence/par01/agent50/*`) was reviewed from the helper branches.

## Verification

Owner commands run on this RDP (Windows, Python 3.12.10, MinGW `C:/mingw64/bin/c++.exe`,
CMake/Ninja; `work\wt_par01_cand` detached @ `a520f1f1`, `work\build_par01_owner`):

1. Original cache: `python bin\ps4-fetch.py ensure` -> 108 files in
   `C:\dgps4-cache\original`; key hashes matched table above;
   `python tools\verify_boot_evidence.py --original C:\dgps4-cache\original` ->
   `PASS checks: 366`, rc 0.
2. Fresh canonical PKG download with a39's `gofile_fetch_a57.py` from
   `https://gofile.io/d/mIkbc6ge` -> 2,784,952,320 B sha256 `c1d9a22a...`
   (29.99 s). `PkgTool.Core.exe pkg_validate` rc 0 (28 OK/0 FAIL);
   `pkg_listentries` rc 0 (14 header entries); `pkg_extract` rc 0 ->
   `work\par01_owner\uroot_extract\uroot` 422 files, 2,762,823,233 B
   (eboot 1/6,904,240; analysis 184/65,050,395; assets 104/2,564,615,540; data
   43/7,366,096; movies 86/118,678,386; sce_module 2/105,616; sce_sys 2/102,960).
3. Cross-check vs `package-report.json`: 423 entries -> 421 exact size+sha256, 0
   mismatch, 2 header-only absent, 1 extraction-only `sce_sys/keystone`; 321 extras
   all verified exact SHA, 191,388,946 B. Fresh-extract hashes verified:
   eboot `38ff5b9e...`; blueprint_probe `f65d1295...`; title.json `f393fbe3...`;
   video_inventory `a706f8b9...`; boot_config `79292385...`; 3 movies manifests
   `370f53cf...`; assets/manifest.json `e74af7a2...`.
4. `eboot.bin` string scan: `/app0/assets/shaders` @ 0x5452f5 (1x); 0 hits
   `C:/Program Files/Git`; benign build-host path
   `C:/dgps4-a30/work/p93_a44_final_p95p87/out/drunken_goddess.elf` @ 0x65c1ac.
5. Fresh host build: `cmake`/Ninja in `work\build_par01_owner` from
   `work\wt_par01_cand` @ `a520f1f1` -> `bin\dg_boot_slice_cli.exe` (2,819,645 B,
   sha256 `16c1c2dc2d5eb3c84bd5b4c9a429e2936ed310bcef377fea1ee42c26ed45c128`).
6. Boot slice positive (extracted `/app0` via `--repo-root work\wt_par01_cand
   --output-dir work\par01_owner\pos --fresh --skip-splash --system-language en
   --verify-golden tests\bootslice\golden\boot_slice_golden.txt`): rc 0
   `ok=true reached_title=true final_phase=title ticks=2482 trace_lines=35
   trace_hash=f476557f2ade1144 assets_loaded=12/12 logo_played=true save_writes=2
   golden_verified=319 keys`; trace.txt sha256 `1e64558c...` (1,323 B); golden.txt
   sha256 `1f09f574...` equal to repo golden; `save` in standalone run
   `system.sav` sha256 `306e05d3...`, `settings.sav` `f8dd4a45...`.
7. Negative controls in hardlinked repo clones (`work\par01_owner\neg_results.json`):
   baseline PASS; minus blueprint_probe -> rc1 tick1 `AssetMissing: Boot.umap`
   `8aa089cfd8f274bd` 0/12; minus title.json -> rc1 tick1
   `AssetMissing: CS_Title_NewGame` `7a16c07247bdba74`; minus video_inventory ->
   rc1 tick48 `MediaPlaybackFailed` `9941fedd491c5db0` 12/12; minus all3 -> rc1
   tick1 `Boot.umap` `8aa089cfd8f274bd`; minus boot_config -> rc1 tick0 load error
   `boot config: ... cannot open file`; minus WB_Boot layout -> rc1 tick1
   `AssetMissing: WB_Boot` `7b5962f01915f97e`.
8. Host `RuntimeEngine` probe (linked against `work\build_p95a3\lib\libdg_*.a`;
   verified `wt_p95a3/src` vs `wt_par01_cand/src` = 680/680 files byte-identical
   and compile DEFINES/FLAGS identical, so libs correspond to `a520f1f1` source):
   `par01_owner_frame_probe.exe <uroot> <uroot>/assets <save> <out> 1280 720` and
   `... 1920 1080` -> results in P01-E above; full logs in
   `reports/evidence/par01/owner/frame_probe_1280.txt` / `_1920.txt`; probe exe
   sha256 `d3fc5e52...`; PPMs written in work tree only (not committed).
9. Helper branch fetch/review: `git ls-remote origin "refs/heads/agent-*/help-par01"`
   showed report branches at commits a5 `ccff839a`, a18 `f0acddcf`, a24 `a5bb6e5d`,
   a32 `b24d14c9`, a37 `1da36207`, a39 `900bd193`, a49 `422ffb09`, a50 `9f748d64`;
   reports read from those branches (`reports/helpers/par01-agent-<N>.md`).
10. Stale-evidence flags: `origin/main` @ `eb38eb2d` lacks `RuntimeEngine` and p93;
    interim gofile `6c411665` superseded (crash reproduction only); a50/a49/a32/a37
    helper pins `2c594d42`/scratch merge `86bdaae3` predate p95 `a520f1f1`, but
    diff `2c594d42..a520f1f1` touches no `src/`/`data/`/`analysis/` and owner
    re-ran the boot slice on `a520f1f1` with identical trace/golden/config hashes;
    tracked movies manifest `1df0c144` is stale vs staged `370f53cf`; tag
    `ps4-fake-pkg-v2.1` (`35e15dee`) is not a descendant of build source
    `5ad3c14a` and its tracked manifest is stale — not used as parity evidence.

## Handoff / Next steps

Ordered fix list (all open; par01 does not fix code):

1. **Console crash closure (user priority)** — run canonical `c1d9a22a` (or the
   next rebuilt package containing the fixes below) on a physical PS4 and capture
   boot logs/screenshots/video proof that the crash is gone; keep console crash
   closure marked BLOCKED until then. Preserve whatever staging fix closed the
   interim miss (3 boot pins present, no Git-Bash shader path).
2. **Boot flow and first presented frame (P01-D/P01-E, highest parity gap)** —
   drive the boot states across presented frames instead of synchronously inside
   `RuntimeEngine::start()`; make the first visible frame interactive Language
   Select (no auto-confirm; remove `boot_slice.cpp:2205-2219` auto-push in parity
   mode), then Legal Notice waiting for ENTER with recovered original timing
   (`notice_timeline` 0.5/4.5/0.5 s from `WB_Boot Start_INST export 41`, replacing
   synthetic 0.75 s auto-advance), then render the white Alliance Arts splash
   (currently unreachable because shipped `boot_config.json` has
   `show_splash=false`; regenerate/re-pin config), then real localized logo video
   (`T_PRERENDER_OP_{EN,JP,SC}`, 40.541667 s, Skippable Skip button), then Title.
   Emit `StartupComplete`/`facade.start()` only after the boot-to-interactive path
   is actually ready (`ps4_entry.cpp:486` ordering).
3. **Boot persistence** — wire `use_persistence_save`/`write_boot_outputs` so
   `HasPlayedBootFlow`, saved language (`ShouldPlayBootFlow`,
   `NeedsFirstLanguageSelect`, `NoLanguageSelect`) persist across launches;
   reconcile DGRS save path/format vs original `SaveGames/%s.sav` or document
   intentional divergence; remove boot-slice's memory-only behavior on the PS4
   path.
4. **Memory blocker** — remove duplicate dgpack mount between
   `Ps4RuntimePorts::preparePackage` and `RuntimeEngine::Impl::initialize`
   (4,889,606,844 B duplicate allocation) and re-measure on console.
5. **Real video/GNM** — enable an actual PS4 MP4 decoder (canonical ELF currently
   stubs OpenH264/FFmpeg: `xor eax,eax; ret`), wire `VideoService::play` into the
   boot logo path instead of `ConvertedBootMediaPlayer` metadata timer, and fix UI
   glyph coverage for non-Latin language labels/Skip (`???`/`????`). Also restore
   1920x1080 client/video parity vs current 1280x720.
6. **Packaging/repo consistency** — commit the uniform720 tracked
   `analysis/video/prepared_movies_manifest.json` (`370f53cf...`, 292,017 B) so
   repo matches the canonical package; update `scripts/ps4/package_full.py`
   `ALLOWED_EXTRA_STAGE_PREFIXES` to permit the `analysis/`/`data/` extras the
   canonical PKG requires; reconcile `extra_file_list_count=313` vs 321; consider
   deduping 85 `assets/video`/`movies` copies (~118.4 MB) with consumer updates;
   fix `resolve_movies_manifest` hardcoded `/app0` ordering; refresh
   `docs/ps4/runtime_entry_v2.md` (6 drifts) and reconcile `p75.md` boot-flow
   ordering with p49/a34 evidence; add PS4 crash handler / crash-report path;
   evaluate `-language` and UE switch compatibility (`parse_cli`).
7. **Tests/gates** — add an input-golden replay asserting original state/input
   mapping (ENTER dismisses Legal Notice, SPACE advances opening quote) and
   first-frame signature; keep p89 replay marked audit-only; never gate on host
   tests alone for boot parity.
8. **Review remaining helpers** — when `a7, a10, a13, a36, a43, a48, a55` push
   their `agent-<N>/help-par01` reports, cross-check for extra launch-arg/env or
   P01-C/P01-E findings and append any new mismatch to this track; re-run this
   report's commands if candidate heads advance past p95 `a520f1f1` / p93
   `d8d0a25f`.
