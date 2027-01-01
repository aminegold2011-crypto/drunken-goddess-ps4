# fix05 helper agent-15 — P93-05 /app0 runtime inputs + p91 RuntimeEngine wiring audit

## Summary

Independent, read-only audit of the package tree / staging manifest / build source behind the
p93 single-file package (`IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`, sha256 `c1d9a22a...`,
2,784,952,320 B) and the p91 `RuntimeEngine` entry wiring (`6d4211a`), compared against the
original Windows UE 5.8 shipping artifacts under `C:\dgps4-cache\original`.

- **Verdict: `PASS_WITH_OPEN_GAPS`** — 82 checks: **53 PASS, 0 FAIL, 13 OPEN, 16 INFO**.
- All `/app0` runtime inputs required by the builder/entry (UI layouts/textures/fonts/story/
  audio/config/movies/manifests/shaders) **are present in the p93 staging report**, with exact
  byte/sha256 reconciliation against the uniform720 movie manifest, `bundle_v2` manifest, font
  atlas manifest, widget layout index, shader manifest and `reproduce.sh`.
- The p91 `RuntimeEngine` + p92 input-driven `RuntimeEntryBridge` wiring is present in the
  build-tree source at `5ad3c14a` and matches all 12 a17 source pins.
- The audit found **no FAIL-level regression in packaging/input integrity**, but recorded 13
  OPEN gaps that block a faithful playback PASS: build source is branch-local (p93 evidence
  branch lacks p91/p92), p16 delta absent, **no `VideoService::play()` call** and missing
  `tickBootVideo` backend in `src/ps4_app`, empty `VideoServiceConfig{}` in
  `RuntimeEngine::Impl`, 720p transcode vs original 1080p/1440p sources, p91 docs drift, stale
  repo default manifest, p93 report OpenH264-OFF residual, closure viewport override, and
  PS4 console hardware PENDING.

Method / scope: stdlib-only Python (`repo/tools/ps4/p93/agent15/verify_p93_05_runtime_inputs.py`)
reads git objects from the local clone (pinned refs below) and hashes/byte-scans the original
game files locally. No PKG/ELF was extracted or executed on this RDP and no PS4 console run was
performed here; p93/a17 closure results are recorded as **cited_not_rerun**. No owner/peer
production code or reports were modified.

Pinned refs used: build source `5ad3c14af19980e608cbaf7f840f82773c52d967`, p91
`6d4211a677f80b335d576c0be6a12a5e36df1bd3`, uniform720 manifest commit
`56097fe2f20ebd6891d40dbc40ccdccbbf342efc`, p93 evidence branch/`origin/agent-51/p93`
`d8d0a25f634d0058f6997891dc3a73ffde1f6945`, a17 evidence `origin/agent-17/help-p93`
`32aae23a49b40068062c17c9c1564b7ab74d3217`, `origin/main`
`c51e21314b54c6527e39877aeffbe926511fe54d`.

## Findings

### 1. Provenance / build source

| Check | Result | Evidence |
|---|---|---|
| p91 `6d4211a` ancestor of build `5ad3c14a` | PASS | `git merge-base --is-ancestor` rc=0 |
| p91/p92 contained in `origin/agent-51/p93` tip | **OPEN** | tip `d8d0a25f` is not a p91 descendant; its `src/ps4_app/ps4_entry.cpp` is the legacy pre-p91 shell (5,369 B, no `RuntimeEngine`). Package source `5ad3c14a` is only reachable from helper/build refs |
| `5ad3c14a` reachable from `origin/main` | INFO | false (branch-local build commit) |
| uniform720 manifest commit `56097fe2` in build/p93 history | INFO | false; manifest bytes only enter the package as a staging override |
| p16 delta `b713d4ef` in `5ad3c14a` | **OPEN** | false; p16 search-collection/native-rules fixes (U10/U11/U18/U19) are not in the package source |
| fix05 helper tip `50a60f91` based on `5ad3c14a` | INFO | true |

