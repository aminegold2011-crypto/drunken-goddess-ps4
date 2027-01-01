# par01-agent-36 — P01-D Entry wiring trace: launch-arg / env / cooked-config / path-resolution input parity vs original

## Summary

Helper row **P01-D (Entry wiring trace)** — agent-36 unique slice (announced in `#par01` at
02:13Z): launch arguments, environment inputs, cooked engine/game config and
path/manifest/persistence resolution of the original UE 5.8 shipping build
(`C:\dgps4-cache\original`) compared against the PS4 port candidate entry wiring
(`ps4_entry.cpp` / `RuntimeEngine` / `boot_slice` / `ps4_runtime_ports`).

**Pinned candidate / artifacts**

- Candidate source tree: `2c594d427ecd8ce812937b0572227aa940326d69` (`origin/agent-2/p95`,
  later tip `a520f1f1` confirmed to touch only docs/scripts/tests/tools, not `src/`).
- Canonical build source: `5ad3c14af19980e608cbaf7f840f82773c52d967`.
- `origin/main` baseline: `eb38eb2d671d5b76367386ca4295f88bed61cb78` — **stale**: it
  predates `RuntimeEngine` (`src/ps4_app/runtime_engine.*`, `runtime_entry_flow.*`
  and `docs/ps4/runtime_entry_v2.md` are absent there; `ps4_entry.cpp` blob
  `03cc01ae64` vs candidate/canonical `9d8061bd46`).
- Canonical PS4 package: `c1d9a22a...` 2,784,952,320 B; embedded ELF
  `a1b86d9f...`; eboot `38ff5b9e...`; payload 422 files / 321 extras;
  3 uniform720 movie manifests `370f53cf...` 292,017 B.
- Original cache: shipping exe `9c657b78...` 151,393,064 B (PE32+ x86-64, entry
  RVA `0x67cb628`), launcher `dfbaba08...` 736,048 B, pak `5ce71aed...`, ucas
  `03a5b87e...`, utoc `6a4290fe...`, `global.ucas` `40c9c3bb...`,
  `global.utoc` `df13f8e8...`.

**Truthful verdict (host/static only; PS4 console PENDING/BLOCKED for every item)**

| ID | Area | Verdict |
|---|---|---|
| P01D-01 | Boot/language save persistence bypass (`MemoryBootSaveStore` always) | **BLOCKER** |
| P01D-02 | Language / `system_language` hard-pinned `en`, no PS4 culture query | **MISMATCH** |
| P01D-03 | Launch args: UE-style switches fatal; `--` separator bug; boot switches unreachable | **MISMATCH** |
| P01D-04 | Viewport default 1280x720 vs unresolved original default | **MISMATCH** |
| P01D-05 | Save/log path defaults `/data/...`, `/temp0/...` | PASS (static) |
| P01D-06 | Movie manifest resolution + fail-fast; tracked manifest stale | PASS with drift / **MISMATCH** (stale `1df0c144`) |
| P01D-07 | Splash gate (`show_splash=false`) vs `FPlatformSplash::Show()` | HARMLESS / original unproven |
| P01D-08 | Entry fail-fast, exit codes (2 parse / 1 runtime / 0 ok), host hooks | PASS |
| P01D-09 | Init/tick/shutdown order, single tick point, telemetry-only frame observer | PASS |
| P01D-10 | Source/artifact provenance canonical==candidate, main stale, p95 BLOCKED | PASS (host) / console BLOCKED |
| P01D-11 | Docs drift (`runtime_entry_v2.md` L43-45, L186-190, L210-213; movie policy) | **MISMATCH (doc)** |

