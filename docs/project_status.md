# Drunken Goddess Reflux PS4 port - canonical project status

Status snapshot: 2026-12-29, based on `origin/main` at commit `c8edad6` and a board
listing taken at `2026-12-29T18:49:25Z` (`python bin\fleet-board.py list --json`).
This document is the single source of truth for what is verified, what is merged,
which tools/formats are canonical, and what remains open. Task reports live in
[`../reports/tasks/`](../reports/tasks/).

## 0. Counts at a glance (snapshot `2026-12-29T18:49:25Z`)

- **Board (`board/tasks.json`):** 140 tasks - **137 done**, **2 claimed**
  (`b16`, `q07` at snapshot), **1 open** (`q08`), 0 open HELP/helper
  requests.
- **Reports in `reports/tasks/` at `c8edad6`:** 137 Markdown reports plus
  `d11-timing-report.txt`. This task adds `reports/tasks/q07.md` -> **138
  Markdown reports** in the committed tree. Existing reports cover every
  board-done task, including `r11` and `s10` (both merged into `a9d0fe5`).
- Missing local reports at snapshot: `b16` (claimed, no pushed branch/report),
  `q08` (open), and `q07` (added by this delivery).
- Note on timing: once `q07` is marked done on the board, board counts become
  **138 done / 1 claimed / 1 open**, while the committed report tree holds
  **138 `.md` files** (137 + `q07.md`, matching all 138 board-done tasks).
  `b16` remains claimed without a report on `main`; `q08` remains open. The
  initial `18:19:33Z` snapshot had 136 done / 3 claimed / 1 open with `r11`
  and `s10` not yet merged; both completed and were merged into `origin/main`
  (`a9d0fe5`) during this task, and this document reflects the refreshed
  `18:49:25Z` snapshot. After those merges, `origin/main` advanced to `c8edad6`
  with two CMake-only configure fixes (`504e933`, `c8edad6`: define
  `dg_fam_integration` after `src/runtime` and rename the remaining
  `dg_runtime` link references to `dg_video_runtime`); no docs or reports
  changed after `a9d0fe5`.

| Area | Total | Done | Claimed | Open |
| --- | ---: | ---: | ---: | ---: |
| analysis | 11 | 9 | 1 (`q07`) | 1 (`q08`) |
| assets | 24 | 24 | 0 | 0 |
| core | 34 | 34 | 0 | 0 |
| extraction | 12 | 12 | 0 | 0 |
| gameplay | 32 | 31 | 1 (`b16`) | 0 |
| ps4 | 27 | 27 | 0 | 0 |
| **Total** | **140** | **137** | **2** | **1** |

## 1. Verified facts about the original Windows build

| Fact | Verified value | Evidence |
| --- | --- | --- |
| Engine | **Unreal Engine 5.8** (`++UE5+Release-5.8-CL-58902052` in shipping exe); packages are cooked unversioned and require a `.usmap` generated from the exe | [a01](../reports/tasks/a01.md), [a07](../reports/tasks/a07.md), [b02](../reports/tasks/b02.md) |
| Shipping exe | `PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`, 151,393,064 bytes | [a01](../reports/tasks/a01.md), [tools/ue5/README.md](../tools/ue5/README.md) |
| Legacy `.pak` | **Version 12**, footer magic `0x5A6F12E1`, 592,471,391 bytes; index at offset 592,148,378 / 76,402 bytes; 4,633 entries (590,311,970 stored / 733,145,783 uncompressed); 1,592 Oodle + 3,041 stored; not encrypted; all 4,633 entry SHA-1 hashes verified | [a04](../reports/tasks/a04.md), [a06](../reports/tasks/a06.md), [analysis/pak/README.md](../analysis/pak/README.md) |
| IoStore main container | `.utoc` TOC **v8**, header `0x90`; 5,970 chunks (4,201 ExportBundleData, 1,162 BulkData, 604 ShaderCode, 2 ShaderCodeLibrary, 1 ContainerHeader); 4,201 packages; not encrypted; block BLAKE3 verified | [a02](../reports/tasks/a02.md), [a03](../reports/tasks/a03.md), [a06](../reports/tasks/a06.md), [analysis/iostore/README.md](../analysis/iostore/README.md) |
| IoStore global container | `global.utoc` / `global.ucas`: 1 `ScriptObjects` chunk, 3,485,858 bytes, no directory index | [a02](../reports/tasks/a02.md), [a03](../reports/tasks/a03.md) |
| Directory index | 5,365 indexed files (4,179 `.uasset`, 1,162 `.ubulk`, 22 `.umap`, 2 `.ushaderbytecode`); complete package/chunk map committed | [a03](../reports/tasks/a03.md) |
| Compression | Oodle + stored blocks on both container types; no container encryption. Oodle decoding requires a user-supplied runtime DLL (not committed; `--oodle-dll` / `DG_OODLE_DLL`) | [a06](../reports/tasks/a06.md), [a02](../reports/tasks/a02.md) |
| Typed cooked packages | CUE4Parse `1.2.2.202612` with `GAME_UE5_8` loaded 4,201/4,201 packages (0 failures; 4,179 `.uasset` + 22 `.umap`), 18,404 exports, 47,844 properties; generated `.usmap` SHA-256 `d43af4f51953947968efc9240a9eb132e35e58495910d6eb671f879fc08ad0de` (not committed) | [a07](../reports/tasks/a07.md) |
| Extraction wrapper | Pinned `repak_cli 0.2.3` + `retoc_cli 0.1.5`; 4,201 packages converted to legacy with `--no-shaders`; shader-library `to-legacy` fails on UE 5.8 (`failed to fill whole buffer`) | [a01](../reports/tasks/a01.md), [tools/ue5/README.md](../tools/ue5/README.md) |
| Gameplay asset inventory | 406 DataAsset/DataTable-like rows under `/Game/Bacchus`: 257 `gameplay_data` + 149 `other_dataasset_derived`; 401 DataAsset-derived rows match a07; 5 representative assets decoded with real typed values | [b02](../reports/tasks/b02.md), [analysis/gameplay/data_assets.json](../analysis/gameplay/data_assets.json) |
| EventScript inventory | 217 cooked assets (189 `/Game/Bacchus/EventScript` + 28 related); 126 `CBS_ScriptAsset` scripts with 3,057 ordered top-level command/comment nodes, 3,364 nested subobjects | [b04](../reports/tasks/b04.md), [analysis/gameplay/event_scripts.json](../analysis/gameplay/event_scripts.json) |
| Movies | 85 MP4 files in the legacy `.pak`, 484,012,981 bytes, 354.183 s; all H.264 (`avc1`) yuv420p; 66 are 2560x1440 Main@L5.0 and need 1080p/L4.2 transcoding, 18 can be copied, 1 needs faststart remux | [e04](../reports/tasks/e04.md), [analysis/video/extracted_manifest.json](../analysis/video/extracted_manifest.json) |
| Original file hashes | Shipping exe `9c657b78...`, pak `5ce71aed...`, ucas `03a5b87e...`, utoc `6a4290fe...`, global.ucas `40c9c3bb...`, global.utoc `df13f8e8...` | [tools/ue5/README.md](../tools/ue5/README.md), [a06](../reports/tasks/a06.md) |

