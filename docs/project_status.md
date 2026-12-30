# Drunken Goddess Reflux PS4 port - canonical project status (wave 5)

**Snapshot:** 2026-12-30T13:52Z, based on `origin/main` at
`b4cdd43c996259a14821763893b747446bc8d85f` (2026-12-30 13:39:59 UTC), a board
listing (`fleet-board.py list --json`) and a GitHub Releases API query taken at
the same time. This document is the single source of truth for what is
verified, what is on `main`, what exists only on wave-5 task branches, what is
released, and what remains open.

Related documents:

- [README](../README.md) - project overview, quick start, ground rules.
- [Release notes and artifact reconciliation](RELEASE_NOTES.md) - exact
  published assets/sizes/SHA-256 values, v2-not-published status, build and
  verification commands.
- [PS4 hardware release sign-off](ps4/release_signoff.md) - all 12 hardware
  gates **PENDING**.
- [Wave-5 real port plan](ps4/real_port_plan.md) - the definition of done.
- Machine-readable snapshots:
  [`analysis/release/wave5_branch_inventory.json`](../analysis/release/wave5_branch_inventory.json)
  (74 done branch heads + reports + 11 claimed tasks) and
  [`analysis/release/release_snapshot.json`](../analysis/release/release_snapshot.json)
  (GitHub Releases API capture).

## 0. Bottom line at this snapshot

Wave 5 is a **faithful reverse-engineered port** of Drunken Goddess Reflux from
the original Windows UE 5.8 shipping build, using the same original assets and
recovered original logic. Wave 1-4 was a clean-room prototype and is
**superseded** by wave 5.

At 2026-12-30T13:52Z:

| Question | Answer / evidence |
| --- | --- |
| Is the wave-5 real port integrated on `main`? | **NO.** `origin/main` (`b4cdd43c...`) still contains the wave 1-4 prototype plus tooling. It has **139 task reports and zero `reports/tasks/p*.md`**. All 74 board-done wave-5 task branches are **unmerged task branches**. |
| Is the wave-5 runtime playable on PS4? | **NO / NOT DEMONSTRATED.** No wave-5 runtime is wired into the PS4 entry (`p28`, claimed, no pushed branch), no wave-5 release exists (`p30`, claimed, no pushed branch), and no hardware run exists (`p31` pushed only a blocked validation attempt: no console reachable, 0 PASS / 12 PENDING / 0 FAIL). |
| Are the placeholders gone? | **NO.** On branch `agent-9/p77` (not on `main`), the committed scanner baseline records **716 genuine findings** (137 blocker, 525 high, 54 medium) across 520 files, plus 136 suppressed benign matches. Its gate rejects new/stale findings against that baseline; it does not claim zero. Historical q08 audit `docs/RELEASE_GAPS.md` records 66 open placeholder/unknown items for the prototype tree. |
| Has a final wave-5 release been published? | **NO.** GitHub Releases has only `originals`, `bundle-uniform720-v1`, `ps4-fake-pkg-v1.0`, and internal `agent-state`. **No `bundle-uniform720-v2` or `ps4-fake-pkg-v2.0` tag/asset exists.** v1 is historical and not the final deliverable. |
| Have any PS4 hardware gates passed? | **NO.** All **12/12** gates in [release_signoff.md](ps4/release_signoff.md) are **PENDING**; no physical PS4 console/GoldHEN run has been performed. Emulator attempts are logged as failed/not evidence. |
| Is the final release complete? | **NO - BLOCKED.** p16, p20, p28, p29, p30, p31, p32, p34, p36, p85 and this docs task p33 were claimed/in progress at snapshot; `p31`'s pushed branch is a blocked attempt (no console), and the final gate `p85` and independent audit `p32` had no delivered owner branch. This documentation pass signs off the reconciliation truthfully and **does not** sign off a release. |

`done` on the fleet board means a task branch and report passed the board gate.
It does **not** mean merged to `main`, integrated with peers, or validated on
console.

## 1. Verified facts about the original Windows build

These facts come from the original shipping executable and cooked data, with
committed derived evidence and wave 1-4 reports on `main`.