No source files were changed by this helper. This report landed after owner a3
closed par01 (`reports/tasks/par01.md`, 02:48:04Z) because the previous session hit
the provider free limit at 02:39Z and the checkpoint restore at ~02:47Z removed the
untracked helper script/JSON from `repo/`; the raw 465-check output log survived
and is committed unchanged, and the verifier was re-implemented and re-run
(462/462 PASS; `entry_input_diff_v2.json` generated 2027-01-01T03:03:50Z). The owner report notes a36 as "no pushed
report at delivery cut-off" and asks to append any new mismatch if it lands — the
two extra mismatches not in the owner's consolidated P01-D row are the
`--`-separator parse bug and the refined `-language` finding (raw exe hits are
HTTP headers, not a CLI switch).

## Findings

### Ordered diff table (original evidence -> port evidence -> verdict)

1. **P01D-01 BLOCKER — BootFlow persistence is bypassed on the PS4 path.**
   - Expected (original): boot state (`HasPlayedBootFlow`, chosen culture) is
     persisted through `BCS_SystemSaveGame` / `MySaveModule` (DefaultEngine.ini
     lines 267-268; `boot_sequence.json` `default_settings_summary` records exe
     UTF-16 `MySaveModule` @ `0x7e4c468` and `SaveGames/%s.sav`; exe UTF-16
     `SaveGames/` @ `0x705ecb8`; `first_run_vs_subsequent_run`: first run saves
     language + `HasPlayedBootFlow=true`; subsequent run reuses saved language).
   - Actual (port): `src/ps4_app/ps4_entry.cpp:452` `engine_config.write_boot_outputs = false;`
     and `src/ps4_app/runtime_engine.cpp:658` `options.use_persistence_save = false;`
     -> `src/bootslice/boot_slice.cpp:1916` `want_persistence = options.write_outputs && options.use_persistence_save`
     is false -> `boot_slice.cpp:2067` selects `MemoryBootSaveStore`
     (`boot_sequence.cpp:452` load -> `BootSaveStatus::NotFound` defaults, save
     writes memory only). Host proof: `analysis/release_gate/p95_owner/bootslice_positive.json`
     `save_mode=memory save_recovered=false save_writes=2`.
   - `RuntimeEngine::initialize` builds a DGRS `PersistenceService` on
     `/data/DrunkenGoddessReflux/save` (`runtime_engine.cpp:324-340`) and
     `Ps4RuntimePorts::preparePackage` builds a second one with `bootstrap()`
     (`ps4_runtime_ports.cpp:167-206`), but neither is connected to the BootFlow
     `BootSaveStore`; DGRS JSON (`persistence/include/dg/persistence/slot.hpp`) is
     a different format from original `SaveGames/%s.sav`. `boot_slice.cpp:2056`
     also sets `enable_write_lock=false` while ports bootstrap uses locks.
   - Impact: every launch replays the first-run flow/language select; original
     second-run behavior is not reproduced. Fix: wire BootFlow to a persistent
     store (pass `use_persistence_save=true` + save root or decouple
     `want_persistence` from `write_outputs`), share one `PersistenceService`,
     add a two-process first-run/second-run test, verify `/data` on console.

2. **P01D-02 MISMATCH — language / `system_language`.**
   - Original: 15 cultures from DefaultGame.ini (`+SupportedLanguages` 533-547,
     `+CulturesToStage` 273-288: en, ja, zh-Hans, zh-Hant, ko, ru, fr, de, es-ES,
     es-419, it, pt-BR, pl, tr, th); `default_language=en` is an inferred fallback
     (`boot_config.json default_language_status`; compiled default unresolved).
     Raw exe scan: `-language` has exactly 2 ASCII hits, both HTTP headers
     (`accept-language` at `0x807b52e`, `content-language` at `0x807b5cf`), no
     UTF-16 hits; `-culture`, `-language=` absent. There is **no** original
     `-language` CLI switch.
   - Port: `ps4_entry.cpp:59` `kDefaultLanguage="en"`; `ps4_entry.cpp:448-449`
     sets both `engine_config.language` and `system_language` from
     `launch.language`; `runtime_engine.cpp:395` `ui_flow->set_language(config.language)`
     without validating against the 15 codes; `boot_sequence.cpp:720-731` seeds
     the picker from `system_language_code` (empty -> `default_language`); no PS4
     system-language query exists in `src/ps4_app` or `src/platform`.