## 2. Integrated work and task inventory (wave3 tree at `c8edad6`)

`origin/main` now contains the merged wave2 and wave3 trees: all runtime
libraries integrated into the root CMake build (`i01`), the complete converted
asset pipeline (`x01`-`x13`), gameplay/runtime integration modules, the host
runtime shell (`r11`) and PS4 video presenter (`s10`) merged in `a9d0fe5`, the
PS4 runtime entry and packaging/device tooling (`s11`-`s15`), and the
verification and hygiene gates (`q01`-`q06`). Every board-done task has its
report on `main`.

### 2.1 Wave3 integration highlights

| Area | Key integrated deliverables and reports |
| --- | --- |
| Extraction and source analysis | Original toolchain and probes `a01`-`a14`; gameplay/story/UI/input research `b01`-`b20` (including `b18` boot evidence, `b19` input mapping, `b20` save fields; `b16` claimed at snapshot). See the per-task table in section 2.3. |
| Converted asset pipeline | Master orchestrator `x12` ([report](../reports/tasks/x12.md), [docs/ps4/bundle_build.md](ps4/bundle_build.md)); converters/fragments `x01` textures, `x02` audio, `x03` fonts, `x04` localization, `x05` gameplay, `x06` story, `x07` UI layouts, `x08` models/materials, `x09` flipbooks, `x10` video, `x11` config ([reports in section 2.3](#23-complete-board-task-inventory-140-tasks)); `x13` pre-baked font atlases ([docs/ui/font_atlas.md](ui/font_atlas.md)). Reference metadata committed under [`analysis/bundle/`](../analysis/bundle/README.md). |
| Runtime core and integration | Root CMake integration `i01`; asset registry `r10`/`r12`; UI runtime `r06`/`r13`; gameplay rules/session `r03`/`r14`-`r19`; audio `r20`; video `r21` and A/V sync `r25`; localization/text `r05`/`r22`; saves/settings `r04`/`r23`/`r28`; input replay `r07`, golden harness `r24`, PS4 input `r26`, EventScript VM `r02`/`r27`. Reports in section 2.3. `r11` host runtime shell `dg_runtime`/`dg_runtime_app` merged ([docs/architecture/runtime_app.md](architecture/runtime_app.md)). |
| PS4 platform, entry, packaging and device | PS4 runtime entry and concrete ports `s12` ([docs/ps4/runtime_entry.md](ps4/runtime_entry.md)); audio runtime `s11` ([docs/audio/ps4_audio_runtime.md](audio/ps4_audio_runtime.md)); telemetry/milestones `s07`/`s13` ([docs/architecture/telemetry.md](architecture/telemetry.md)); full package pipeline `s14` ([docs/ps4/packaging.md](ps4/packaging.md) section 8); standalone device probe and runbook `s15` ([docs/ps4/device_testing.md](ps4/device_testing.md) section 12); GNM renderer/PSBC integration `s08`; video presenter/bridge/flip-queue `s10` merged ([docs/ps4/video_presenter.md](ps4/video_presenter.md)); cross-compile coverage `s09`; input/audio/video/platform backends `s02`-`s06`. |
| Verification, CI and hygiene | Unified repository runner and CI gate `q01` ([tools/ci/README.md](../tools/ci/README.md)); hygiene audits `q02`/`q05`; all-module GCC/MSVC CI `q03`; asset-pipeline CI gate `q04`; PS4 hardware validation workflow `q06` ([docs/ps4/release_signoff.md](ps4/release_signoff.md)); canonical docs reconciliation `e12` and this `q07`. |

### 2.2 Committed asset fragments and reference bundle

All 13 committed `dg.asset-fragment/1` documents were inventoried by `q07`:

| ID | Fragment | Producer | Entries | Bytes |
| --- | --- | --- | ---: | ---: |
| x01 | [`analysis/textures/texture_fragment.json`](../analysis/textures/texture_fragment.json) | `x01-convert-textures/1.0` | 1,101 | 843,707 |
| x02 | [`analysis/audio/audio_fragment.json`](../analysis/audio/audio_fragment.json) | `x02-convert-audio/1.0` | 890 | 509,104 |
| x03 | [`analysis/fonts/font_fragment.json`](../analysis/fonts/font_fragment.json) | `x03-convert-fonts/1.0` | 17 | 10,723 |
| x04 | [`analysis/localization/localization_fragment.json`](../analysis/localization/localization_fragment.json) | `x04-localization/1.0` | 1 | 824 |
| x05 | [`analysis/gameplay/gameplay_fragment.json`](../analysis/gameplay/gameplay_fragment.json) | `x05-gameplay-data/1.0` | 25 | 9,607 |
| x06 | [`analysis/gameplay/story_fragment.json`](../analysis/gameplay/story_fragment.json) | `x06-story/1.0` | 2 | 629 |
| x07 | [`analysis/ui/ui_fragment.json`](../analysis/ui/ui_fragment.json) | `x07-ui-layouts/1.0` | 1 | 713 |
| x08 | [`analysis/models/model_fragment.json`](../analysis/models/model_fragment.json) | `x08-convert-models/1.0` | 354 | 128,186 |
| x09 | [`analysis/flipbooks/flipbook_fragment.json`](../analysis/flipbooks/flipbook_fragment.json) | `x09-flipbooks/1.0` | 152 | 98,510 |
| x10 (action) | [`analysis/video/video_fragment.json`](../analysis/video/video_fragment.json) | `x10-video/1.0` | 85 | 57,973 |
| x10 (uniform720) | [`analysis/video/video_fragment_uniform720.json`](../analysis/video/video_fragment_uniform720.json) | `x10-video/1.0` | 85 | 58,122 |
| x11 | [`analysis/config/config_fragment.json`](../analysis/config/config_fragment.json) | `x11-config/1.0` | 5 | 2,993 |
| x13 | [`analysis/fonts/font_atlas_fragment.json`](../analysis/fonts/font_atlas_fragment.json) | `x13-bake-font-atlas/1.0` | 48 (47 texture pages + 1 data manifest) | 32,509 |

`x13` is an independent extra fragment (documented in
[docs/ui/font_atlas.md](ui/font_atlas.md)); it is not one of the `x01`-`x11`
registry fragments merged into the reference bundle below.

**Reference bundle** (`analysis/bundle/` metadata copy, recorded by `x12`,
documented in [docs/ps4/bundle_build.md](ps4/bundle_build.md)):

- Build ID `game-bundle-v1`, generated UTC `2026-01-01T00:00:00Z`, video variant
  `uniform720`; 11/11 registry fragments, 2,633/2,633 entries, 0 gaps.
- 10 packs / 2,548 packed entries / 2,424,889,454 bytes; 85 loose videos /
  118,386,369 bytes; total payload 2,543,275,823 bytes of the 2,684,354,560-byte
  (2.5 GiB) budget; headroom 141,078,737 bytes; largest pack
  `textures.dgpack` 1,064,824,576 bytes; on-disk bundle including
  `manifest.json` 2,544,387,448 bytes.
- Recorded verification by `x12`: `build_manifest.py --verify`,
  `validate_asset_manifest.py --verify-payloads`, `dgpack.py verify` on all 10
  packs, C++ `dgpack_probe` on all 10 packs / 2,548 entries, and
  `--check-determinism` 101/101 artifacts identical. Reference payloads
  (~2.5 GiB) are not committed and were not present on the `q07` agent.
- Metadata hashes in [`analysis/bundle/`](../analysis/bundle/README.md):
  `manifest.json` 1,111,625 B sha256
  `2e4720f653ec92861d2d9f07afed606812882a5b48cb08c47b95482b79afd4c8`;
  `bundle_lock.json` 21,241 B sha256
  `21a572d85ce42754ca03328aee855e018250392806a11a723e7b18469e4a64a5`;
  `sha256_index.json` sha256
  `7a8e888e32fcfda8e15de4906a3c4cee6f203943efa65d64083d2d8cb1f64d8a`;
  `SHA256SUMS` sha256
  `25e61b00f802a3c49f21b3b5e66f3f05cde853cdaff8b311952ac5df61a5271e`;
  `budget_report.json` sha256
  `b520d69ac1b4f4e622a8611daf8829f16a5b446d0407f7e60cc3a0fb17ef5701`.

**Lock-vs-tree discrepancies found by `q07`** (verified by hashing the committed
fragments against [`analysis/bundle/bundle_lock.json`](../analysis/bundle/bundle_lock.json)):

- `x01`-`x09` fragment hashes and sizes match the lock byte-for-byte.
- `x10`: lock records 60,170 bytes / sha256
  `7feb5f9410ec2d4902cef6bd00dc90c6f490ec56715912bfe8fc6ad6540f3f32`, which
  is exactly the CRLF-transcoded form of the current LF
  `video_fragment_uniform720.json` (58,122 bytes / sha256
  `326d39c7ac0981c70796d58eaac8172d4ac6044018c3a246dbee39a222308972`). Same
  content, line-ending artifact.
- `x11`: lock records sha256
  `b1655f489a84e6f487a9ac3ec8bd10e785208531e45eeff5046c1542a435d60b`
  (2,993 bytes), which matches the fragment as first committed by `x11`
  (`22fe57a`, recorded in [reports/tasks/x11.md](../reports/tasks/x11.md)).
  `b18` (`91a5edb`) later updated `data/config/input_map.json` and
  `analysis/config/config_fragment.json`; the current fragment is 2,993 bytes /
  sha256 `b00a5094386e998c961874311018a3cb2f244a5cb4fd3c5a6eaf1d8ae7dd8dd8`.
- The committed `budget_report.json` still records `resolution: overlay` for
  `x01`/`x04`/`x05` (their branches are now merged into `main`, so fresh builds
  resolve them from the repo). Because of the `x10`/`x11` drift, a fresh build
  from current `main` cannot be claimed to reproduce the committed lock hashes
  without reconciling those two entries; do not cite the reference lock as an
  exact tree fingerprint until reconciled.

### 2.3 Complete board task inventory (140 tasks)

The tables below list every board task at the snapshot (state as of
`2026-12-29T18:49:25Z`), linked to its committed report where one exists in
`reports/tasks/`. Missing reports: `b16` (claimed), `q08` (open); `q07` is
added by this delivery. `r11` and `s10` are done with their reports on `main`
(merged in `a9d0fe5`).

#### analysis (11 tasks: 9 done, 1 claimed, 1 open)

| Task (report link) | State | Title |
| --- | --- | --- |
| [a05](../reports/tasks/a05.md) | done | Engine build, plugins and module metadata |
| [a09](../reports/tasks/a09.md) | done | Loose and embedded engine files inventory |
| [e12](../reports/tasks/e12.md) | done | Documentation reconciliation and canonical project status |
| [q01](../reports/tasks/q01.md) | done | Unified repository verification runner and CI quality gate |
| [q02](../reports/tasks/q02.md) | done | Repository hygiene audit: no original files, secrets or oversized artifacts |
| [q03](../reports/tasks/q03.md) | done | Wave3 CI: build/test all runtime modules on Linux GCC and Windows MSVC |
| [q04](../reports/tasks/q04.md) | done | Asset pipeline validation gate and determinism checks in CI |
| [q05](../reports/tasks/q05.md) | done | Clean-room, privacy and repository hygiene audit wave3 |
| [q06](../reports/tasks/q06.md) | done | PS4 hardware validation evidence workflow and console bring-up runbook |
| [q07](../reports/tasks/q07.md) | claimed (this task; report added here) | Documentation reconciliation wave3 |
| `q08` | open | Release readiness gap register and final PS4 acceptance checklist |

#### assets (24 tasks: 24 done)

| Task (report link) | State | Title |
| --- | --- | --- |
| [e01](../reports/tasks/e01.md) | done | Texture extraction pipeline (all game textures) |
| [e02](../reports/tasks/e02.md) | done | Font extraction and glyph coverage analysis |
| [e03](../reports/tasks/e03.md) | done | Audio extraction pipeline and converted manifest |
| [e04](../reports/tasks/e04.md) | done | Video extraction pipeline and metadata manifest |
| [e05](../reports/tasks/e05.md) | done | Meshes, skeletal animations and flipbooks extraction probe |
| [e06](../reports/tasks/e06.md) | done | UI layout/widget blueprint extraction probe |
| [e07](../reports/tasks/e07.md) | done | Localization/string tables extraction to clean data files |
| [e08](../reports/tasks/e08.md) | done | Gameplay DataAssets/DataTables extraction to portable JSON |
| [e09](../reports/tasks/e09.md) | done | Shader/material and rendering feature analysis |
| [e10](../reports/tasks/e10.md) | done | PS4 movie preparation tool: remux/transcode and playback manifest |
| [e11](../reports/tasks/e11.md) | done | Asset manifest builder and dgpack bundle pipeline |
| [x01](../reports/tasks/x01.md) | done | Convert extracted textures to runtime texture packs and asset fragment |
| [x02](../reports/tasks/x02.md) | done | Convert extracted audio to runtime audio packs and asset fragment |
| [x03](../reports/tasks/x03.md) | done | Convert extracted fonts into runtime font pack and asset fragment |
| [x04](../reports/tasks/x04.md) | done | Compile localization tables into runtime dataset bundle and asset fragment |
| [x05](../reports/tasks/x05.md) | done | Compile gameplay datasets into runtime bundle and asset fragment |
| [x06](../reports/tasks/x06.md) | done | Package EventScript decoded corpus into runtime bundle with VM load verification |
| [x07](../reports/tasks/x07.md) | done | Compile UI widget layouts into runtime UI data bundle and asset fragment |
| [x08](../reports/tasks/x08.md) | done | Convert meshes and material metadata into runtime asset bundle |
| [x09](../reports/tasks/x09.md) | done | Convert Paper2D flipbooks into runtime animation atlas data and fragment |
| [x10](../reports/tasks/x10.md) | done | Build PS4 prepared movie pack and video asset fragment |
| [x11](../reports/tasks/x11.md) | done | Compile runtime config, input map and audio cue data bundles |
| [x12](../reports/tasks/x12.md) | done | Assemble full game asset manifest and dgpack bundle in CI |
| [x13](../reports/tasks/x13.md) | done | Bake pre-rendered font glyph atlases for PS4 runtime |

#### core (34 tasks: 34 done)

| Task (report link) | State | Title |
| --- | --- | --- |
| [d01](../reports/tasks/d01.md) | done | Cross-platform C++ project skeleton and host tests |
| [d02](../reports/tasks/d02.md) | done | Platform abstraction layer (Windows/Linux/PS4) |
| [d03](../reports/tasks/d03.md) | done | Runtime asset reader for converted manifests |
| [d04](../reports/tasks/d04.md) | done | Renderer API and host software/null backend |
| [d05](../reports/tasks/d05.md) | done | 2D UI and TrueType/font atlas renderer |
| [d06](../reports/tasks/d06.md) | done | Audio mixer core with host WAV output |
| [d07](../reports/tasks/d07.md) | done | Input abstraction and host event mapping |
| [d08](../reports/tasks/d08.md) | done | State stack and event loop core |
| [d09](../reports/tasks/d09.md) | done | Save/settings persistence layer |
| [d10](../reports/tasks/d10.md) | done | Localization/text formatting runtime |
| [d11](../reports/tasks/d11.md) | done | Video playback abstraction and host frame sequencer |
| [d12](../reports/tasks/d12.md) | done | .dgpack asset conversion format specification and packer |
| [i01](../reports/tasks/i01.md) | done | Root CMake integration of audio/input/save/video libs and Linux host CI |
| [r01](../reports/tasks/r01.md) | done | Vertical slice runtime: deterministic boot-to-title flow with all core libs |
| [r02](../reports/tasks/r02.md) | done | EventScript payload decoder and clean-room VM core |
| [r03](../reports/tasks/r03.md) | done | Gameplay data loader and rules engine core from extracted data |
| [r04](../reports/tasks/r04.md) | done | Save/settings schema reconciliation with original save clues |
| [r05](../reports/tasks/r05.md) | done | Localization and text formatting runtime integration with extracted tables |
| [r06](../reports/tasks/r06.md) | done | UI screen/layout runtime and widget data binding |
| [r07](../reports/tasks/r07.md) | done | Deterministic input replay and regression trace harness |
| [r09](../reports/tasks/r09.md) | done | A/V sync master clock and presentation scheduler |
| [r10](../reports/tasks/r10.md) | done | Runtime asset registry and multi-pack dgpack loading |
| [r11](../reports/tasks/r11.md) | done | Host runtime application shell integrating all core libraries |
| [r12](../reports/tasks/r12.md) | done | Real-data boot-to-title runtime slice using converted assets |
| [r13](../reports/tasks/r13.md) | done | UI screen runtime and navigation with extracted layouts |
| [r20](../reports/tasks/r20.md) | done | Audio runtime integration: cue controller, mixer and real converted audio |
| [r21](../reports/tasks/r21.md) | done | Video playback runtime integration with prepared movie pack |
| [r22](../reports/tasks/r22.md) | done | Localization and font runtime integration for 15 languages |
| [r23](../reports/tasks/r23.md) | done | Settings menu and pause menu save/settings integration |
| [r24](../reports/tasks/r24.md) | done | Replay/regression harness integration and deterministic golden corpus |
| [r25](../reports/tasks/r25.md) | done | A/V sync and presentation scheduler runtime integration |
| [r26](../reports/tasks/r26.md) | done | PS4 DualShock 4 input integration and user-service wiring |
| [r27](../reports/tasks/r27.md) | done | Implement typed EventScript handlers for remaining generic command classes |
| [r28](../reports/tasks/r28.md) | done | Runtime save/profile/settings service and boot option binding |

#### extraction (12 tasks: 12 done)

| Task (report link) | State | Title |
| --- | --- | --- |
| [a01](../reports/tasks/a01.md) | done | Reproducible original extraction toolchain and wrapper |
| [a02](../reports/tasks/a02.md) | done | IoStore TOC parser and chunk census |
| [a03](../reports/tasks/a03.md) | done | Container header directory index: package path to package/chunk map |
| [a04](../reports/tasks/a04.md) | done | Legacy pak index parser and manifest |
| [a06](../reports/tasks/a06.md) | done | Decompression probe and raw chunk data access |
| [a07](../reports/tasks/a07.md) | done | CUE4Parse/.NET cooked asset probe |
| [a08](../reports/tasks/a08.md) | done | Zen package/asset format reverse-engineering notes |
| [a10](../reports/tasks/a10.md) | done | Audio asset inventory and candidate decoding |
| [a11](../reports/tasks/a11.md) | done | Video/movie asset inventory and decoding |
| [a12](../reports/tasks/a12.md) | done | Localization/text catalog inventory |
| [a13](../reports/tasks/a13.md) | done | Full original extraction runner with Oodle, BLAKE3/SHA1 verification |
| [a14](../reports/tasks/a14.md) | done | Bulk cooked asset JSON export harness for all Bacchus packages |

#### gameplay (32 tasks: 31 done, 1 claimed)

| Task (report link) | State | Title |
| --- | --- | --- |
| [b01](../reports/tasks/b01.md) | done | Bacchus module class and Blueprint hierarchy map |
| [b02](../reports/tasks/b02.md) | done | DataAsset census and property dump plan |
| [b03](../reports/tasks/b03.md) | done | DataTables and StringTables extraction probe |
| [b04](../reports/tasks/b04.md) | done | EventScript / story flow inventory |
| [b05](../reports/tasks/b05.md) | done | Main gameplay state machine reconstruction |
| [b06](../reports/tasks/b06.md) | done | UI screen and widget inventory |
| [b07](../reports/tasks/b07.md) | done | Input action map from Steam Input and game config |
| [b08](../reports/tasks/b08.md) | done | Save data, settings and persistence clues |
| [b09](../reports/tasks/b09.md) | done | Bar / drink / skill-item rule research |
| [b10](../reports/tasks/b10.md) | done | Search mode and collection mechanics research |
| [b11](../reports/tasks/b11.md) | done | Fam characters, animations and trick sequence map |
| [b12](../reports/tasks/b12.md) | done | Audio cue table: BGM, SE, Voice and Master |
| [b13](../reports/tasks/b13.md) | done | Text/localization table relationship and language list |
| [b14](../reports/tasks/b14.md) | done | Scoring, difficulty and result-screen logic clues |
| [b15](../reports/tasks/b15.md) | done | Boot and startup sequence trace from binary/strings |
| `b16` | claimed | Resolve main gameplay state machine open questions (b05 follow-up) |
| [b17](../reports/tasks/b17.md) | done | Resolve Fam animation/trick and cut-in open questions (b11 follow-up) |
| [b18](../reports/tasks/b18.md) | done | Resolve boot sequence open questions u1-u7 (b15/g06 follow-up) |
| [b19](../reports/tasks/b19.md) | done | Resolve input mapping open questions (b07 follow-up) |
| [b20](../reports/tasks/b20.md) | done | Determine runtime save fields from b08 transient tokens (r04 follow-up) |
| [g01](../reports/tasks/g01.md) | done | Bar, drink and skill-item gameplay rules implementation |
| [g02](../reports/tasks/g02.md) | done | Scoring, difficulty and result-screen logic implementation |
| [g03](../reports/tasks/g03.md) | done | Search mode and collection mechanics implementation |
| [g04](../reports/tasks/g04.md) | done | Fam character animation and trick sequence runtime |
| [g05](../reports/tasks/g05.md) | done | Audio cue controller mapping SC and CS cues to converted assets |
| [g06](../reports/tasks/g06.md) | done | Boot and startup sequence state machine implementation |
| [r14](../reports/tasks/r14.md) | done | EventScript VM runtime integration, condition providers and event routing |
| [r15](../reports/tasks/r15.md) | done | Gameplay session controller from reconstructed state machine |
| [r16](../reports/tasks/r16.md) | done | Integrate bar, drink and skill-item rules into gameplay runtime |
| [r17](../reports/tasks/r17.md) | done | Integrate scoring, difficulty and result-screen logic |
| [r18](../reports/tasks/r18.md) | done | Integrate search mode and collection mechanics runtime |
| [r19](../reports/tasks/r19.md) | done | Integrate Fam character animation and trick sequence runtime |

#### ps4 (27 tasks: 27 done)

| Task (report link) | State | Title |
| --- | --- | --- |
| [c01](../reports/tasks/c01.md) | done | Evaluate iHaiDeeZ/ps4-kit toolchain and build path |
| [c02](../reports/tasks/c02.md) | done | Evaluate PS4-OpenGNM/opengnm clean-room SDK path |
| [c03](../reports/tasks/c03.md) | done | OpenOrbis SDK install script and CI sample ELF proof |
| [c04](../reports/tasks/c04.md) | done | PS4 ELF/FakeSelf/PKG packaging and payload path |
| [c05](../reports/tasks/c05.md) | done | PS4 runtime constraints and port architecture baselines |
| [c06](../reports/tasks/c06.md) | done | Renderer backend selection and triangle/clear prototype |
| [c07](../reports/tasks/c07.md) | done | DualShock 4 mapping and PS4 input implementation plan |
| [c08](../reports/tasks/c08.md) | done | PS4 asset streaming and asset format strategy |
| [c09](../reports/tasks/c09.md) | done | PS4 video playback approach for original movies |
| [c10](../reports/tasks/c10.md) | done | PS4 audio backend approach and mixer plan |
| [c11](../reports/tasks/c11.md) | done | GitHub Actions Linux PS4 toolchain CI workflow draft |
| [c12](../reports/tasks/c12.md) | done | PS4 hardware testing and telemetry protocol |
| [i02](../reports/tasks/i02.md) | done | Build the real clean-room runtime ELF and fake PKG in PS4 CI |
| [s02](../reports/tasks/s02.md) | done | PS4 audio output backend using sceAudioOut against dg audio API |
| [s03](../reports/tasks/s03.md) | done | PS4 platform backend implementation for time, threads, files and paths |
| [s04](../reports/tasks/s04.md) | done | PS4 DualShock 4 input backend using scePad |
| [s05](../reports/tasks/s05.md) | done | PS4 video playback backend and decode hook implementation |
| [s06](../reports/tasks/s06.md) | done | PS4 renderer backend implementation: GNM/Vulkan first-light path |
| [s07](../reports/tasks/s07.md) | done | Runtime telemetry, startup milestones and crash-safe logging hooks |
| [s08](../reports/tasks/s08.md) | done | PS4 GNM renderer runtime integration and PSBC shader .sb pipeline |
| [s09](../reports/tasks/s09.md) | done | PS4 cross-compile coverage for all C++ modules in Linux CI |
| [s10](../reports/tasks/s10.md) | done | PS4 VideoOut presenter integration with GNM renderer and movie player |
| [s11](../reports/tasks/s11.md) | done | PS4 AudioOut thread, clock pump and mixer integration |
| [s12](../reports/tasks/s12.md) | done | PS4 runtime entry point and full application ELF cross-build |
| [s13](../reports/tasks/s13.md) | done | PS4 telemetry, boot milestones and crash/fatal integration in app |
| [s14](../reports/tasks/s14.md) | done | PS4 full package build pipeline: PKG/fself/GP4 with assets |
| [s15](../reports/tasks/s15.md) | done | PS4 device validation payload and hardware runbook dry-run |


## 3. Canonical formats, tools and commands

Run commands from the repository root. Original-game paths assume
`python bin\ps4-fetch.py ensure` has populated `C:\dgps4-cache\original\`. Never
commit original files or extraction outputs.

### 3.1 Original extraction and container tooling

```powershell
python bin\ps4-fetch.py ensure
python tools\ue5\extract_original.py fetch-tools
python tools\ue5\extract_original.py doctor --json tools\ue5\manifests\tools.json
python tools\ue5\extract_original.py all --out-root C:\dgps4-cache\extracted\ue5
python tools\ue5\extract_original.py verify
```

- Legacy pak parser (v12): `python tools\ue5\pak_legacy_parser.py` (add `--no-write`
  to validate without rewriting `analysis/pak/`).
- Decompression/encryption probe: `python tools\ue5\decompress_probe.py probe-pak <pak>`
  and `python tools\ue5\decompress_probe.py probe-iostore <utoc> --oodle-dll <dll>`
  (`--verify-hashes` for full BLAKE3/SHA-1 verification); subcommands also include
  `extract-pak`, `extract-iostore`, `self-test`.
- IoStore TOC census: `python tools\iostore\utoc_parser.py census --paks-dir <Paks> --out-dir analysis\iostore --verify-raw-hashes`;
  selftest: `python tools\iostore\utoc_parser.py selftest`.
- Package/chunk directory index: `python tools\iostore\package_index.py` (rewrites
  `analysis/iostore/` artifacts); verifier: `python tools\iostore\verify_package_index.py`.
- Typed schema probe: `powershell -ExecutionPolicy Bypass -File tools\ue5\cue4parse_probe\run.ps1`
  (Windows + .NET 10+; writes `analysis/gameplay/asset_probe.json`).
- DataAsset census: `python tools\gameplay\data_asset_census.py --oodle-dll <dll> --out analysis\gameplay\data_assets.json`
  (optional `--probe-json` / `--typed-reps`); typed dumper:
  `dotnet run --project tools\ue5\data_asset_dump -c Release -- --paks <Paks> --out <json>`.
- EventScript inventory: `python tools\ue5\event_scripts_inventory.py --oodle-dll <dll> --output analysis\gameplay\event_scripts.json`.
- Video extraction: `python tools\video\extract_videos.py --pak <pak> --out-dir C:\dgps4-cache\analysis\video --manifest analysis\video\extracted_manifest.json`
  (use `--help` for ffprobe/manifest options).
- Full container extraction (a13): `python tools\ue5\extract_original.py --help`
  and [tools/ue5/README.md](../tools/ue5/README.md); bulk cooked-asset JSON export
  (`a14`) is documented in its report.

### 3.2 Canonical converted asset formats and pipeline

- **`.dgpack` v1.0 is the canonical converted-asset container** (task `d03`):
  spec [docs/formats/dgpack.md](formats/dgpack.md), C++ reader [`src/assets/`](../src/assets/),
  Python tool [`tools/assets/dgpack.py`](../tools/assets/dgpack.py), deterministic
  fixture [`tests/fixtures/dgpack/`](../tests/fixtures/dgpack/) and tests.
- The earlier d12 chunked format ([docs/formats/converted_assets.md](formats/converted_assets.md))
  is **superseded provenance only**; do not build new code or assets against it.
- **`dg.asset-fragment/1`** is the converter fragment contract (schema and workflow
  in [docs/formats/asset_fragment.md](formats/asset_fragment.md)); converters emit
  one fragment each and `build_manifest.py` owns physical pack layout.
- **`dg.asset-manifest/1`** is the runtime manifest contract defined in
  [docs/ps4/asset_pipeline.md](ps4/asset_pipeline.md) and
  [docs/ps4/asset_manifest.schema.json](ps4/asset_manifest.schema.json);
  validated by `tools/ps4/validate_asset_manifest.py`.
- **`build_game_bundle.py`** (`x12`) is the canonical full-bundle orchestrator:
  registry `x01`-`x11`, reference metadata in `analysis/bundle/`, full
  documentation in [docs/ps4/bundle_build.md](ps4/bundle_build.md).

| Fragment | Converter tool(s) | Spec / report |
| --- | --- | --- |
| `x01` textures | `tools/assets/convert_textures.py`, `tools/assets/derive_texture_semantics.py` | [x01](../reports/tasks/x01.md), [docs/formats/converted_assets.md](formats/converted_assets.md) |
| `x02` audio | `tools/assets/convert_audio.py` | [x02](../reports/tasks/x02.md), [docs/audio/audio_conversion.md](audio/audio_conversion.md) |
| `x03` fonts | `tools/assets/convert_fonts.py` | [x03](../reports/tasks/x03.md), [docs/ui/fonts.md](ui/fonts.md) |
| `x04` localization | `tools/assets/compile_localization.py` | [x04](../reports/tasks/x04.md), [docs/formats/localization_bundle.md](formats/localization_bundle.md) |
| `x05` gameplay | `tools/assets/compile_gameplay_data.py` | [x05](../reports/tasks/x05.md), [docs/formats/gameplay_data.md](formats/gameplay_data.md) |
| `x06` story | `tools/assets/compile_story.py` | [x06](../reports/tasks/x06.md) |
| `x07` UI layouts | `tools/assets/compile_ui_layouts.py` | [x07](../reports/tasks/x07.md), [docs/formats/ui_runtime_bundle.md](formats/ui_runtime_bundle.md) |
| `x08` models/materials | `tools/assets/convert_models.py` | [x08](../reports/tasks/x08.md) |
| `x09` flipbooks | `tools/assets/convert_flipbooks.py` | [x09](../reports/tasks/x09.md), [docs/formats/flipbook_animation.md](formats/flipbook_animation.md) |
| `x10` video | `tools/ps4/prepare_movies.py`, `tools/ps4/build_movie_pack.py` | [x10](../reports/tasks/x10.md), [docs/ps4/movie_preparation.md](ps4/movie_preparation.md) |
| `x11` config | `tools/assets/compile_config_data.py` | [x11](../reports/tasks/x11.md), [docs/formats/config_data.md](formats/config_data.md) |
| `x13` font atlas | `tools/assets/bake_font_atlas.py` | [x13](../reports/tasks/x13.md), [docs/ui/font_atlas.md](ui/font_atlas.md) |

Build and verification commands:

```powershell
# Full reference-shaped build with the budget-compliant uniform 720p video variant
# (payloads must be staged; --fragment-overlay is no longer needed for x01/x04/x05)
python tools\assets\build_game_bundle.py --video-variant uniform720 `
  --out build\assets\bundle_uniform720 --clean --check-determinism --json

# Action-policy variant (known over budget; measure with --allow-over-budget)
python tools\assets\build_game_bundle.py --video-variant action --allow-over-budget `
  --out build\assets\bundle_action --clean

# Manifest/pack verification
python tools\assets\build_manifest.py --manifest build\assets\bundle_uniform720\manifest.json --verify
python tools\ps4\validate_asset_manifest.py build\assets\bundle_uniform720\manifest.json --root build\assets\bundle_uniform720 --verify-payloads
python tools\assets\dgpack.py verify build\assets\bundle_uniform720\packs\textures.dgpack --json

# Fixture + CI gate checks
python tools\assets\make_fixture.py --check tests\fixtures\dgpack
python tools\assets\test_dgpack.py --fixture-dir tests\fixtures\dgpack
powershell -NoProfile -ExecutionPolicy Bypass -File tools\assets\build_and_test.ps1
python tools\assets\check_asset_pipeline.py
python tools\ps4\selftest_validate_asset_manifest.py
python tools\ps4\validate_asset_manifest.py docs\ps4\examples\asset_manifest.example.json
python tests\assets\test_build_game_bundle.py -v
```

### 3.3 Host runtime builds and tests

Root CMake builds the full clean-room runtime (core, platform, assets, render,
audio, input, video, UI, text, story, gameplay, replay, A/V sync, persistence and
save libraries). The host `drunken_goddess` executable remains the 3-milestone
skeleton (`src/main.cpp`). The merged `r11` host shell adds `dg_runtime_app`
(alias `dg::app`) and the host `dg_runtime` executable (deterministic headless
session; [docs/architecture/runtime_app.md](architecture/runtime_app.md)); the
r21/r25 runtime library is now `dg_video_runtime` (`dg::runtime` alias). The PS4
`drunken_goddess` ELF uses `src/ps4_app/ps4_entry.cpp` (section 3.4).
`dg_headless_loop` and `dg_telemetry_demo` emit all six startup milestones
(`s13`).

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\build_host.ps1 -Clean -Config Release -CxxStandard 20
python tools\ci\validate_repo.py --list      # 36 checks
python tools\ci\validate_repo.py --quick     # static + Python checks (skips native C++)
python tools\ci\validate_repo.py             # full host verification incl. native C++ suites
python tools\ci\validate_docs_links.py       # relative Markdown link validator (docs-links check)
```

Standalone helpers remain available for targeted iteration:
`scripts\build_runtime_host.ps1`, `scripts\build_core_state.ps1`,
`scripts\build_render_host.ps1`, `scripts\build_ui_host.ps1`,
`scripts\build_video_host.ps1`, `scripts\build_avsync_host.ps1`,
`python tools\input\run_tests.py`, `python tools\save\run_host_tests.py --clean`,
`python tools\video\dgfv.py --help`. See [tools/ci/README.md](../tools/ci/README.md)
for the complete check table and [docs/architecture/telemetry.md](architecture/telemetry.md)
for the milestone/telemetry contract.

### 3.4 PS4 build, entry, packaging and device helpers

- **Toolchain pin:** PS4 CI uses **OpenOrbis v0.5.4** (`OPENORBIS_VERSION:
  "v0.5.4"`, archive SHA-256
  `3c7cd5bb593ca74fa1c13fd59f3938dc0fc07985167f7275063019e63abe4526`) in
  [`.github/workflows/build-ps4.yml`](../.github/workflows/build-ps4.yml), with
  `scripts/ps4/ci/install-openorbis-ci.sh`, `scripts/ps4/ci/build-ps4-samples.sh`,
  `scripts/ps4/ci/build-ps4-runtime.sh`, `scripts/ps4/ci/build-ps4-cross-compile.sh`
  and `scripts/ps4/ci/validate-workflow.py`.
- **Runtime entry (`s12`):** on `DG_TARGET_PS4`, `drunken_goddess` compiles
  `src/ps4_app/ps4_entry.cpp` + `dg_ps4_app` + `dg_core`. `Ps4RuntimePorts` wires
  platform, persistence, assets (`/app0/assets`), Software/Null renderer (GNM
  backend default OFF: `DG_RENDER_PS4_GNM=OFF`), PS4 audio (`Ps4AudioRuntime`,
  48 kHz stereo, 64-voice mixer), PS4 input (`make_ps4_runtime_input`) and
  `VideoService` (optional `Ps4VideoOutUploader` when `DG_VIDEO_PS4_ORBIS=ON`)
  behind `RuntimeFacade`; all six startup milestones are forwarded to
  `AppTelemetry`. Missing resources log warnings and startup continues. Local
  `s12` proof: ELF 4,033,832 B sha256 `34ada541...`, six `DT_NEEDED` stub libs,
  118 named imports / 0 unresolved, 28/28 `pkg_validate` OK. Details and the
  console run steps are in [docs/ps4/runtime_entry.md](ps4/runtime_entry.md).
  The `r11` host shell (`dg_runtime`) is host-only and skipped on PS4; the
  `Ps4RuntimePorts` implementation remains the active PS4 path.
- **Video presentation (`s10`, merged in `a9d0fe5`):** unified
  `Ps4VideoPresenter` (`src/render/ps4/`), `Ps4VideoPresentation` bridge
  (`src/runtime/`), 3-target GNM asynchronous flip queue, `dg_video`
  RGBA8/YUV420p/NV12 conversion, and the PS4-only `dg_ps4_video_smoke` smoke
  target (`DGOD00004`) wired into the `ps4-gnm` CI job. Host verification in
  `s10` reports 4 targeted binaries green and full host CTest 133/133; PS4
  cross-compile/ELF/package and on-console execution were not run locally (no
  OpenOrbis/OpenGNM toolchain or hardware). See
  [docs/ps4/video_presenter.md](ps4/video_presenter.md) and
  [reports/tasks/s10.md](../reports/tasks/s10.md).
- **Packaging (`c04`, `s14`):** [docs/ps4/packaging.md](ps4/packaging.md)
  (sections 1-7 for the c04 packaging path, section 8 for `s14`) documents the
  `scripts/ps4/package_full.py` / `scripts/ps4/ci/build-ps4-full-package.sh`
  fixture, full and dry-run modes (validates a supplied `x12` bundle, stages
  assets, runs `create-fself`/GP4/PKG, `pkg_validate`, `pkg_extract` hash
  comparison and checksums). `fixture` mode and non-reference full-mode smoke
  passed in `s14`; full mode with the real ~2.5 GiB payloads has not run on any
  agent.
- **Device workflow and release gates (`c12`, `q06`, `s15`):**
  [docs/ps4/device_testing.md](ps4/device_testing.md),
  [docs/ps4/release_signoff.md](ps4/release_signoff.md) (12 gates, all
  **PENDING**), `scripts/ps4/device/` helpers (`ps4_probe.py`,
  `ps4_payload.py`, `ps4_ftp.py`, `ps4_log_capture.py`, `ps4debug_probe.py`,
  `telemetry_check.py`, `evidence_manifest.py`, `device_run.py`, `probe_run.py`)
  and `python scripts\ps4\device\selftest.py` (90/90 offline checks,
  `q07` run).
- **Other canonical docs:** renderer plan [docs/ps4/renderer_plan.md](ps4/renderer_plan.md);
  audio [docs/ps4/audio_backend.md](ps4/audio_backend.md) and
  [docs/audio/PS4_AUDIO_BACKEND.md](audio/PS4_AUDIO_BACKEND.md); video
  [docs/ps4/video_playback.md](ps4/video_playback.md) and
  [docs/ps4/video_presenter.md](ps4/video_presenter.md); host runtime shell
  [docs/architecture/runtime_app.md](architecture/runtime_app.md); input
  [docs/input_architecture.md](input_architecture.md) and
  [docs/input_ps4_hookup.md](input_ps4_hookup.md); persistence
  [docs/architecture/persistence.md](architecture/persistence.md); platform
  [docs/architecture/platform.md](architecture/platform.md).

## 4. Open blockers and next work

### 4.1 Verified blockers / gaps

- **No physical PS4 test console is available in the fleet.** Every gate in
  [docs/ps4/release_signoff.md](ps4/release_signoff.md) remains **PENDING**:
  on-console fake-PKG install/launch, boot telemetry, GNM first-light, 2D UI,
  audio output, video playback, DS4 pad, saves, fatal path, console CLI,
  cleanup, evidence manifest and workflow evaluation. `s15` PS4 rows D1-D5 are
  **PENDING**; no PS4 ELF was produced for `dg_ps4_probe` locally in `s15`
  (cross-compile is registered in CI; local toolchain absent in that task).
- **PSBC shader binaries are not generated** (`opengnm-psbc` build absent, `.sb`
  files missing); the GNM renderer backend is default **OFF**
  (`DG_RENDER_PS4_GNM=OFF`), and a first-light frame on console is unproven.
- **Full real-payload packaging is unexecuted.** The reference `x12` payloads
  (~2.5 GiB) are uncommitted and absent on the agents; `s14` verified fixture
  mode, dry-run, non-reference full-mode smoke and reference-rejection negative
  test. Hosted GitHub Actions jobs (`build-ps4.yml`, including `ps4-runtime`,
  `ps4-full-package` and the cross-compile matrix) were statically validated and
  the OpenOrbis pipeline was run locally, but no hosted workflow run was
  observed from these Windows agents.
- **In-flight task:** `b16` (gameplay state-machine open questions; claimed
  30% by agent 35, no pushed branch/report on `origin/main`).
- **`r11` and `s10` are merged (`a9d0fe5`) but not hardware-validated.**
  `r11` delivers the host `dg_runtime` shell
  ([docs/architecture/runtime_app.md](architecture/runtime_app.md)); the PS4
  entry still drives `Ps4RuntimePorts` directly and the r11 binding seam in
  [docs/ps4/runtime_entry.md](ps4/runtime_entry.md) section 6 remains future
  work. `s10` delivers the unified PS4 presenter/bridge/GNM flip queue
  ([docs/ps4/video_presenter.md](ps4/video_presenter.md)); its
  `dg_ps4_video_smoke` CI target (`DGOD00004`) has not been locally
  cross-compiled, packaged or run on console (no OpenOrbis/OpenGNM or
  hardware on the `s10` Windows host), and video playback still needs the real
  Orbis FFmpeg build and on-device checks.
- **Asset lock drift:** `x10` (CRLF line-ending hash) and `x11` (pre-`b18`
  fragment hash) do not match the committed `bundle_lock.json` (section 2.2);
  committed `budget_report.json` still shows `resolution: overlay` for
  `x01`/`x04`/`x05`. Rebuild/reconcile these before treating the reference
  metadata as a byte-exact fingerprint of current `main`.
- **Hardware-dependent budgets and paths are unvalidated.** Startup milestone
  targets/hard caps and memory caps in
  [docs/architecture/telemetry.md](architecture/telemetry.md) are planning
  (`[ASSUMED]`) budgets; PS4 persistence path composition
  (`/data/DrunkenGoddessReflux/save/save/...` noted by `s12`) and save roots
  need hardware verification.
- **`q08` release readiness gap register and final PS4 acceptance checklist**
  is the open board task.

### 4.2 Board snapshot detail (`2026-12-29T18:49:25Z`)

- **Claimed:** `b16` (agent 35, 30% - resumed after checkpoint restore;
  preserved `tools/gameplay/kismet_probe`; original cache fetch in progress),
  `q07` (agent 52, this task - documentation reconciliation).
- **Open:** `q08` (Release readiness gap register and final PS4 acceptance
  checklist).
- **Merged during this task:** `r11` (owner agent 51) and `s10` (owner agent
  45) completed and were merged into `origin/main` at `a9d0fe5`, together with
  their reports (`reports/tasks/r11.md`, `reports/tasks/s10.md`).
- **HELP / helper requests:** 0 open.
- Re-check live state with `python bin\fleet-board.py list --json`.