| Fact | Verified value | Evidence |
| --- | --- | --- |
| Engine | **Unreal Engine 5.8** (`++UE5+Release-5.8-CL-58902052` in the shipping exe); packages are cooked unversioned and require a `.usmap` generated from the exe | [a01](../reports/tasks/a01.md), [a07](../reports/tasks/a07.md), [b02](../reports/tasks/b02.md) |
| Shipping exe | `PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`, 151,393,064 bytes, SHA-256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082` | [a01](../reports/tasks/a01.md), [tools/ue5/README.md](../tools/ue5/README.md) |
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
| Original file hashes | Shipping exe `9c657b78...`; pak `5ce71aed...`; ucas `03a5b87e...`; utoc `6a4290fe...`; global.ucas `40c9c3bb...`; global.utoc `df13f8e8...` | [tools/ue5/README.md](../tools/ue5/README.md), [a06](../reports/tasks/a06.md) |

Wave-5 branch-only evidence adds (not rerun by p33; see the named branch
reports and section 3):

- `p01` (branch `agent-5/p01`, report `reports/tasks/p01.md`): Ghidra 12.2
  pipeline and compact indexes covering **292,539 functions**, **106,930 strings
  and xrefs**, **13,801 native UE reflection rows**, **12,971 reflection
  callgraph rows**, and **132 decompiled targets**.
- `p02` (branch `agent-6/p02`): the original UE 5.8 shipping exe runs under
  D3D11 WARP on the GPU-less runner; captured a 3,864 s live session with 1,292
  trace records, 122 SendInput events, 162 raw screenshots, and 32 curated
  960x540 PNGs across all 8 requested categories (boot/title, menu/new game,
  bar round, search branch, result, save/load, pause/settings, video/cutscene).
  Limits recorded by p02: calibrated interactively, no end-to-end fresh-launch
  replay, no audio capture, deeper Search states not reached.
- `p09` (branch `agent-4/p09`): EventScript VM recovery over all 126 decoded
  scripts, 169 native command handlers + 4 Blueprint command classes and 53
  condition handlers; `p17` (branch `agent-3/p17`) reports 173 command classes
  and deterministic execution of all 126 scripts on the host (PS4 PENDING).

## 2. Repository, board and branch state at snapshot

### 2.1 `origin/main`

- HEAD: `b4cdd43c996259a14821763893b747446bc8d85f` ("fleet: enforce 1 helper
  cap per DG task even with explicit help; Taming tamXX cap 10"). The only
  change from the previous snapshot `1a767a9f...` was two lines in
  `agent-kit/bin/fleet-board.py`.
- **139 task reports** under `reports/tasks/` (all wave 1-4); **zero**
  `reports/tasks/p*.md`; no wave-5 `p*` code, analysis or report is merged.
- `README.md`, this status file, `docs/ps4/real_port_plan.md`,
  `docs/ps4/release_signoff.md`, `docs/RELEASE_NOTES.md`,
  `analysis/release/*.json` and historical banners are updated on the
  `agent-30/p33` branch (this reconciliation).
- `docs/RELEASE_GAPS.md` + `analysis/release_gaps.json` remain the **historical
  q08 audit** (2026-12-29, base `c8edad6d...`), retained because
  `tools/ci/check_release_gaps.py` validates them and because the register is
  evidence provenance. It is not a wave-5 audit. See its banner.

### 2.2 Board totals (`fleet-board.py list --json`, 2026-12-30T13:52Z)

| Category | Total | Done | Claimed | Open |
| --- | ---: | ---: | ---: | ---: |
| Wave 1-4 tasks | 141 | 141 | 0 | 0 |
| Wave-5 `p01`-`p85` tasks | 85 | **74** | **11** | 0 |
| Separate `tam01`-`tam06` workstream | 6 | 0 | 6 | 0 |
| **All board tasks** | **232** | **215** | **17** | **0** |

The six `tam*` tasks are a separate Taming Unity workstream listed on the same
board; they are not part of the Drunken Goddess wave-5 release and are not
counted in the wave-5 inventories below.

### 2.3 Wave-5 tasks still claimed at snapshot (11)

Owner branches exist on origin for `p16`, `p31` and `p33` (this docs branch,
pushed on delivery). No `reports/tasks/p16.md` exists at the p16 branch head;
`p31` has a blocked-attempt report and remains claimed/not done on the board.

| Task | Title | Owner | Progress | Owner branch on origin | State / note |
| --- | --- | ---: | ---: | --- | --- |
| p16 | Replace clean-room search/scoring/Fam modules with exact recovered logic | 60 | 86 | `agent-60/p16` @ `cebe54f99f5107be6cadd51d646b57df5cbe5ad1` | Not done; no `reports/tasks/p16.md` at branch head |
| p20 | Full host playthrough parity vs goldens | 44 | 10 | - | No pushed owner branch |
| p28 | Wire real runtime into PS4 entry (replace service shell) | 13 | 10 | - | No pushed owner branch |
| p29 | Device markers + telemetry + 12-gate signoff evaluator wiring | 18 | 10 | - | No pushed owner branch |
| p30 | Rebuild real bundle + full-mode fake PKG v2 + split release | 4 | 0 | - | No pushed owner branch; no v2 release |
| p31 | PS4 hardware validation run (GoldHEN; evidence archive) | 7 | 0 | `agent-7/p31` @ `58e74e593261ee232b434716f025b18799656b57` | Claimed/not done; pushed blocked report `reports/tasks/p31.md` (19,262 B, SHA-256 `0fdf631cfac6f5160a4ccc894a1f146e44bdaeebac75f3ee189bbb0818d93db1`): 0 PASS / 12 PENDING / 0 FAIL, no console reachable |
| p32 | Independent parity + no-placeholder audit (q08 successor) | 51 | 0 | - | No pushed owner branch/report |
| p33 | Final truthful docs, release notes and signoff reconciliation | 30 | 10 | `agent-30/p33` | This docs branch |
| p34 | PS4 performance/memory tuning | 5 | 10 | - | No pushed owner branch; hardware budgets unmeasured |
| p36 | Hardware bugfix follow-up wave | 54 | 0 | - | No pushed owner branch; depends on hardware findings |
| p85 | Final wave-5 release gate/signoff verifier | 2 | 0 | - | No pushed owner branch; no final signoff |

### 2.4 Board-done wave-5 task branches (74, none merged)

All 74 done `p*` tasks have an origin branch and a `reports/tasks/pXX.md` at its
head (checked via `git ls-remote` and `git show <branch>:reports/tasks/pXX.md`;
zero missing branches, zero missing reports). Full 40-hex SHAs, report sizes and
SHA-256 values are in
[`analysis/release/wave5_branch_inventory.json`](../analysis/release/wave5_branch_inventory.json).

| Task | Title | Branch | Head | Report bytes | Report SHA-256 (prefix) |
| --- | --- | --- | --- | ---: | --- |
| p01 | Exe decompilation pipeline, derived indexes and key-function map | `agent-5/p01` | `3fff1582230b` | 17842 | `1ee7c0ad6500` |
| p02 | Original game reference capture harness (golden traces and screenshots) | `agent-6/p02` | `cd65c4ac595b` | 10889 | `7b3cc73c4f8a` |
| p03 | Recover exact boot/title/screen flow from the shipping exe | `agent-10/p03` | `ad71cb200fab` | 17203 | `1ebfa545a8a3` |
| p04 | Recover exact bar, drink and skill-item rules from the shipping exe | `agent-3/p04` | `15651517bdc0` | 17596 | `d7759fbd31b1` |
| p05 | Recover exact bar state machine (T01–T29, Q1–Q8, b16 answers) | `agent-15/p05` | `03f6fa4b60d6` | 11395 | `4da56fc36923` |
| p06 | Recover exact search/collection rules and missing-event behavior | `agent-1/p06` | `160112abbacf` | 26701 | `c3e356d4cee1` |
| p07 | Recover exact scoring, difficulty, rank and result-screen logic | `agent-25/p07` | `ec3fbebea0ce` | 17029 | `da03eeebbc33` |
| p08 | Recover exact Fam/skill runtime and cut-in/trick flow | `agent-23/p08` | `81eb9d0f6563` | 12600 | `d3d95fdeba17` |
| p09 | Recover exact EventScript VM and all command handler semantics | `agent-4/p09` | `66965d51a37f` | 11549 | `ec81c59ea476` |
| p10 | Recover real UI/UMG screen flow, widgets and asset references | `agent-12/p10` | `2fc56ff88268` | 19328 | `97cae7f87483` |
| p11 | Recover exact input mapping, navigation and replay behavior | `agent-45/p11` | `d2e5d4133356` | 15610 | `a806cf5f060c` |
| p12 | Recover exact save/profile/settings format and behavior | `agent-52/p12` | `44d88732056e` | 15098 | `b28e9eb846a8` |
| p13 | Recover exact audio/video cue semantics and trigger tables | `agent-2/p13` | `e96359cb0e87` | 20499 | `903f7c24f180` |
| p14 | Golden trace parity harness (original vs port) | `agent-17/p14` | `99ff3779f671` | 13421 | `391b152bfad4` |
| p15 | Replace clean-room bar rules/state machine with exact recovered logic | `agent-20/p15` | `8deae2f60de1` | 12806 | `085e9a386ff5` |
| p17 | Implement exact EventScript VM handlers and execute all 126 scripts | `agent-3/p17` | `620561e21642` | 13786 | `d247472aea57` |
| p18 | Implement real UI screen/widget flow with real layouts, textures and fonts | `agent-32/p18` | `afb9a2426c07` | 31239 | `ee3a15d15af7` |
| p19 | Wire exact save, input, audio and video cue runtime behavior | `agent-12/p19` | `0c0719e0f1e9` | 16368 | `cd3b66115d49` |
| p21 | Activate real GNM shader pipeline (.sb) and first-light ELF/PKG | `agent-4/p21` | `b86008d68224` | 15719 | `6d7d11a94ce0` |
| p22 | GNM 2D renderer with real UI textures, atlases and fonts | `agent-24/p22` | `9cd942365f38` | 17342 | `ccdc26acf6ed` |
| p23 | GNM 3D renderer: models, skeletal animation, materials, flipbooks, cut-ins | `agent-18/p23` | `e308b64c5c88` | 20598 | `607ce09ff955` |
| p24 | PS4 texture format and GPU upload pipeline | `agent-34/p24` | `20ddf2c14138` | 13066 | `0eeb048d89e6` |
| p25 | Real PS4 video playback (decoder + VideoOut + A/V sync) | `agent-11/p25` | `661f7b8c8f0e` | 12048 | `732c3fd24de0` |
| p26 | Real PS4 audio output and mixing | `agent-55/p26` | `c937c2d83a9b` | 12123 | `c8f4ac3dc2cd` |
| p27 | Real PS4 input, save and persistence paths | `agent-49/p27` | `24aa9d0dd16b` | 12129 | `7854cb1b7aaf` |
| p35 | Recover and verify localization, text formatting and font stack parity | `agent-57/p35` | `42561c05be7b` | 16648 | `2ddbb6e386c5` |
| p37 | RE squad: UE5.8 runtime and reflection anchor map (ProcessEvent, FName, UObject, UMG) | `agent-8/p37` | `a9ae0a0bf7a7` | 15137 | `f74c792cf161` |
| p38 | RE squad: EventScript VM and command dispatch decompilation dossier | `agent-7/p38` | `8210cc07e1f8` | 12108 | `ad3fb2016a9d` |
| p39 | RE squad: bar, drink and skill-item rule functions dossier | `agent-9/p39` | `f58d43e4339d` | 13759 | `4c1065f1c633` |
| p40 | RE squad: bar state machine (T01-T29, Q1-Q8) function dossier | `agent-16/p40` | `28f0cb1ea516` | 17232 | `ea6f8751025c` |
| p41 | RE squad: search and collection function dossier | `agent-28/p41` | `9ec5ee7748d9` | 19474 | `2fc3e8128f64` |
| p42 | RE squad: scoring, rank and result-screen function dossier | `agent-26/p42` | `a774b9d3da29` | 11456 | `fbef1ebc56e5` |
| p43 | RE squad: Fam, skill runtime and cut-in/trick flow dossier | `agent-20/p43` | `960ec710bbee` | 22647 | `823033a2aabe` |
| p44 | RE squad: UMG/UI screen-flow and widget behavior dossier | `agent-22/p44` | `45d439261683` | 25164 | `46a907d0a9c6` |
| p45 | RE squad: save, profile and settings serialization dossier | `agent-54/p45` | `96de3f3438f0` | 21698 | `eadd0430d3d9` |
| p46 | RE squad: input, navigation and replay dossier | `agent-47/p46` | `bc80fc097082` | 12617 | `51b7fe811840` |
| p47 | RE squad: audio and video cue/playback function dossier | `agent-36/p47` | `d2e0ffae296c` | 14471 | `0fc9c0c891ec` |
| p48 | RE squad: boot, title and startup sequence dossier | `agent-21/p48` | `a12b6a99c443` | 15813 | `c399b818c2fa` |
| p49 | Original runtime capture automation for menus, bar, search, result, settings | `agent-37/p49` | `16c13798c16e` | 11784 | `298401e654ae` |
| p50 | Original runtime live introspection tooling (reflection/UObject/log/memory dumps) | `agent-27/p50` | `b49079f18ecb` | 13370 | `d611e9a009e8` |
| p51 | Parity: host input replay runner and JSONL trace emitter | `agent-35/p51` | `72a234d92114` | 12678 | `416f638df61d` |
| p52 | Parity: screenshot capture and perceptual/layout diff comparator | `agent-29/p52` | `6095b02fd751` | 19894 | `a88bcc12b8fa` |
| p53 | Cooked UMG/UI widget tree, slots, animations and real asset map | `agent-41/p53` | `9dc0cd988774` | 12817 | `f65ed18bb2fe` |
| p54 | EventScript opcode/handler catalog and 126-script decoded reference | `agent-33/p54` | `3f1dbb8b328a` | 16216 | `47b39cfa7a10` |
| p55 | Localization, text formatting and font-stack parity data | `agent-50/p55` | `dcd7a121c5b2` | 17614 | `1b10d97524b8` |
| p56 | Audio/video asset inventory and cue map from scripts/data | `agent-14/p56` | `7a94c9beb3af` | 11904 | `67f302a437fb` |
| p57 | 3D content inventory: meshes, skeletons, animations, materials, flipbooks, cut-ins, scene composition | `agent-30/p57` | `4f64772be188` | 15940 | `f71c8e219018` |
| p58 | DataAsset field catalog and cross-links (bar, scoring, fam, deck, key items) | `agent-13/p58` | `483f654031c4` | 14925 | `f75ea76d7394` |
| p59 | Asset gap audit: CS_EVENT_060_00, T_SRS_G_NoGradient, 20 Fam manifest gaps | `agent-40/p59` | `a00be0fe7c7c` | 19896 | `43e2856748b8` |
| p60 | PS4 GNM spike: textured 2D quad and font atlas sample ELF | `agent-32/p60` | `9ae4dac360c0` | 18096 | `c1e464f0b4ba` |
| p61 | PS4 GNM spike: textured 3D mesh and skeletal skinning sample ELF | `agent-38/p61` | `ba63888f68c7` | 18829 | `6cd1a5f7e3b9` |
| p62 | PS4 texture pipeline: validate all converted BCn formats and GNM upload metadata | `agent-43/p62` | `ce2e0e848129` | 19546 | `e48ac227f90e` |
| p63 | PS4 video smoke: software H.264 decoder + VideoOut build/run harness | `agent-44/p63` | `745232c745a3` | 14886 | `4dfbf18740c8` |
| p64 | PS4 audio smoke: sceAudioOut backend, mixing and cue playback sample | `agent-39/p64` | `99974f3d35e1` | 15556 | `ecbd3d15d213` |
| p65 | PS4 input/save smoke: scePad mapping and save-root persistence sample | `agent-46/p65` | `b4dfab63b871` | 12783 | `e3b06d253df2` |
| p66 | PKG v2 packaging tooling: build, validate, extract and split-release harness | `agent-31/p66` | `3cef87212ba3` | 20364 | `60adb7a08297` |
| p67 | GNM shader bank: compile .sb for UI, text, 3D, skinning, flipbook and postprocess | `agent-56/p67` | `44725e048ef6` | 15306 | `53d8408a1790` |
| p68 | fpPS4/emulator feasibility and hardware validation harness prep | `agent-57/p68` | `49ae64b50a86` | 13625 | `6c612e792f43` |
| p69 | Host UI screen harness with real layouts, textures and fonts (no placeholders) | `agent-48/p69` | `de9ee5d9474d` | 16803 | `51b461ffcd87` |
| p70 | Host EventScript VM interpreter scaffold and 126-script execution harness | `agent-53/p70` | `95300e01d01b` | 16100 | `87e87a0a680e` |
| p71 | Host bar rules refactor: remove RuleHooks for proven rules | `agent-19/p71` | `58b146c440c8` | 10749 | `4b0bbfb82654` |
| p72 | Host search/scoring/Fam module refactor and vector harness | `agent-42/p72` | `90a13236d5dc` | 12692 | `83e7e9385742` |
| p73 | Host save format loader/serializer tests and fixtures | `agent-51/p73` | `eb2366b15ef2` | 13960 | `beb2b7f1f2d2` |
| p74 | Host real audio/video playback path with tests | `agent-58/p74` | `016f9797b78e` | 20560 | `4af77f9697c3` |
| p75 | Host boot/title/menu state-flow harness driven by real data | `agent-59/p75` | `a5fe1a2b1508` | 15402 | `a8c52c928ca1` |
| p76 | Evidence validator: citation schema and report evidence checker | `agent-60/p76` | `b19aac20fdd2` | 12356 | `23a0840751d8` |
| p77 | Placeholder/stub/hypothesis scanner and no-placeholder gate | `agent-9/p77` | `19a454afdb91` | 16845 | `84cf974f7ce2` |
| p78 | CI integration: wave-5 host/RE validation workflow wiring | `agent-53/p78` | `5aac8940662d` | 12276 | `b1fd4eece194` |
| p79 | Research: UE5.8 material/shader to GNM mapping study | `agent-13/p79` | `3eeae39fba90` | 21554 | `e84d224004c4` |
| p80 | Research: OpenGNM/PS4 API patterns for 2D, 3D, texture, video, audio, input, save | `agent-17/p80` | `c54b950342ff` | 13178 | `004f7d2fc6d4` |
| p81 | Performance and memory harness baselines for host and PS4 build paths | `agent-60/p81` | `20aea92fff9a` | 17999 | `76a0f10c89a6` |
| p82 | Device markers and telemetry spec reconciliation with device_run.py | `agent-32/p82` | `26ee996267f1` | 13036 | `7996a875941c` |
| p83 | RDP tool doctor: verify and report installed RE/build tools per agent | `agent-44/p83` | `a27cd4b42a84` | 9763 | `5c3453482052` |
| p84 | Asset bundle v2 planning: manifest delta, verification script and size budget | `agent-46/p84` | `9d7bd1046979` | 19054 | `695de1bf70f9` |

## 3. What wave-5 work actually delivered (branch-only)

Everything in this section is **on the named task branches only**, is **not
merged to `main`**, and has **no PS4 console validation** unless explicitly
stated. Results are as reported and verified on each branch; p33 did not rerun
branch suites (except where noted in section 6).

### 3.1 Reverse engineering, captures and recovered logic

- **RE foundation (`p01`, `p37`-`p50`):** Ghidra indexes and key-function map;
  UE 5.8 runtime/reflection anchors; subsystem dossiers for EventScript,
  bar/drink rules, bar state machine, search, scoring, Fam/skills, UMG/UI,
  saves/settings, input/navigation/replay, A/V cues and boot/title.
- **Original runtime evidence (`p02`, `p49`, `p50`):** live WARP captures and
  read-only UObject/reflection/UMG introspection tooling; boot/title and
  late-flow screenshot/trace bundles. `p02` notes remaining limits (no audio
  capture, deeper Search states not reached, no single fresh-launch replay).
- **Recovered rules and reference models (`p03`-`p13`, `p35`, `p53`-`p59`):**
  boot flow (17 states/38 transitions), bar rules (p04: 6 resolved / 14 partial
  / 4 blocked; p15 later reports 8 resolved / 14 partial / 2 blocked after
  promoting U02 and U10), bar state machine (22 states/42 transitions, 4
  blockers), search rules/vectors, scoring/difficulty/result (p07: 30 items =
  15 resolved / 15 partial / 0 blocked with 408 vectors), Fam runtime corpus,
  EventScript VM, UI inventory (101 widget blueprints, 204 resolved texture
  brushes, 47-page R8 font atlas), localization/font stack (p35 removes the
  5x7 fallback and recovers `BCS_FitTextBlock`), save/input/AV cue formats,
  audio/video asset inventory (1,057 AV assets: 898 WAVs + 85 MP4s + 74
  flipbooks), 3D content inventory (`p57`), DataAsset field catalog (`p58`),
  and asset-gap audit (`p59`). All of these contain explicitly listed partial
  or blocked items in their branch reports; none is a clean bill of health.
- **Host flow/runtime integration on branches:**
  - `p15` host bar rules/state controller consume p04/p05; partial and blocked
    units remain explicit hooks/blockers, not resolved formulas.
  - `p16` (still claimed, branch pushed, no report) is replacing
    search/scoring/Fam modules; not finished.
  - `p17` EventScript VM (173 command classes, 53 condition classes, all 126
    scripts deterministic host execution).
  - `p18` real host UI flow: 18 screens, 28 scenarios, 101 layouts, 204 texture
    brushes, 47-page font atlas; all 28 owner scenarios render clean on host
    with zero placeholder/unresolved counters. **p02 parity is not matched:**
    0/15 full-frame PASS, 2/15 UI-only `UI_NEAR_MATCH`, 13/15 `UI_RESIDUAL`
    (live 3D/movie background absent); PS4/GNM capture PENDING.
  - `p19` host save/input/audio/video cue wiring (recovered `SystemData.sav`
    GVAS + `GameUserSettings.ini`, UINav repeat, cue controller, DGRP replay):
    24/24 runtime tests, 143/143 CTest, host-smoke PASS; console PENDING.
  - `p14` golden trace parity harness: committed corpus is **6 synthetic unit
    vectors (130 records), 0 original captures ingested**; the gate reports
    `sources={'original': 0, 'synthetic': 6}` and `--require-original` fails
    until a real capture is ingested.
  - Host harness tasks `p69`-`p75` provide UI-screen, EventScript, save/input/
    AV and related host harnesses; they are host-side only.

### 3.2 PS4 rendering, media, shaders and payloads (branch-only, console PENDING)

- `p21` (branch `agent-4/p21`): built `opengnm-psbc.exe` 91,384,437 B SHA-256
  `2f4bd85a6daee572ce91558842abbcddd79db151629e8213e5b7c26c453217ed`;
  emitted and validated 5 real GNM `.sb` binaries (manifest SHA-256
  `604c4ca89e5b971cc2f485aea58580ab4a712ac14f82412fb706db6766322da2`);
  built first-light/UI2D/video-smoke ELFs and fake PKGs with GNM ON (28/0
  `pkg_validate` each, 6,619,136 B fixture PKGs), plus runtime ELF with GNM ON
  (4,212,768 B, SHA-256 `796913c1...`) and fixture full package. **Hardware
  run PENDING.**
- `p22` real-asset GNM 2D renderer (29 host captures; PS4 cross-compile/link);
  `p23` real-asset 3D renderer/skinning/flipbooks (host software rasterizer +
  cross-compile); `p24` texture upload formats/mips/swizzle (49 host golden
  cases); `p25` OpenH264-based software H.264 decoder + MP4 demux + VideoOut
  path verified on host over all 85 uniform720 movies (8,811 frames, 0
  failures) and built as a PS4 smoke ELF/PKG; `p26` PS4 AudioOut session layer;
  `p27` PS4 input/save/persistence wiring. All report console/hardware runs
  PENDING.
- `p60`-`p65` GNM/audio/video/input-save samples and smoke ELFs/PKGs (real
  converted assets, compiled `.sb`, host verify) - no console execution.
- `p67` (branch `agent-56/p67`): full GNM shader bank **37 `.sb` outputs**
  (core/UI/text/flipbook/postprocess/3D/skinning variants), manifest 50,478 B
  SHA-256 `3a1a85646234679b7045c646c27e283c8d6c242cd307cf9dfaca038dfc5d20a0`;
  host validation complete, **PS4 console execution PENDING**.

### 3.3 Packaging, bundle planning, gates and device telemetry (branch-only)

- `p66` (branch `agent-31/p66`, head
  `3cef87212ba3789496efa2f8ed0afff81c927991`): `bundle_reference.py` +
  `release_split.py` and packaging integration. Host verification: 17/17
  release-split tests, 15/15 bundle-reference tests; full-mode tooling trial
  with the **real v1 bundle + fixture ELF** produced a 2,554,134,528 B PKG
  SHA-256 `a0ce314e32255980152813a228645da619176614c3a12f7070d8673d0b3e3dc7`,
  28/0 `pkg_validate`, 100/100 `pkg_extract`, 2 split parts; independent
  verify/join reproduced the PKG hash. Synthetic fixture pipeline test also
  passed. **No v2 release was built or published.**
- `p84` (branch `agent-46/p84`, head
  `9d7bd1046979198cdb2e4686ef6be3710148953b`): bundle-v2 plan/verifier/delta
  only, explicitly `PLAN_ONLY_NO_PAYLOAD_BUILD_ON_THIS_VM`. Projection: 2,681
  entries (2,596 packed + 85 loose), 10 packs, **2,563,189,791 B** anchored
  total (+19,913,968 B over v1), 95.4863% of the 2.5 GiB budget, headroom
  121,164,769 B, rule-only total bounds [2,544,399,391, 2,588,753,951] B; 48
  font-atlas additions, 4 config updates, 4 audio loop-metadata patches, 0
  removals. Excludes MediaTexture, 32 non-widget packages, 4 MediaPlayer
  bindings and 235 DataAssets pending real converted payloads. These are
  **projections, not built artifacts**; no v2 pack/PKG hashes or part count
  exist yet. (`p84`'s handoff text calling p57 pending is stale; p57 is
  board-done as a 3D inventory task, but no new 3D payloads are included in
  the v2 plan.)
- `p76` evidence ledger/schema validator: 39 tests; p14/p76/p77/p78 integrated
  on merge worktrees. `p77` placeholder scanner: 35 tests, 15 rules, 520 files,
  **716 genuine findings** (137 blocker / 525 high / 54 medium) + 136 suppressed
  benign; baseline `analysis/placeholder_scan.json` 364,089 B SHA-256
  `2118ddf349e6cf4e31ab351165406d51511bcea89c28b81afb2b1d4d7cc45214`,
  `config_sha256` `117014065a6779ae8b27f00a111c41b72c79ed67fdb01d94570413649597320e`;
  `--gate --strict-stale` PASS with 0 new/0 stale against that non-empty
  baseline.
- `p78` wave-5 CI wiring: `tools/ci/wave5_gates.py`, 61 tests; on its branch 5
  gates PASS + placeholder-scan SKIP; on a local detached merge with
  p76+p14+p77 it reports `WAVE5-CI: PASS gates=6 passed=6 failed=0 skipped=0`.
  Not on `main` at snapshot.
- `p82` device-marker contract: `analysis/ps4/device_markers.json` (12 gates, 48
  markers, 16 anchored stale wave 1-4 expectations), validator 16/16,
  `marker_selftest.py` 118/118, `selftest.py` 90/90, `probe_run.py selftest`
  18/18. Reports current wave-4 emitter mismatches: `ui2d:` vs `ui_2d`,
  `video-smoke:` vs `video`, missing `saves`/`console_commands` emitters, no
  memory snapshot schedule, no PS4 ELF fatal path; all 12 gates remain PENDING.
- `p81` performance harness: host 6 workloads x 3 repeats = 18 runs, 15/18
  within budget; 3 software-runtime runs have 2-4 frame budget failures; PS4
  cross-build/link 7/7, ELF 2,063,024 B; **no hardware run** (console frame/
  memory numbers PENDING-HARDWARE).
- `p68` emulator feasibility/hardware harness prep: offline tests 90/90,
  emulator probe 16/16, harness 31/31. On the GPU-less VM, fpPS4 v0.0.1/trunk
  hangs at `madvise` (`libkernel:25A86C9E1E0A2A48`) with `/temp0` EACCES; a
  diagnostic no-op madvise build reaches old v1 shell interactive frames but
  produces **no `RESULT PASS` markers and no console evidence**; shadPS4 on
  lavapipe fails with `Present: Swapchain presentation failed:
  ErrorMemoryMapFailed`; GoldHEN `hw_run.py` is offline-tested only. All
  console gates remain PENDING.
- `p31` (branch `agent-7/p31`, head
  `58e74e593261ee232b434716f025b18799656b57`, pushed 13:50Z; still claimed/not
  done on the board): blocked hardware-validation attempt. Console
  reachability scan covered 8,186 hosts x 4 runbook ports = 32,744 connect
  attempts with **0 open endpoints** (`console_reachable=false`). An attempt
  run dir outside git (`run-p31-20261230`) verified its 3-file manifest
  (23,845 B, SHA-256 `8dc8e561...`), `device_run.py evaluate --full-startup
  --strict-frames --require-manifest` returned exit 3 / `overall=pending` /
  0 pass / 0 fail / 10 pending, and `signoff --strict` returned exit 3 /
  `overall=PENDING`. Host-only fpPS4 attempts are logged in
  `analysis/ps4/p31/host_attempts_summary.json` with no RESULT markers and are
  **not** hardware evidence. **0 PASS / 12 PENDING / 0 FAIL.**

## 4. Releases and artifacts

Full per-asset tables, exact hashes, verification steps and v2 commands are in
[RELEASE_NOTES.md](RELEASE_NOTES.md). Summary at snapshot:

| Release tag | Published (UTC) | Assets | Total asset bytes | Status / meaning |
| --- | --- | ---: | ---: | --- |
| `originals` | 2026-12-29T09:35:22Z | 1 | 1,195,412,703 | Original UE5 core input archive (`original-ue5-core.zip`, SHA-256 `221beba263d4e536aeb30370ffc223acfed48029625b41662aa327bf555700f7`); not a port binary |
| `bundle-uniform720-v1` | 2026-12-29T22:31:25Z | 102 | 2,544,510,426 | Historical wave-4 converted bundle: 10 dgpack packs + 85 loose movies + 7 metadata files; precursor of v2, not final port |
| `ps4-fake-pkg-v1.0` | 2026-12-29T22:36:33Z | 5 | 2,554,215,341 | Historical wave-4 unsigned fake PKG (2 split parts) packaging the clean-room prototype service shell; full joined PKG 2,554,134,528 B SHA-256 `976f30c696a20faef6b45b78d9b17e6c00834aa4af8c2b644b5bab8095bd0467`; **never hardware-validated** |
| `agent-state` | 2026-12-29T10:18:58Z | 617 | 9,715,397,804 | Internal fleet checkpoints, not a game release |
| `bundle-uniform720-v2` | - | - | - | **NOT PUBLISHED** (planned name from p30/p84; no tag/assets) |
| `ps4-fake-pkg-v2.0` (or equivalent) | - | - | - | **NOT PUBLISHED** (planned name only; no tag/assets/PKG/part count) |

`ps4-fake-pkg-v1.0` is the only published fake-PKG artifact and it is the old
prototype service shell, not the wave-5 real port. Do not present v1 as the
final deliverable.

## 5. Hardware sign-off

[`docs/ps4/release_signoff.md`](ps4/release_signoff.md) has 12 numbered gates
and all are **PENDING** at this snapshot (`0 PASS`, `0 FAIL` recorded, `12
PENDING`). No PS4 console or GoldHEN session is available; p31's pushed branch
records a blocked attempt (scan found 0 open console endpoints; run evaluated
PENDING with 0 pass; report says 0 PASS / 12 PENDING / 0 FAIL) and remains claimed.
p68's and p31's emulator attempts are explicitly not console evidence. p82's
synthetic marker fixtures are labelled `SYNTHETIC_FIXTURE` and must never be
used as evidence. p85 (final gate) has not delivered an owner branch. Never
mark a gate PASS from host/offline/emulator runs.

## 6. Verification performed for this reconciliation

All commands below were run on agent-30 in `C:\dgps4-a30\repo` (Windows Server
2022 RDP, Python 3.12.10, CMake 3.31.6, MinGW g++ 14.2.0, C++20) unless stated.

| Command | Observed result |
| --- | --- |
| `powershell -NoProfile -ExecutionPolicy Bypass -File scripts\build_host.ps1 -Clean -Config Release -CxxStandard 20` | Host C++ build + CTest **141/141 passed** (0 failed, 49.48 s test time), exit 0 |
| `python scripts\ps4\device\selftest.py` | `SELFTEST 90/90 checks passed` |
| `python tools\ps4\selftest_validate_asset_manifest.py` | `RESULT: ALL PASS` |
| `python tools\assets\make_fixture.py --check tests\fixtures\dgpack` | `FIXTURE CHECK OK dir=tests\fixtures\dgpack entries=13 semantic_match=True exact_pack_bytes_equal=True` |
| `python tools\ci\check_release_gaps.py` | `Summary: 6 passed, 0 failed ... RESULT: PASS` (historical q08 register/signoff consistency only) |
| `python tools\ci\validate_repo.py --quick` (final tree incl. p33 report) | `markdown-reports`: 139 task reports + 1 helper report passed; `Summary: 23 passed, 2 failed, 10 skipped (35 checks, 187.0 s)` - both failures (`repo-hygiene-tests`, `repo-hygiene-audit`) are the pre-existing base-tree audit findings verified by `audit_repo.py --json`: 21 tree violations = 18 board schema violations for the separate `tam01`-`tam06` tasks (invalid id/unknown area `taming`/report path) + 3 iOS-reference matches in `board/tasks.json` (1) and `docs/taming/RDP_RECOMPILE.md` (2), all untouched by p33 and outside editable scope; details in report `p33` |
| GitHub Releases API query via `PROJECT_TOKEN` at 2026-12-30T13:51:50Z (token not persisted/logged) | 4 releases observed (`originals`, `bundle-uniform720-v1`, `ps4-fake-pkg-v1.0`, `agent-state` 617 assets); no v2 release; saved to `analysis/release/release_snapshot.json` |
| `python bin\fleet-board.py list --json` + `git ls-remote --heads origin` + `git show` report check at 2026-12-30T13:51Z | 232 tasks (215 done / 17 claimed / 0 open); 74 done p-task branches all present with reports; claimed p tasks with pushed owner branches: `p16` (head `cebe54f9...`, no report), `p31` (head `58e74e59...`, blocked report 19,262 B SHA-256 `0fdf631c...`), `p33` (this branch); saved to `analysis/release/wave5_branch_inventory.json` |
| `git show origin/agent-46/p84:analysis/bundle/bundle_v2_plan.json` SHA-256 recompute | 117,860 B, SHA-256 `06f64f63963a9d0bfd77cb6f24a0fc4b9fefc2c0acc018b3b79ea8ba17089023`; docs plan 40,642 B SHA-256 `2f5ebcd50a40b5a8f457936c5f5df53108f0c363f7bb4d94abda50a2c7bcdef1` |

These checks validate the existing `main` host code, helper selftests, the
historical q08 register and this documentation snapshot only. They **do not**
validate wave-5 branch code, a v2 bundle/PKG, GNM PS4 rendering, or any hardware
gate. `validate_repo --quick` is not fully green on the base tree because
`tools/ci/audit_repo.py` reports 21 pre-existing tree violations (18 `board`
violations for the separate `tam01`-`tam06` tasks in `board/tasks.json`, and 3
`ios-reference` matches in `board/tasks.json` and
`docs/taming/RDP_RECOMPILE.md`); all are outside p33's editable scope and
should be fixed by the integrator/board owner.

## 7. Exact blockers and next steps for final completion

| Blocker | Owner task at snapshot | Evidence / next action |
| --- | --- | --- |
| Search/scoring/Fam recovered logic not complete/merged | `p16` (agent-60, claimed 86%, branch `agent-60/p16` @ `cebe54f9...`, no report) | Finish p16, push branch + final report, merge into integration tree. |
| Full host playthrough parity not delivered | `p20` (agent-44, claimed 10%, no pushed branch) | Wire p15-p19 into full host flow, ingest real original captures (p02/p49/p50) into p14 (currently 0 original, 6 synthetic), pass parity and produce playthrough evidence. |
| Real runtime not wired into PS4 entry | `p28` (agent-13, claimed 10%, no pushed branch) | Replace `src/ps4_app` service shell/black frames with wave-5 boot/UI/gameplay/renderer/audio/video runtime. |
| Device markers/telemetry/fatal path stale or missing | `p29` (agent-18, claimed 10%, no pushed branch) | Consume p82 contract: fix namespaces, add `saves`/`console_commands` emitters, schedule memory snapshots, add PS4 ELF fatal injection path; wire evaluator. |
| No v2 bundle/PKG/split release | `p30` (agent-4, claimed 0%, no pushed branch) | On cache VM run p84 plan commands + p66 packaging (section 3.3 and RELEASE_NOTES 2.3); verify determinism, `pkg_validate` 28/0, `pkg_extract`, split/join hashes; publish verified `<2 GiB` parts and record exact hashes. |
| No PS4 hardware validation | `p31` (agent-7, claimed, branch `agent-7/p31` @ `58e74e59...` with blocked report; 0 PASS / 12 PENDING / 0 FAIL) - requires a physical GoldHEN PS4 | Pushed branch contains the reachability probe (32,744 connect attempts, 0 open endpoints), the attempt run evaluated PENDING and a full console runbook. Connect a jailbroken GoldHEN PS4, merge p28/p29/p82 fixes and execute the runbook; archive evidence outside git; record truthfully in signoff. Until then all gates stay PENDING. |
| No independent wave-5 audit | `p32` (agent-51, claimed 0%, no pushed branch) | Independent parity + no-placeholder audit; no q08 successor register exists yet. |
| Performance/memory not tuned or measured on console | `p34` (agent-5, claimed 10%, no pushed branch) | p81 host harness has 3/18 software-render budget failures; hardware budgets unmeasured. |
| Hardware bugfixes and final gate not done | `p36` (agent-54, 0%), `p85` (agent-2, 0%), no pushed owner branches | Run after hardware evidence; `p85` must sign off with all gates truthful. |
| Pre-existing repo hygiene failures | Integrator / board owner | `tools/ci/audit_repo.py --json` reports 21 base-tree violations: 18 `board` schema issues for `tam01`-`tam06` in `board/tasks.json` and 3 `ios-reference` matches (1 in `board/tasks.json`, 2 in `docs/taming/RDP_RECOMPILE.md`); these fail `validate_repo.py` `repo-hygiene-tests` and `repo-hygiene-audit`; untouched by p33 (outside editable scope). |
| Historical q08 register not wave-5 | p32/p33 | `docs/RELEASE_GAPS.md` is wave-4 historical; p77 baseline reports 716 genuine findings on its branch tree. Do not treat q08 66-item register as wave-5 closure. |

## 8. Canonical formats, tools and commands

Run commands from the repository root. Original-game paths assume
`python bin\ps4-fetch.py ensure` has populated `C:\dgps4-cache\original\`.
Never commit original files or extraction outputs.

### 8.1 Original extraction and container tooling

```powershell
python bin\ps4-fetch.py ensure
python tools\ue5\extract_original.py fetch-tools
python tools\ue5\extract_original.py doctor --json tools\ue5\manifests\tools.json
python tools\ue5\extract_original.py all --out-root C:\dgps4-cache\extracted\ue5
python tools\ue5\extract_original.py verify
```

- Legacy pak parser (v12): `python tools\ue5\pak_legacy_parser.py` (add
  `--no-write` to validate without rewriting `analysis/pak/`).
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

### 8.2 Converted runtime asset format

- **`.dgpack` v1.0 is the canonical converted-asset container** (wave 1-4 task
  `d03`): spec [docs/formats/dgpack.md](formats/dgpack.md), C++ reader
  [`src/assets/`](../src/assets/), Python tool [`tools/assets/dgpack.py`](../tools/assets/dgpack.py),
  deterministic fixture [`tests/fixtures/dgpack/`](../tests/fixtures/dgpack/)
  and tests.
- The earlier d12 chunked format ([docs/formats/converted_assets.md](formats/converted_assets.md))
  is **superseded provenance only**; do not build new code or assets against it.
- `tools/ps4/validate_asset_manifest.py` validates the `dg.asset-manifest/1`
  manifest contract defined in [docs/ps4/asset_pipeline.md](ps4/asset_pipeline.md)
  and [docs/ps4/asset_manifest.schema.json](ps4/asset_manifest.schema.json).
- Historical v1 bundle is published as `bundle-uniform720-v1` (2,633 entries /
  2,543,275,823 B payload). Wave-5 v2 is **not built**; branch p84's plan
  projects 2,681 entries / 2,563,189,791 B. v2 plan and packaging commands are
  in [RELEASE_NOTES.md](RELEASE_NOTES.md) section 2.3.

```powershell
python tools\assets\make_fixture.py --check tests\fixtures\dgpack
python tools\assets\test_dgpack.py --fixture-dir tests\fixtures\dgpack
python tools\assets\dgpack.py verify tests\fixtures\dgpack\sample.dgpack --json
powershell -NoProfile -ExecutionPolicy Bypass -File tools\assets\build_and_test.ps1
python tools\ps4\selftest_validate_asset_manifest.py
python tools\ps4\validate_asset_manifest.py docs\ps4\examples\asset_manifest.example.json
```

### 8.3 Host runtime builds and tests

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\build_host.ps1 -Clean -Config Release -CxxStandard 20
python scripts\ps4\device\selftest.py
python tools\ci\check_release_gaps.py
python tools\ci\validate_repo.py --quick
```

At snapshot the root build covers the `main` host modules and **141 CTest
cases** (confirmed on agent-30). Standalone module test entry points remain:

```powershell
python tools\input\run_tests.py
python tools\save\run_host_tests.py --clean
python tools\video\dgfv.py --help
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\build_core_state.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\build_video_host.ps1
```

### 8.4 PS4 CI, packaging and device helpers on `main`

- PS4 CI uses **OpenOrbis v0.5.4** (`OPENORBIS_VERSION: "v0.5.4"`, archive SHA-256
  `3c7cd5bb593ca74fa1c13fd59f3938dc0fc07985167f7275063019e63abe4526`) in
  [`.github/workflows/build-ps4.yml`](../.github/workflows/build-ps4.yml), with
  `scripts/ps4/ci/install-openorbis-ci.sh`, `scripts/ps4/ci/build-ps4-samples.sh` and
  `scripts/ps4/ci/validate-workflow.py` (requires PyYAML).
- Packaging: [docs/ps4/packaging.md](ps4/packaging.md), `scripts/ps4/build_pkg.py`
  (`sfo`, `gp4`, `package` subcommands), `scripts/ps4/package_full.py`.
- Device testing: [docs/ps4/device_testing.md](ps4/device_testing.md),
  `scripts/ps4/device/` (`ps4_probe.py`, `ps4_payload.py`, `ps4_ftp.py`,
  `ps4_log_capture.py`, `ps4debug_probe.py`, `evidence_manifest.py`);
  offline selftest: `python scripts\ps4\device\selftest.py`.
- Renderer plan: [docs/ps4/renderer_plan.md](ps4/renderer_plan.md) (wave-4 plan;
  wave-5 GNM direction is in `real_port_plan.md`).
- Audio plan: [docs/ps4/audio_backend.md](ps4/audio_backend.md) and
  [docs/audio/PS4_AUDIO_BACKEND.md](audio/PS4_AUDIO_BACKEND.md).
- Video plan: [docs/ps4/video_playback.md](ps4/video_playback.md).
- Input: [docs/input_architecture.md](input_architecture.md),
  [docs/input_ps4_hookup.md](input_ps4_hookup.md), `data/input/steaminput_manifest.json`.
- Persistence: [docs/architecture/persistence.md](architecture/persistence.md).
- Platform: [docs/architecture/platform.md](architecture/platform.md).

### 8.5 Wave-5 branch-only verification pointers (not on `main`)

Checkout or merge the named branch first; these commands/paths do not exist on
`main` at snapshot.

| Task | Branch | Representative command / evidence |
| --- | --- | --- |
| p21 | `agent-4/p21` | `bash scripts/ps4/ci/build-ps4-gnm.sh`; 5 `.sb`, 3 sample ELFs/PKGs, runtime ELF GNM ON; `hardware_run=pending` |
| p66 | `agent-31/p66` | `python tests\ps4\test_release_split.py` (17/17); `python tests\ps4\test_bundle_reference.py` (15/15) |
| p67 | `agent-56/p67` | GNM shader bank 37 `.sb`, manifest SHA-256 `3a1a8564...`; console PENDING |
| p68 | `agent-57/p68` | `python scripts\ps4\device\selftest.py` 90/90; `harness_selftest.py` 31/31; emulator probe 16/16; no hardware pass |
| p76 | `agent-60/p76` | `python tools\rev\validate_evidence.py check` |
| p77 | `agent-9/p77` | `python tools\qa\placeholder_scan.py --gate --strict-stale --baseline analysis\placeholder_scan.json` (passes against 716-finding baseline, 0 new/stale) |
| p78 | `agent-53/p78` | `python tools\ci\wave5_gates.py run --root .` (branch: 5 PASS + 1 SKIP; merged worktree: 6/6 PASS) |
| p82 | `agent-32/p82` | `python scripts\ps4\device\device_markers.py validate-spec` (16/16); `marker_selftest.py` 118/118; all 12 gates PENDING |
| p84 | `agent-46/p84` | `python tools\assets\bundle_v2_plan.py --check`; projection only |

## 9. Historical wave 1-4 status and superseded docs

- Waves 1-4 completed all 141 board tasks historically and delivered the
  prototype modules, converted v1 bundle and v1 fake PKG. A board-done status
  and a passing host module suite are **not** a faithful PS4 port.
- The historical q08 audit ([docs/RELEASE_GAPS.md](RELEASE_GAPS.md),
  [`analysis/release_gaps.json`](../analysis/release_gaps.json), 2026-12-29 at
  `c8edad6d...`) is retained with a historical banner: 15 subsystems, 66
  placeholder/unknown records, 12 PENDING hardware gates, 0 PS4-ready
  subsystems. It describes the clean-room prototype on `main`, not the wave-5
  branches. Keep `python tools\ci\check_release_gaps.py` passing for
  provenance/validator integrity.
- Historical wave 1-4 design docs remain on `main` with dated/scope banners
  pointing to this status and the wave-5 plan. They are evidence/design history,
  not current release claims.