3. **P01D-03 MISMATCH — launch arguments.**
   - Original: UE generic switch strings in the shipping exe — `-NoEOS`
     (ascii 0 / utf16le 1, at `0x7554ae0` context `... -NoEOS\0Bacchus...`),
     `-d3d11` 1/1, `-d3d12` 1/2, `-dx12` 0/1, `-fullscreen` 0/1, `-language` 2/0,
     `-log` 0/4, `-nullrhi` 0/2, `NoEOS` 0/2; `-NoEOS` is the only
     project-looking switch (hypothesis: disables EOS, not runtime-verified).
     `NOSPLASH` UTF-16 count 1 and `WindowsApplication.ShowSplash` count 1 are
     generic engine tokens, **not** switches; `-nosplash/-NoSplash/nosplash/
     NoSplash/skip-splash/replay-boot-flow/-replay-boot-flow/-noeos/-language=/
     -culture/-ExecCmds/-windowed/-stdout/-unattended` are absent in both
     encodings. Launcher `PUKEY_GODDESS_SHOT_TRICK.exe` is a 736,048 B stub that
     targets the Shipping exe (no extra switches found).
   - Port: `ps4_entry.cpp:104-108` `runtime_option_name` accepts only
     `--replay|--save-root|--asset-root|--repo-root|--movies-manifest|--language`;
     `src/core/cli.cpp:191-193` rejects any other `-` argument with
     `unknown option: ...` -> exit 2, so `-NoEOS` / `-d3d11` / `-log` abort
     entry. `boot_config.json` switches (`offline` aliases noeos/no-eos,
     `replay_boot_flow`, `skip_splash` nosplash/no-splash/skip-splash) parsed by
     `parse_boot_switches()` have **no production caller** in the candidate; the
     PS4 entry never feeds argv to BootFlow. `ps4_entry.cpp:144`
     (`arg.rfind("--", 0) == 0`) does not check `after_separator`, so a runtime
     option after `--` is still consumed (other args pass through at L162).
     `cli.cpp:144-160` `--max-frames` rejects 0; unset = infinite pump until
     entry-flow Quit (`runtime_entry_flow.cpp:72-75` sets `exit_requested`).
   - Env: only `DG_SAVE_DIR`, `DG_CACHE_DIR`, `DG_PORTABLE`
     (`src/platform/paths.cpp:32,221`); PS4 `getenv` readable only if the
     environment exists (untested); original environment inputs unknown.

4. **P01D-04 MISMATCH — viewport default.**
   - Original: compiled default resolution / DPI scale rule not extracted
     (`boot_sequence.json` open question u2; DefaultEngine.ini has
     `UIScaleRule=Custom` / `BCS_DPICustomScalingRule`, `FontDPI=72`,
     SDF atlas 2048; original logo videos are 1920x1080).
   - Port: `runtime_engine.h:152-153` viewport 1280x720; `ps4_runtime_ports.h:55-56`
     render 1280x720; `docs/ps4/runtime_entry_v2.md` mentions 1920x1080.

5. **P01D-05 PASS (static) — save/log path defaults.**
   `ps4_runtime_ports.h:64-65` `/data/DrunkenGoddessReflux/save` via
   `kAppName` (`ps4_runtime_ports.cpp:39`) + `resolve_persistence_paths`
   (`persistence/src/paths.cpp:84-99`); `--save-root` overrides ports
   (`ps4_entry.cpp:407`) and engine (L446); `paths_ps4.cpp:61-75` documents
   `/app0` mount, `/data` persistent partition, `/temp0` temp; log path
   `/temp0/DrunkenGoddessReflux/cache/logs/telemetry.log` matches doc L205-206.
   Console write untested.