Build-tree `src/ps4_app` at `5ad3c14a` has 16 files (p91 baseline 14 + p92 `runtime_entry_flow.cpp/.h`).
Key source hashes (also matching a17's 12/12 `source_hashes` pins):

- `ps4_entry.cpp` 21,405 B `a715ed79f6fa07115efd932d25793fe0d7994572796bc5757b3c0c0687ea86e8`
- `ps4_runtime_ports.cpp` 33,150 B `0f8cbf69a1df8c9e482b141dded78af2b28443fead7d2576d1d12d322d980143`
- `runtime_engine.cpp` 37,888 B `fa426480a5fa03e60aab9fb99cf73d04aa38ed74088a472c8126e6b2fe0b5b37`
- `runtime_entry_flow.cpp` 3,667 B `044a12ec41329139d976e779af20610de2d1e44dc80e24f74e985b30146e7b6d`

### 2. Release metadata integrity (all data read from git; binaries not fetched locally)

- `SHA256SUMS.txt` 646 B `ff70bcb4a9e0...` — 5 entries; matches the 4 metadata blobs and pkg
  `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755` (2,784,952,320 B).
- `package-report.json` 272,190 B `acecfb6f...` — schema `dg.ps4-package-report/1`, status
  `ok`, mode `full`, generated `2027-01-01T00:26:57Z`; reports ELF
  `a1b86d9f9535428e...` 8,561,560 B, EBoot `38ff5b9e...` 6,904,240 B, pkg magic `7f434e54`.
- `build-info.txt` 2,776 B `2f973fc0...` — 69 keys; pins for ELF/EBoot/PKG/bundle
  manifest `e74af7a2...`/uniform720 manifest `370f53cf...`/report sha all match.
- `release-manifest.json` 789 B `73240031...` — 3 referenced metadata blobs match bytes+sha.
- `reproduce.sh` 96,268 B `7f539d3a...` — `repo_commit_at_build='5ad3c14af19980e...'`,
  `PS4_PACKAGE_MODE='full'`, 313 unique `extra_file_at_build` rows.

### 3. `/app0` staging inventory (p93 package-report staging)

- 423 files = 321 extras (314 kind `extra`, 7 `shader`) + 96 assets (10 `pack`, 85 `loose`,
  1 `manifest`) + 6 core files (`eboot.bin`, `sce_sys/param.sfo` generated, `sce_sys/icon0.png`,
  `sce_sys/about/right.sprx`, `sce_module/libc.prx`, `sce_module/libSceFios2.prx`).
- Byte sums match reported fields: total 2,762,861,862 = extras 191,388,946 + assets
  2,564,321,471 + core 7,151,445; extras/assets are disjoint and both subset of `files`; all
  423 paths unique.
- All 21 required runtime paths present: `eboot.bin`, `assets/manifest.json` (1,131,680 B
  `e74af7a2...`), `analysis/ui/runtime/ui_texture_index.json` (56,881 B `4da351c2...`),
  `analysis/ui/runtime/p18_flow_bindings.json` (294,157 B `33400a83...`),
  `analysis/ui/widget_inventory.json` (1,085,431 B `737f6649...`), `analysis/ui/layouts/index.json`
  + `screens.json` + `README.md`, `analysis/fonts/font_atlas_manifest.json` (4,096,679 B
  `85f200d7...`), `data/ui/font_manifest.json` (57,142 B `b5d3d624...`),
  `data/ui/font_cmap_ranges.json`, `analysis/gameplay/story_bundle.json`,
  `analysis/gameplay/blueprint_probe.json`, `analysis/gameplay/extracted/event_scripts/title.json`,
  `data/audio/audio_cue_manifest.json`, `data/config/boot_config.json`,
  `analysis/video/video_inventory.json`, `data/localization/localization.json`, 3 manifest copies,
  and `movies/`+`assets/video/` payloads.
- Directory counts: font atlas 47 `.r8` pages (all match manifest bytes+sha), layouts 104 files
  (101 widget JSONs from `index.json` packages all staged, + `index.json`, `screens.json`,
  `README.md`), `analysis/ui` 108, `assets/video` 85, `movies/movie_*` 85, `assets/packs` 10,
  `assets/shaders` 7 (all 7 match a17 p92 shader manifest bytes+sha).
- `bundle_v2` manifest `e74af7a2...` (2,681 entries = 10 packs + 85 loose) matches staged
  `assets/manifest.json`, all 10 `assets/packs/*.dgpack`, and all 85 `assets/video/*` (loose
  bytes 118,386,369).
- `reproduce.sh` 313 rows equal staging extras minus exactly 8 generated rows (7 shaders +
  `assets/prepared_movies_manifest.json`).
- Staged tracked files vs build tree `5ad3c14a`: 174 compared, 173 identical, 1 overridden
  (`analysis/video/prepared_movies_manifest.json`, replaced by the uniform720 manifest); extras
  reconciliation: 180 tracked at build (179 identical, same 1 override), 141 untracked generated
  payloads (47 atlas, 85 movies, 7 shaders, `assets/prepared_movies_manifest.json`, and
  `movies/prepared_movies_manifest.json` copy dedupe).
- Three manifest copies (`movies/`, `assets/`, `analysis/video/`) are uniform720 sha
  `370f53cf05afeefb...` 292,017 B; stale default manifest sha `1df0c144...` is **not** staged.

### 4. p91/p92 entry wiring in `5ad3c14a` source

Verified by token + structural checks in `ps4_entry.cpp`, `ps4_runtime_ports.cpp`, `runtime_engine.cpp`,
`runtime_entry_flow.cpp`, `src/core/cli.cpp`:

- Pass: defaults `kDefaultRepoRoot="/app0"`, `kDefaultAssetRoot="/app0/assets"`,
  `kDefaultLanguage="en"`; 6 launch options (`--replay`, `--save-root`, `--asset-root`,
  `--repo-root`, `--movies-manifest`, `--language`, both `--k v` and `--k=v`, `--` separator).
- Pass: manifest candidate order explicit → `/app0/movies/prepared_movies_manifest.json` →
  `asset_root + "/prepared_movies_manifest.json"` → `/app0/prepared_movies_manifest.json` →
  `repo_root + "/analysis/video/prepared_movies_manifest.json"` (source offsets 6173/6225/6278/6323).
- Pass: `RuntimeEngine engine(...)`, `RuntimeFacade facade`, `engine.attachTelemetry`,
  `engine.initialize`, `engine.start`, `facade.start`, `facade.pump(ports, options.max_frames)`,
  `finishStateTelemetry`, `shutdown`; p92 bridge (`RuntimeEntryBridge`, `drawEngineOverlay`,
  `dispatchEntryFlowInput`, `engine->renderOverlay(*sink`, `D04RenderSink`, `overlay_callback`,
  `engine->tick(dt)`).
- Pass: fail-closed `allow_missing_assets = false` (overrides header default `true`),
  `enable_boot_slice/ui/story/gameplay/overlay_render = true`, `write_boot_outputs = false`,
  `replay_boot_flow = false`; CLI preflight (`parse_cli`, `run_console_commands_check_cli`,
  `simulate_fatal`, `--help/--version/--self-test/--console-commands-check/--max-frames/telemetry`).
- Pass: `ps4_runtime_ports.cpp` defaults (`/app0`, `/app0/assets`, `DrunkenGoddessReflux`) and
  `video_config.paths.app0Root = kApp0Root;`.
- **OPEN**: no `.play()`/`->play()` call site in `src/ps4_app` at `5ad3c14a` (0 sites) and
  `tickBootVideo`/`BootLogoVideoBackend` absent — live decode wiring not in this build source.
- **OPEN**: `runtime_engine.cpp` line ~518 creates its own `VideoService` with
  `VideoServiceConfig{}` (empty `app0Root`, no `setPathConfig`), while `Ps4RuntimePorts` creates
  a second `/app0`-configured `VideoService`; playback through the engine-owned instance would
  fail path resolution. Re-confirmed locally in source (matches a17 observation).

### 5. Movies / uniform720 manifest

- Uniform720 manifest `370f53cf...` (292,017 B, blob at `56097fe2:reports/evidence/p93/agent12/prepared_movies_manifest.uniform720.json`):
  schema `dgps4.prepared-movies.v1`, policy `uniform720`, task `e10`, generator
  `tools/ps4/prepare_movies.py`, 85 inputs / 85 outputs, passed 85 failed 0, input bytes
  484,012,981, output bytes 118,386,369, outputs all 1280x720 High@L4.0. Recomputed pack digest
  (sha256 of per-movie lines `index\taction\tinput_sha\toutput_sha\tbytes`) =
  `a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa` (matches summary).
- 85 `assets/video/movie_XX.mp4` + 85 `movies/movie_XX.mp4` staged files match manifest output
  sha256/bytes (118,386,369 B per set).
- Boot logo variants (`boot_config.logo_media.movies` independently matches manifest input
  sha/bytes): EN/JP/SC originals 1920x1080 High@L4.2 24/1 973 frames 40.541667 s, 83,715,183 /
  83,685,215 / 53,918,832 B → prepared `movie_68/69/70.mp4` 1280x720 High@L4.0 973 frames
  40.541667 s, 20,567,661 / 20,693,764 / 20,171,956 B.
- Notice fam clip: `boot_config.logo_media.fam_clip.name = T_FAM_STANDBY_A_TYPEC_07`
  (2560x1440 Main@L5.0 24 fps 24 frames 1.0 s, 445,146 B `b57ec5a2...`) → manifest index 60
  `movies/movie_60.mp4` 1280x720 24 frames 1.0 s 84,073 B `559eeef4...`.
- Language map: default `en`, `ja→JP`, `zh-Hans→SC`, rest EN (matches entry `kDefaultLanguage`).

### 6. Original-vs-port entry-flow comparison (also in JSON `entry_flow_comparison`)

Original files locally hashed (all match pins): exe 151,393,064 B `9c657b78...`; pak 592,471,391 B
`5ce71aed...`; ucas 390,163,568 B `03a5b87e...`; utoc 849,459 B `6a4290fe...`; global.ucas
3,485,872 B `40c9c3bb...`; global.utoc 842 B `df13f8e8...`.
Token scans (mmap ASCII unless noted):

- exe: `ElectraPlayer` 14, `DrunkenGoddessReflux` (utf-16le) 1, `-fullscreen` (utf-16le) 1;
  `T_PRERENDER_OP` 0, `Movie/Logo` 0, `prepared_movies_manifest` 0, `/app0` 0, `Boot.umap` 0
  (port layout flags/paths are port-only).
- pak: `T_PRERENDER_OP` 3, `Movie/Logo` 1, `T_PRERENDER_OP_EN.mp4` 1, `ElectraPlayer` 4,
  `prepared_movies_manifest` 0.
- ucas: `T_PRERENDER_OP` 9, `Movie/Logo` 10, `CS_Title_NewGame` 2, `ElectraPlayer` 3.
- utoc: `T_PRERENDER_OP` 3, `T_PRERENDER_OP_EN` 1, `BP_GameMode_Boot` 1,
  `BP_PlayerController_Boot` 1, `CS_Title_NewGame` 1, `Boot.umap` 1.

| Aspect | Original | Port / package | Status |
|---|---|---|---|
| Boot engine | UE 5.8 Win64 exe, `Boot.umap`, `BP_GameMode_Boot`, `CS_Title_NewGame` | native PS4 ELF `a1b86d9f...` 8,561,560 B driven by `ps4_entry.cpp` `RuntimeEngine`/`RuntimeFacade` | PORT_REIMPLEMENTATION |
| Boot media | ElectraPlayer tokens in exe/pak/ucas; original movie files in pak | `VideoService` manifest load only; 0 `.play()` calls in `src/ps4_app`; p93 report cites OpenH264 OFF | **OPEN** |
| Logo movies | EN/JP/SC 1920x1080 High@L4.2 973f 40.541667 s AAC | `movie_68/69/70` 1280x720 High@L4.0 973f 40.541667 s AAC | **OPEN** (720p transcode; visual parity unverified) |
| Notice clip | 2560x1440 Main@L5.0 24f 1.0 s; notice timeline extracted | `movie_60` 1280x720 24f 1.0 s; `boot_sequence.h` defaults fade_in 0.25 / hold 0.75 / min_input 0.5 / timeout 5.0 s (comments say only logo fallback 40.541667 confirmed) | **OPEN** (timeline/scale parity) |
| Launch options | no `/app0`, `prepared_movies_manifest` tokens | 6 PS4 runtime options + core CLI, candidate order verified | EXPECTED_DIVERGENCE |
| Manifest source | 85 source mp4s 484,012,981 B / 354.18329 s | repo default manifest stale `1df0c144` 165,744 B; package override `370f53cf` 292,017 B | **OPEN** |
| Viewport | source up to 2560x1440/1920x1080 | entry default 1280x720; closure_a44 ran 1920x1080 override (16 frames, 2,073,600 px) | **OPEN** |
| Language | en default, ja→JP, zh-Hans→SC | same mapping in staged `boot_config.json` + `--language` | ALIGNED |
| Entry docs | n/a | `runtime_entry_v2.md` still p91 (sha `8d5ea5d9...`, 14,105 B); source has p92 bridge tokens | **OPEN** |
| Provenance/residuals | n/a | p93 tip lacks p91/p92; p16 absent; successors 515bfc8f/881542f9 not adopted | **OPEN** |
| VideoService config | n/a | engine-owned empty `VideoServiceConfig{}` vs ports `/app0` instance | **OPEN** |

Docs checks: `runtime_entry_v2.md` at `5ad3c14a` has same sha256 as p91 (unchanged since p91),
section 5 table has 12 paths (10 `/app0/...`, 2 runtime dirs) — all 10 `/app0` paths present in
staging; doc still says these are **PENDING** in staging scripts (stale); `/data/<app>/save` and
`/temp0/<app>/cache` conventions match `src/platform/paths.h` comments.

### 7. Cited-not-rerun closure evidence and residuals

- a13 `closure_a44.json` (blob `5f69cc88...`, 11,751 B): 50/50 checks, boot phase `title` after
  2482 ticks, 85 movies, 2681 asset entries, 8 stages rendered, 16 frames, config viewport
  1920x1080.
- a13 `staging_boot_cases.json` (blob `363cbc53...`): 4 cases (321-file base + 3 boot pins =
  positive; base negative) — negative control `closure_negctl_missing3.json` fails with
  `AssetMissing: missing asset: Boot.umap`.
- a27 candidate audit/ledger on pkg `c1d9a22a`: 10/10 artifact checks, 1 open gap, verdict PASS.
- a17 canonical summary blob `ac509c42...`: pkg `c1d9a22a...` 2,784,952,320 B.
- p93 owner report residuals: **OpenH264 OFF in final ELF** (decode hook returns null; ON
  variant 9,092,056 B not adopted), console/hardware PENDING, repo default manifest stale,
  p16 delta not merged, successor candidates not adopted.

## Changes

- **Added** `tools/ps4/p93/agent15/verify_p93_05_runtime_inputs.py` (80,543 B, sha256
  `c5d3ee4c18f6df4c3ce79b8e4e0c3d2046012f32d2f5e024bef284ad26aefbc9`) — stdlib-only, read-only
  audit script (`--repo`, `--original-root`, `--json-out`; exit nonzero only on FAIL).
- **Added** `reports/evidence/fix05/agent15/p93_05_runtime_inputs_audit.json` (67,849 B, sha256
  `f3e42ad066a6421ef87a7266bb1fef9424a625f033ae5ae6357e763254efebba`) — full 82-check evidence,
  source hashes, original-file hashes, token counts, entry-flow comparison rows.
- **Added** this report `reports/helpers/fix05-agent-15.md`.
- No production source, package metadata, owner/peer report, or original game file was modified
  or committed. Branch: `agent-15/help-fix05`.

## Verification

Local commands (workspace `C:\dgps4-a15`, Python 3 on Windows, git objects already fetched):

```powershell
python bin\ps4-git.py ensure-clone
python bin\ps4-git.py start-task 15 fix05 --helper
python bin\ps4-fetch.py ensure
python repo\tools\ps4\p93\agent15\verify_p93_05_runtime_inputs.py `
  --repo repo --original-root C:\dgps4-cache\original `
  --json-out repo\reports\evidence\fix05\agent15\p93_05_runtime_inputs_audit.json
```

Observed result (exit code 0):

```text
VERDICT: PASS_WITH_OPEN_GAPS  counts={'PASS': 53, 'FAIL': 0, 'OPEN': 13, 'INFO': 16}  checks=82
```

Locally verified in this run: all pinned refs resolve; provenance ancestry; 12/12 a17 source
hashes; 15 source-wiring token groups; metadata blob hashes/crosschecks; package-report staging
counts/sums/subsets; 21 required `/app0` paths; 47 font atlas pages; 101 layout packages; 3
manifest copies vs stale manifest; 10 packs + 85 loose bundle_v2 reconciliation; 7 shaders vs
a17 manifest; 85/85 uniform720 manifest + recomputed pack digest; 85+85 staged movie sha/bytes;
3 logo variants and fam clip metadata; language map; docs section 5 path table; 5 original file
size/sha pins + global.utoc; 4 original token scans (exe/pak/ucas/utoc).

Cited-not-rerun (not executed on this RDP): p93 package build/staging run, a13 closure/negative
control/staging boot cases, a17 canonical package verification and shader extraction, a27
candidate audit, ELF/OpenH264 state, and any PS4 console/hardware behavior.

Open gaps (all recorded in JSON `summary.open_gaps`):

1. `provenance.p93_branch_carries_p91_p92` — merge p91+p92 into p93 delivery branch.
2. `provenance.p16_delta_in_build` — merge p16 `b713d4ef` search fixes and rebuild.
3. `wiring.video_play_calls` — no `VideoService::play()` invocation in `src/ps4_app`.
4. `wiring.engine_video_service_empty_config` — unify engine/ports `VideoService` on `/app0`.
5. `wiring.live_boot_video_backend` — add `tickBootVideo`/`BootLogoVideoBackend` wiring.
6. `movies.logo_720p_downgrade` — 1080p originals shipped as 720p; verify/decide parity policy.
7. `movies.notice_720p_downgrade` — notice fam clip transcode + timeline parity (a19 slice).
8. `docs.p92_bridge_drift` — update `runtime_entry_v2.md` for p92 bridge.
9. `docs.sec5_stale_pending` — remove stale PENDING staging claim after package merge.
10. `residual.openh264_off` — build shipped ELF with `DG_VIDEO_ENABLE_OPENH264=ON`.
11. `residual.console_hardware` — PS4 console install/boot/playback/crash verification PENDING.
12. `residual.closure_viewport_override` — closure should also cover compiled 1280x720 default.
13. `residual.stale_repo_default_manifest` — commit uniform720 manifest (or pointer) to repo.

## Handoff / Next steps

- **Owner a44 / integrator a51:** base the next candidate on a commit that contains p91 + p92
  + p93 staging + p16 (`b713d4ef`), build with `DG_VIDEO_ENABLE_OPENH264=ON`, and land the
  uniform720 manifest as the tracked `analysis/video/prepared_movies_manifest.json` (or a
  checked-in generator/pointer) so a clean rebuild without extra staging overrides packages
  the same inputs (`370f53cf...`, 292,017 B, 85 movies) that a13/a17 tested.
- **Decode/integration helpers (a2/a13/a33/a55 stack):** adopt the single `/app0`-configured
  `VideoService` (`Ps4RuntimePorts`) in `RuntimeEngine::Impl` (remove empty
  `VideoServiceConfig{}`), wire `.play()` and `tickBootVideo` into `ps4_entry.cpp`/engine tick,
  and re-run the launch fail-fast evidence so the OPEN wiring rows flip to PASS in the build tree.
- **a19 / boot parity owner:** close `movies.notice_720p_downgrade` (fam clip source 2560x1440
  Main@L5.0 vs `movie_60` 1280x720; confirm fade/hold timeline against original data) and the
  logo 720p decision with captured/decoded evidence.
- **Docs:** update `docs/ps4/runtime_entry_v2.md` to the p92 `RuntimeEntryBridge` flow and
  replace the stale §5 "PENDING" wording with the shipped staging layout (my audit script's
  `docs.sec5_paths_staged` check can be rerun as a guard).
- **Final gate:** rerun
  `python repo\tools\ps4\p93\agent15\verify_p93_05_runtime_inputs.py --repo repo --json-out ...`
  against the rebuilt package metadata (update pinned refs in the script header to the new
  candidate), then execute the PS4 console test and record hardware evidence separately; until
  then console items stay PENDING and this audit remains `PASS_WITH_OPEN_GAPS`, not PASS.