6. **P01D-06 PASS with drift — movie manifest resolution.**
   Order at `ps4_entry.cpp:173-190` and `ps4_runtime_ports.cpp:448-455`:
   explicit `--movies-manifest`, `/app0/movies/prepared_movies_manifest.json`,
   `<asset_root>/prepared_movies_manifest.json`, `/app0/prepared_movies_manifest.json`,
   `<repo_root>/analysis/video/prepared_movies_manifest.json`; fail-fast if
   required and not loaded (`ps4_runtime_ports.cpp:476-489`). Canonical payload
   ships 3 copies of the uniform720 manifest `370f53cf...` 292,017 B
   (`official_verify.json` `movie_manifests` all `is_uniform720=true`), so the
   candidate resolves via candidate #2. The tracked repo-tip
   `analysis/video/prepared_movies_manifest.json` is still the stale action pack
   `1df0c144...` 165,744 B (docs/ps4/movie_preparation.md; p95 report L108) — a
   from-source rebuild drift hazard, but it is never read by the packaged path.

7. **P01D-07 HARMLESS / original unproven — splash gate.**
   Original engine string `FPlatformSplash::Show()` @ `0x75534b0` sits between
   `IPlatformFeaturesModule::Get()` and `FSlateApplication::Create()` in the
   PreInit block; DefaultEngine.ini has an explicit `absent` row for
   `MoviePlayer / StartupMovies / Splash` (no startup movie override). Port:
   `runtime_engine.h:159` `skip_splash=true`; `boot_config.json show_splash=false`
   (`splash_skippable=true`); `boot_sequence.cpp:759-763` splash gate ->
   `make_loading_state` L762. Matches the absent StartupMovies config; PS4 splash
   appearance remains unproven.

8. **P01D-08 PASS — entry fail-fast, exit codes and host hooks.**
   `ps4_entry.cpp`: parse errors exit 2 (L304-308, L311-315), help/version/selftest
   L318-329, `--console-commands-check` before logger L331-336, logger L338-353,
   telemetry L355-364, `ProcessStart` L372, simulate-fatal L378-388 ->
   `dg::platform::fatalError`, executable size L398-403, `Ps4RuntimeConfig`
   L405-438 (`save_root_override` L407, `asset_root` L408, resolved manifest
   L412-414, telemetry frame_observer L421-429, overlay callback
   `bridge.handlePortsOverlay` L433-437), ports L440, `RuntimeEngineConfig`
   L443-474 (`write_boot_outputs=false` L452, `replay_boot_flow=false` L453,
   `allow_missing_assets=false` L457, boot/ui/story/gameplay/overlay true
   L463-467, `overlay_callback` -> `bridge.drawEngineOverlay()` L471-474), engine
   L476, `facade.start` fail cleanup exit 1 L486-492, `engine.initialize` L512,
   `engine.start` L522, `facade.pump(ports, options.max_frames)` L541, error
   aggregation order L545-557 (`ports.fatalError`, last frame ok, `inputError`,
   `bridge.last_error`, `engine.status().last_error`), shutdown L574, exit
   `run_failed ? 1 : 0` L578.

9. **P01D-09 PASS — initialization / tick order (cross-ref a32/a49).**
   `runtime_facade.cpp`: start platform L64/72 -> package L76/84 -> title L88/96
   -> interactive L99/108-109 -> Running L110; pump L114-126; shutdown reverse
   L128-142. `RuntimeEngine::initialize` L289-558 (persistence L324-340, fonts
   L343-359, textures L361-376, `ui_flow->set_language` L395, viewport L396,
   story L422, audio L491, movie manifest fallback L513-517 + `loadManifest` L522);
   `start` L564-578 -> `run_boot_to_title` L643-698; `tick` L580-599
   (`flow_stepper.tick` L592, `overlay_callback` L594-597). `engine->tick()` is
   called exactly once, inside the ports overlay callback
   (`ps4_entry.cpp:252,277`); `frame_observer` only records telemetry
   (`ps4_entry.cpp:421-429`); no `runtime_config.frame_step` is ever set.
   (Duplicate dgpack mount and synchronous boot-to-Title first frame are a32/a49
   findings, consistent with this code.)

10. **P01D-10 PASS (host) / BLOCKED console — provenance.**
    25 anchored files identical between canonical `5ad3c14a` and candidate
    `2c594d42` (listed in `entry_input_diff_v2.json` `source_identity`). `main`
    `eb38eb2d` lacks `runtime_engine.*`, `runtime_entry_flow.*`,
    `runtime_entry_v2.md` and differs in `ps4_entry.cpp`, `ps4_runtime_ports.*`,
    `cli.*`. `official_verify.json`: 3/3 boot pins, 422 total files, 321 extras
    (analysis 184, movies 86, data 43, assets 8), eboot 6,904,240 B
    `38ff5b9e...`, manifests `370f53cf...`. `final_verdict.json` BLOCKED /
    `release_ready=false`; p95 report: BLOCKED (NOT RELEASE_READY), ELF built
    `DG_VIDEO_ENABLE_OPENH264=OFF`, provenance not a from-source rebuild
    (packaging tree `a8fc9f2a` + injected prebuilt ELF `a1b86d9f`, metadata
    `repo_commit_at_build=5ad3c14a`).

11. **P01D-11 MISMATCH (docs).**
    - `docs/ps4/runtime_entry_v2.md:43-45` claims a `frame_step` hook calls
      `engine.tick(dt)` and the post-present `frame_observer` advances one flow
      transition per presented frame — false: no `frame_step` is set; `tick` is
      inside the overlay callback; `frame_observer` only records telemetry.
    - `runtime_entry_v2.md:186-190` still says GNM OFF/PENDING (stale vs
      canonical p95 GNM ELF).
    - `runtime_entry_v2.md:210-213` says `/app0/analysis`, `/app0/data` etc. are
      PENDING and package only ships eboot/sce_sys/sce_module — stale vs the
      422-file canonical payload (analysis 184, data 43, movies 86, assets 8).
    - `docs/ps4/movie_preparation.md:72-124` documents the committed action
      manifest `1df0c144` while canonical payload ships uniform720 `370f53cf`.

### Original boot/entry requirements derived (evidence chain)

`FEngineLoop::PreInitPreStartupScreen` (`0x7552b00`) label block in file order:
`LaunchSetGameName` -> `Fix up the relative project path` ->
`IFileManager::Get().ProcessCommandLineOptions` (`0x7552c98`) ->
`InitializeNewAsyncIO` -> `IProjectManager::Get().LoadProjectFile` (`0x7552ef0`)
-> `FTaskGraphInterface::Startup` -> `LoadCoreModules` -> `LoadPreInitModules`
-> `AppInit` (`0x7553140`) -> `System settings and cvar init` ->
`InitScalabilitySystem` -> `LoadConsoleVariablesFromINI` ->
`Platform Initialization` (`0x7553288`) -> `InitIoDispatcher` ->
`IPlatformFeaturesModule::Get()` (`0x7553430`) -> `FPlatformSplash::Show()`
(`0x75534b0`) -> `FSlateApplication::Create()` (`0x75534c8`) -> `RHIInit`
(`0x7553608`) -> `InitializeShaderTypes` -> `CompileGlobalShaderMap` ->
`CreateMoviePlayer` (`0x75537e0`) -> `FPreLoadScreenManager::Create` ->
`PostInitRHI` (`0x7553818`) -> `FEngineFontServices::Create` ->
`LoadModulesForProject(ELoadingPhase::PostSplashScreen)` ->
`PlayFirstPreLoadScreen` (`0x75538c0`). Cooked config: DefaultEngine.ini
`GameDefaultMap=/Game/Bacchus/Maps/Boot.Boot` (line 2),
`EditorStartupMap` Boot.Boot (line 3), `DefaultGraphicsRHI_DX11` (26),
`AudioSampleRate=48000` (32), `FontDPI=72` (66), `BCS_DPICustomScalingRule`
(69-70), `SaveGameSystemModule=MySaveModule` (267-268); DefaultGame.ini
`TitleMap` Boot.Boot (526), `bSkipMovies=False` (294), 15 languages (533-547),
15 cultures to stage (273-288), `[Staging]` (550-552). Extracted ini hashes:
DefaultEngine.ini 31,594 B `ac22925a...`; DefaultGame.ini 52,843 B `186f5735...`.
All reproduced by the verifier (`verify_entry_inputs.py`, section
`analysis/gameplay/boot_sequence.json`).

## Changes

No runtime/source changes (helper parity audit only). Branch
`agent-36/help-par01`; files added under `repo/`:

- `analysis/parity/par01_agent36/verify_entry_inputs.py` — stdlib-only verifier
  (git-blob anchors + evidence hash pins + JSON semantic checks + raw original
  cache checks); 53,370 B, sha256
  `5192e408db429e207791192337e8e98f6ba2a3d45aa313378645e3c06728a69c`.
- `analysis/parity/par01_agent36/verify_output_original_cache_465check.txt` —
  surviving raw output of the original 465-check run, unchanged, 40,450 B,
  sha256 `0033705e11b937bc7d69f212b8c3b5149294b392b8b528f9900d73da25690b0d`
  (the gitignored `.log` copy is identical and left untracked).
- `analysis/parity/par01_agent36/verify_output_original_cache_v2.txt` — v2 run
  output (462 PASS / 0 FAIL), 41,255 B, sha256
  `a613f5e2c5150dea556e51dbe6ad22f63f4ef7b9369de85c3ceb230704ed801f`.
- `analysis/parity/par01_agent36/entry_input_diff.json` — ordered diff table,
  doc drift, pins, verification record; 20,163 B, sha256
  `e9f80649e6a03b92cd1c02ddccec6d878414b582da577a0c3e71fc41d0dc1c87`.
- `analysis/parity/par01_agent36/entry_input_diff_v2.json` — machine-readable
  verifier summary (identity table, anchors checked, hashes, raw original pins);
  8,887 B, sha256
  `daf2527834dbeea3a75b8349867d234ed8df53f608086cbf04ac51583e26b2f5`.
- `reports/helpers/par01-agent-36.md` — this report.

## Verification

All commands run from `C:\dgps4-a36\repo` on Windows, Python 3.12.10.

1. Original cache fetch + boot evidence tool (previous session, re-confirmed
   cache present after restore):
   - `python bin\ps4-fetch.py ensure` -> `Extracted 107 files into C:\dgps4-cache\original`.
   - `python tools\verify_boot_evidence.py --original C:\dgps4-cache\original`
     -> `PASS checks: 366`, `OK: all recorded evidence offsets/hashes verified`.
2. Legacy verifier run (previous session, output log preserved):
   - `python -X utf8 analysis\parity\par01_agent36\verify_entry_inputs.py --original C:\dgps4-cache\original`
     -> `PASS checks: 465`, `FAIL checks: 0`, `RESULT: PASS`; log 40,450 B
     sha256 `0033705e...`. (First run had 7 wrong anchor line numbers; fixed and
     re-run to 465/0 — script itself was lost in checkpoint restore, log kept.)
3. Re-implemented verifier (this session):
   - `python -X utf8 analysis\parity\par01_agent36\verify_entry_inputs.py --original C:\dgps4-cache\original --log-out analysis\parity\par01_agent36\verify_output_original_cache_v2.log --json-out analysis\parity\par01_agent36\entry_input_diff_v2.json`
     -> `PASS checks: 462`, `FAIL checks: 0`, `RESULT: PASS` (exit 0).
   - Verified sections: 25 source-identity checks (canonical vs candidate vs
     main), 285 line anchors across 25 candidate files, 11 evidence hash/byte
     pins, `boot_config.json` semantics (schema, default en, show_splash false,
     splash_skippable true, 15 languages, 3 logo movies, 8 timing values, switch
     defaults/parse rule, Boot.Boot maps, notice keys), `boot_sequence.json`
     semantics (two ini extraction hashes, 15 config-evidence facts, 13 exe
     string offsets, first-run/subsequent-run, u1-u7, defaults), `engine.json`
     semantics (UE 5.8 CL-58902052, 9 switch counts, maps, launcher/shipping
     sizes, steam_settings assessment), p95 payload pins (3 boot pins, 422/321
     totals, eboot, 3 uniform720 manifests, `final_verdict` BLOCKED, bootslice
     positive values, p95 report claims), doc-drift checks, and raw original
     cache checks (7 file sizes/sha256, PE32+ x86-64 magic/machine, entry RVA
     `0x67cb628`, 9 switch ascii/utf16le counts, 14 absent switches, UTF-16
     ` -NoEOS` @ `0x7554ae0`, `NOSPLASH` count 1,
     `WindowsApplication.ShowSplash` count 1, `-language` hits == HTTP
     `accept`/`content` headers at `0x807b52e`/`0x807b5cf`, `steam_appid.txt`
     `4150720`).
4. Raw original README/shipped binary facts reproduced directly:
   shipping exe 151,393,064 B sha256 `9c657b7870...5aa082`, entry RVA
   `0x67cb628`; launcher 736,048 B `dfbaba08...`; pak 592,471,391 B
   `5ce71aed...`; ucas 390,163,568 B `03a5b87e...`; utoc 849,459 B
   `6a4290fe...`; global.ucas 3,485,872 B `40c9c3bb...`; global.utoc 842 B
   `df13f8e8...`; steam_appid `4150720`.

**What failed / limits (truthful):** no PS4 console was available
(console verdict BLOCKED/PENDING for every row); host-side static/source and
committed-evidence verification only; the previous session's 56 KB script was
lost by the checkpoint restore and the re-implemented verifier runs 462 checks
vs the preserved log's 465 (same assertions grouped slightly differently); the
original 465-check run is cited via its preserved output log, not the lost
script. No runtime source defects were fixed here (audit row); the 4 blockers /
mismatches above are handed to fix tasks (`fix01` boot flow, `fix02` entry
wiring, `fix09` manifest/movie, `fix10` save codec) and the owner.

## Handoff / Next steps

- **Owner a3 / fix02 (P01-D):** connect `RuntimeEngine::run_boot_to_title` to a
  persistent BootSaveStore (`use_persistence_save=true`, save root, decouple
  `want_persistence` from `write_outputs` at `boot_slice.cpp:1916`), share one
  `PersistenceService` instead of two, add two-process first-run/second-run
  test. Add PS4 system-language query + validate `--language` against the 15
  codes. Accept/ignore UE-style switches (`-NoEOS`, `-d3d11`, `-d3d12`, `-dx12`,
  `-fullscreen`, `-log`, `-nullrhi`) or map `-NoEOS` to offline; fix
  `ps4_entry.cpp:144` `after_separator`; define `--max-frames=0`.
- **fix09:** regenerate tracked `analysis/video/prepared_movies_manifest.json`
  to uniform720 `370f53cf` (canonical payload already correct) and keep 3-copy
  layout consistent.
- **Docs owner (p94):** fix `docs/ps4/runtime_entry_v2.md` L43-45, L186-190,
  L210-213 and `docs/ps4/movie_preparation.md` policy drift.
- **Console:** verify `/data` save write, splash/first-frame, and canonical PKG
  `c1d9a22a` boot on a physical PS4; nothing in this row is console-PASS.
- **Cross refs:** a32 (original entry xrefs + duplicate dgpack mount/sync boot),
  a49 (dynamic init/shutdown/telemetry trace), a37/a5 (P01-A `/app0` closure and
  launch-switch mismatches), a24/a18/a43 (P01-C pins/negatives).
