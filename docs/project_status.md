# Drunken Goddess Reflux PS4 port - canonical project status (wave 5)

**Snapshot:** 2026-12-30T17:15Z, based on `origin/main` at
`1297c60f10b3fec65565cb0f0a762b38254ef6d9` (2026-12-30 16:27:07Z), the p94
reconciliation branch `agent-35/p94` (based on that commit), a board listing
(`fleet-board.py list --json`) and the p85 release-gate evidence bundle at
`analysis/release_gate/final/`. This document is the single source of truth for
what is verified, what is on `main`, what exists only on wave-5 task branches,
what is released, and what remains open.

Related documents:

- [README](../README.md) - project overview, quick start, ground rules.
- [Release notes and artifact reconciliation](RELEASE_NOTES.md) - exact
  published asset hashes, v2.0 verification evidence, v2.1 repack handoff and
  reproduction commands.
- [PS4 hardware release sign-off](ps4/release_signoff.md) - all 12 hardware
  gates **PENDING**; p85/p94 prerequisite status.
- [Wave-5 real port plan](ps4/real_port_plan.md) - the definition of done and
  current gate status.
- [Historical wave-4 q08 gap register](RELEASE_GAPS.md) - 15 subsystems, 66
  placeholder/unknown items, 12 PENDING gates; retained as provenance, **not**
  a wave-5 audit.
- Machine-readable p85/p94 evidence:
  [`analysis/release_gate/final_verdict.json`](../analysis/release_gate/final_verdict.json),
  [`analysis/release_gate/p94_p85_blocker_audit.json`](../analysis/release_gate/p94_p85_blocker_audit.json),
  [`analysis/release_gate/p94_p85_snapshot/README.md`](../analysis/release_gate/p94_p85_snapshot/README.md)
  and [`analysis/release_gate/p94_doc_audit_agent8.json`](../analysis/release_gate/p94_doc_audit_agent8.json).

## 0. Bottom line at this snapshot

Wave 5 is a **faithful reverse-engineered port** of Drunken Goddess Reflux from
the original Windows UE 5.8 shipping build, using the same original assets and
recovered original logic. Waves 1-4 were a clean-room prototype and are
**superseded** by wave 5.

At 2026-12-30T17:15Z:

| Question | Answer / evidence |
| --- | --- |
| Is the wave-5 real port integrated on `main`? | **NO.** `origin/main` (`1297c60f...`) still contains the wave 1-4 prototype plus tooling. It has **139 task reports and zero `reports/tasks/p*.md`**. All 82 board-done wave-5 `p*` task branches are **unmerged**. The p94 branch adds reconciled docs, the frozen p85 evidence bundle and audit tooling only - no wave-5 runtime code. |
| Is the wave-5 runtime playable on PS4? | **NO / NOT DEMONSTRATED.** The final gate `p85` returned **BLOCKED (exit 2, NOT release-ready)** with **15 explicit blockers**. `p28` runtime integration is WIP on `agent-13/p28` @ `20ad5406c6` (no p28 report); p28 is split into `p28` (RuntimeEngine core), `p91` (entry wiring), `p92` (GNM-ON ELF/audit), `p93` (PKG v2.1 repack), `p94` (this docs/evidence audit) and `p95` (final gate rerun), all claimed. |
| Are the placeholders gone? | **NO.** The p85 strict wave-5 no-placeholder gate FAILED: **44 blockers + 41 warnings = 85 findings**, 10/10 rules triggered, 213 files scanned. The branch-only `p77` baseline records **716 genuine findings** (137 blocker, 525 high, 54 medium) across 520 files. Historical q08 register has 66 open placeholder/unknown items and is not a wave-5 audit. |
| Has a final wave-5 release been published? | **NO final release.** Two wave-5 **v2.0 prereleases** are published and artifact-verified: `ps4-fake-pkg-v2.0` (7 assets, 2,574,936,406 B; joined PKG 2,574,843,904 B, SHA-256 `9fa31ab52e22639e3ba320b28d2e3f486b3faf64b1975ae69367c6b661994866`) and `bundle-uniform720-v2` (102 assets, 2,564,463,802 B). **v2.0 is not the final runtime:** the published PKG embeds the p21 GNM-ON ELF `796913c1cd43c978765925d1bd8e4a6f176817a3401493d58fce56aed5aca92c` (4,212,768 B) with zero p29 device-marker emitters and no p28 runtime, so a **v2.1 repack is required** (`p93`). |
| Have any PS4 hardware gates passed? | **NO.** All **12/12** gates in [release_signoff.md](ps4/release_signoff.md) are **PENDING** (0 PASS / 0 FAIL). No physical PS4 console/GoldHEN run has been performed. `p31` records a blocked attempt (0 PASS / 12 PENDING / 0 FAIL); emulator/synthetic attempts are not evidence. |
| Is the final release complete? | **NO - BLOCKED.** p85 verdict `BLOCKED`, exit 2, `release_ready=false`; 14 components = 8 PASS / 5 BLOCKED / 1 FAIL (`no_placeholder`). Independent p94 audit: **15/15 p85 blockers OPEN_BLOCKED at p85, 0 closed** (`PASS_15_OF_15_OPEN_BLOCKED_AT_P85`). |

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

Wave-5 branch-only evidence adds (not rerun by p94; see the named branch
reports and section 3):

- `p01` (branch `agent-5/p01`): Ghidra 12.2 pipeline and compact indexes
  covering **292,539 functions**, **106,930 strings and xrefs**, **13,801 native
  UE reflection rows**, **12,971 reflection callgraph rows**, and **132
  decompiled targets**.
- `p02` (branch `agent-6/p02`): original exe runs under D3D11 WARP on the
  GPU-less runner; captured a 3,864 s live session with 1,292 trace records,
  122 SendInput events, 162 raw screenshots, and 32 curated 960x540 PNGs across
  all 8 requested categories. Limits recorded by p02: calibrated interactively,
  no end-to-end fresh-launch replay, no audio capture, deeper Search states not
  reached.
- `p09`/`p17`: EventScript VM recovery over all 126 decoded scripts (169 native
  command handlers + 4 Blueprint command classes and 53 condition handlers);
  p17 reports 173 command classes and deterministic host execution of all 126
  scripts (PS4 PENDING).

## 2. Repository, board and branch state at snapshot

### 2.1 `origin/main` and the p94 branch

- `origin/main` HEAD: `1297c60f10b3fec65565cb0f0a762b38254ef6d9` ("board: add
  Taming follow-ups tam07-tam11 after tam02 done (integration, remaining
  Assembly-CSharp clusters, IL-loss blockers)").
- **139 task reports** under `reports/tasks/` on `main` (all wave 1-4);
  **zero** `reports/tasks/p*.md`; no wave-5 `p*` code, analysis or report is
  merged to `main`.
- Branch `agent-35/p94` (this reconciliation; 2 helper commits + p94 docs
  commit ahead of `1297c60f`) adds:
  - reconciled `README.md`, `docs/project_status.md`, `docs/RELEASE_NOTES.md`,
    `docs/RELEASE_GAPS.md`, `docs/ps4/{release_signoff,real_port_plan,packaging,device_testing}.md`
    and scope notes in the historical wave 1-4 docs;
  - the p85 verdict + 37-file evidence bundle copied byte-for-byte to canonical
    `analysis/release_gate/final/` and `analysis/release_gate/final_verdict.json`;
  - a frozen p85 candidate snapshot at
    `analysis/release_gate/p94_p85_snapshot/` (p85 signoff, p30/p85 reports,
    `src/ps4_app/device_markers.cpp`, `analysis/release_gaps_wave5.json`,
    `docs/ps4/release_gaps_wave5_reconciliation.md`, manifest README);
  - independent p85 blocker audit tool + deterministic JSON
    (`tools/ps4/release_gate/audit_p85_blockers_agent25.py`,
    `analysis/release_gate/p94_p85_blocker_audit.json`, 17 tests) and
    archive-aware doc claim audit tool
    (`tools/ps4/release_gate/doc_claim_audit_agent8.py` + tests);
  - Taming workstream schema/scope support in `tools/ci/audit_repo.py` +
    tests (no `board/tasks.json` edit);
  - `reports/tasks/p94.md`.
- `docs/RELEASE_GAPS.md` + `analysis/release_gaps.json` remain the **historical
  q08 audit** (2026-12-29, base `c8edad6d...`) wrapped in an explicit
  historical archive region; `tools/ci/check_release_gaps.py` stays passing as
  a provenance consistency check. It is not a wave-5 audit.

### 2.2 Board totals (`fleet-board.py list --json`, 2026-12-30T17:15Z)

| Category | Total | Done | Claimed | Open |
| --- | ---: | ---: | ---: | ---: |
| Wave 1-4 tasks | 141 | 141 | 0 | 0 |
| Wave-5 `p01`-`p95` tasks | 95 | **82** | **13** | 0 |
| Separate Taming workstream `tam01`-`tam11` | 11 | 6 | 5 | 0 |
| **All board tasks** | **247** | **229** | **18** | **0** |

The board reports 113 helper assignments across tasks. The 11 `tam*` tasks are
a separate sanctioned Unity recompile workstream listed on the same board
(`tam01`-`tam06` done, `tam07`-`tam11` claimed); they are not part of the
Drunken Goddess wave-5 release and are not counted in the wave-5 inventories
below.

### 2.3 Wave-5 tasks still claimed at snapshot (13)

All 13 claimed `p*` tasks are part of the p16/p20/p28 split follow-up waves:

- **p16 split (search/scoring/Fam):** `p16` (runtime integration), `p86`
  (scoring/result/session-controller conformance), `p87` (Fam/skill runtime &
  level-data conformance).
- **p20 split (host playthrough parity):** `p20` (host flow & trace), `p88`
  (host UI & real original screenshot parity), `p89` (original-golden parity
  harness integration), `p90` (strict wave-5 no-placeholder cleanup).
- **p28 split (PS4 runtime/entry/release):** `p28` (RuntimeEngine core), `p91`
  (PS4 entry real-flow wiring), `p92` (GNM-ON ELF build & strict entry audit),
  `p93` (PKG v2.1 repack with final runtime), `p94` (this docs/claims
  reconciliation & p85 evidence audit), `p95` (final release-gate rerun &
  truthful signoff refresh).

| Task | Owner | Progress | Note |
| --- | ---: | ---: | --- |
| p16 | 60 | 90% | owner merged a17; verified search matrix; awaiting helper branches; branch `agent-60/p16` |
| p20 | 44 | 25% | split 1/4 host flow & trace; branch `agent-44/p20` @ `486a7c4` |
| p28 | 13 | 25% | split 1/6 RuntimeEngine core; branch `agent-13/p28` @ `20ad5406c6`; WIP, no report |
| p86 | 5 | 0% | scoring/result/session-controller conformance |
| p87 | 50 | 25% | base `c108c54` pushed; Fam/skill generator rounds + C++ adapter |
| p88 | 33 | 0% | host UI + real original screenshot parity |
| p89 | 34 | 25% | p14 + originals merged on `agent-34/p89`; manifest 3 original + 6 synthetic; port-vs-original diffs 0/6 PASS (ORIGINAL_PARITY_GAP) |
| p90 | 12 | 8% | baseline reproduced on p20 candidate `486a7c44` (81 findings/45 blockers/36 warnings); slices assigned |
| p91 | 23 | 5% | PS4 entry real-flow wiring & `runtime_entry_v2.md` |
| p92 | 48 | 5% | OpenOrbis/glslang/OpenGNM toolchain staged; waiting on p28/p91 |
| p93 | 51 | 15% | p30 tooling merged; bundle v2 reconstructed/verified; toolchain staged; waiting on p92 ELF |
| p94 | 35 | 0% | this docs/claims reconciliation + p85 blocker evidence audit; helpers a26/a47 |
| p95 | 2 | 5% | final release-gate rerun & truthful signoff refresh; helpers a21/a4 |

### 2.4 Board-done wave-5 task branches (82, none merged)

All 82 done `p*` tasks have an origin branch and a `reports/tasks/pXX.md` at
its head. The done set is `p01`-`p85` except `p16`, `p20`, `p28` (including
`p85`). Key gate/release/reconciliation branches confirmed at snapshot
(`git ls-remote origin`):

| Task | Branch | Head | Outcome |
| --- | --- | --- | --- |
| p29 | `agent-18/p29` | `719e5cba4372972d73d987e848b837a8956d6f7c` | Device markers + telemetry wired into PS4 ELF entry; 12/12 static marker coverage; console run PENDING |
| p30 | `agent-4/p30` | `75e58829e1b0ba9230b0bef297bdadaef59a6fe2` | Bundle v2 + full-mode fake PKG v2.0 built and published as prereleases; PKG embeds p21 ELF -> v2.1 repack required |
| p31 | `agent-7/p31` | `58e74e593261ee232b434716f025b18799656b57` | Blocked hardware attempt: no console reachable, 0 PASS / 12 PENDING / 0 FAIL |
| p32 | `agent-51/p32` | `e9b7f2d07a47797272b224c52f3c2c5572dca08d` | Independent wave-5 audit: `NOT_RELEASE_READY`, 15/15 partial, 927 remaining items, 44 main gate blockers / 716 p77 findings, hardware 0 PASS / 12 PENDING |
| p33 | `agent-30/p33` | `b1cedfce8489c364e52fe77a8e4fbac804283d57` | 13:52Z docs reconciliation, superseded by p94 (recorded 74 done p tasks, no v2 release) |
| p34 | `agent-5/p34` | `238474f626198309699bc87030d925ca5efc8199` | Software rasterizer fast paths + parity; p85 verified 78/78 files identical and 47/47 tests OK; console metrics PENDING-HARDWARE |
| p85 | `agent-2/p85` | `f32138b4f01e1ce838db38ff289ba395c95d1103` | **Final gate verdict BLOCKED (exit 2)**, 15 blockers, 14 components, 12/12 console PENDING; candidate tree `df88f5dd0d5d06f03e421d0278679261cf76d727` |

The full 82-branch list (task ID, branch, head) is recorded in the p85 evidence
`analysis/release_gate/final/branch_heads.json`, in the p85 snapshot report
`analysis/release_gate/p94_p85_snapshot/reports/tasks/p85.md`, and in the
board itself (`board/tasks.json` + `refs/heads/done/<task>`).

## 3. Final gate p85: verdict, components and 15 blockers

`p85` was delivered on branch `agent-2/p85` @
`f32138b4f01e1ce838db38ff289ba395c95d1103`; the verdict was generated
2026-12-30T15:41:38Z on clean candidate tree
`df88f5dd0d5d06f03e421d0278679261cf76d727` (`tree.dirty=false`) with evidence
`analysis/release_gate/final/` (37 files: 35 evidence files + `components.json`
+ `evidence_manifest.json`). `final_verdict.json` is 25,856 B, SHA-256
`8f615b4d954b8572a38238a3cb31b0a78f858a719c87f6108adf2dfae65de304`;
`components.json` is 26,192 B, SHA-256
`274edaa3a974108b4792cd674be97f60e43a30e5d452bde04a0be6e1f831f937`;
`evidence_manifest.json` is 5,933 B, SHA-256
`e50cc314f8ab7fc77c87b93b3ae5e8d9602b52469dd997871edddbfaa9784fb2`; 36
manifest files / 35 component evidence files total 1,080,011 B, all verified.
The p85 signoff anchor `docs/ps4/release_signoff.md` at p85 was 16,466 B,
SHA-256 `636bcce186ca60465957b5d26ac7b2044d6bbf090ec7e0251bb3a199c23ced3b`
(preserved byte-for-byte in `analysis/release_gate/p94_p85_snapshot/`; the
canonical p94 doc is refreshed below and no longer matches that p85 anchor).

**Verdict:** `BLOCKED`, exit 2, `release_ready=false`,
`host_checks_passed=false`, 15 blockers, 12 console gates PENDING.

| Component | Status | Notes |
| --- | --- | --- |
| `evidence_integrity` | PASS | 36/36 manifest files verified, 35 component evidence files, 1,080,011 B |
| `host_build_tests` | PASS | Clean host Release build (g++ 14.2.0, CMake 3.31.6, Ninja 1.13.2); CTest 144/144 PASSED |
| `device_evaluator_machinery` | PASS | Device evaluator/manifest/release-gate selftests (116/116 etc.) verified host-side |
| `signoff_truth` | PASS | `release_truth_gate.py`: exit 3 PENDING, 12/12 gates PENDING, truth_errors=0 |
| `release_pipeline` | PASS | p84 planner + p66 packaging/release-split tooling merged; fixture-mode preflight pass |
| `p29_device_markers` | PASS | p29 merged in candidate tree (device markers, entry/ports wiring); emitter contract 12/12; console PENDING |
| `p31_hardware_attempt` | PASS | p31 branch files verified truthful: console unreachable, 12/12 gates PENDING |
| `p34_performance` | PASS | p34 merged (78/78 files identical); 47/47 tests OK; console metrics PENDING |
| `release_artifacts` | **BLOCKED** | 109/109 live release assets verified, but PKG v2.0 embeds p21 ELF `796913c1...` without p29 markers/p28 runtime -> v2.1 repack required; 0/12 console gates PASS |
| `parity_original` | **BLOCKED** | 0 original golden traces / 0 real original-vs-port screenshot pairs; p14 tool not merged; only synthetic fixtures pass |
| `no_placeholder` | **FAIL** | Strict wave-5 scan: 44 blockers + 41 warnings = 85 findings, 10/10 rules, 213 files |
| `p28_runtime` | **BLOCKED** | `agent-13/p28` @ `20ad5406c6` WIP without report; no RuntimeEngine runtime wired in entry; 2/10 source symbols |
| `p30_release` | **BLOCKED** | v2.1 repack with final p29+p28 runtime required; branch unmerged into `main` |
| `docs_claims` | **BLOCKED** | 0/12 console gates PASS; stale wave-4 docs on `main` at p85; wave-5 gap reconciliation 15 subsystems / 66 items / 8 top blockers; parity/no-placeholder unmet |

### 3.1 The 15 p85 blockers (independent audit, all `OPEN_BLOCKED`)

Independent verification on the reconciled p94 tree (agent-25 audit, frozen p85
evidence + snapshot overlay; see
`analysis/release_gate/p94_p85_blocker_audit.json`, 95,608 B, SHA-256
`f3b4a3286c36565d03a410e2b809d06eb3f403d22a7f8907b5877f5b636af604`):

- **Result:** `PASS_15_OF_15_OPEN_BLOCKED_AT_P85` - 15/15 blockers remain
  `OPEN_BLOCKED` at p85, 0 closed; by component: release_artifacts 2,
  parity_original 2, no_placeholder 1, p28_runtime 4, p30_release 2,
  docs_claims 4.
- **Evidence:** 36/36 manifest files, 1,080,011 B verified; 4/4 anchors match
  (`final_verdict.json`, `components.json`, `evidence_manifest.json`, p85
  `release_signoff.md`); 44/44 required checks pass; 19/19 p85 tree-context
  observations match via the frozen snapshot overlay; exit 0.
- **Critical distinction:** `PASS_15_OF_15_OPEN_BLOCKED_AT_P85` means the audit
  tool verified the p85 evidence and that all 15 blockers are still open. It is
  **not** a release pass.

| ID | Component | Closure at p85 | Blocker | Evidence files (sha256 prefix) |
| --- | --- | --- | --- | --- |
| P85-B01 | release_artifacts | OPEN_BLOCKED | Published PKG v2 embeds p21 GNM-ON ELF `796913c1...` (4,212,768 B) with zero p29 device-marker emitters and no p28 runtime: v2.1 repack required | `live_release_verification_agent51.json` (`46d79674...`), `branch_heads.json` (`51098140...`), `p30_reference_verify.json` (`92a31af5...`), `bundle_release_verification_agent56.json` (`362529ea...`) |
| P85-B02 | release_artifacts | OPEN_BLOCKED | 0/12 console hardware sign-off gates PASS (all PENDING; no PS4 console run) | `truth_gate.json` (`ea8ec944...`), `signoff_12gate_truth_agent58.json` (`00dfc2fe...`) |
| P85-B03 | parity_original | OPEN_BLOCKED | 0 original golden traces / 0 real original-vs-port screenshot pairs; only synthetic fixtures pass | `parity_placeholder_evidence.json` (`026cd13a...`) |
| P85-B04 | parity_original | OPEN_BLOCKED | p14 parity tool not merged into candidate tree; original game cache not present on p85 host | `parity_placeholder_evidence.json` (`026cd13a...`), `branch_heads.json` (`51098140...`) |
| P85-B05 | no_placeholder | OPEN_BLOCKED | 44 blocker + 41 warning wave-5 placeholder/stub findings remain (85 total, 10/10 rules) | `wave5_no_placeholders.json` (`0e281750...`), `wave5_no_placeholders.txt` (`2cac6caa...`) |
| P85-B06 | p28_runtime | OPEN_BLOCKED | `agent-13/p28` @ `20ad5406c6` is WIP with no `reports/tasks/p28.md` | `p28_runtime_audit.json` (`36b3900a...`), `branch_heads.json` (`51098140...`) |
| P85-B07 | p28_runtime | OPEN_BLOCKED | `ps4_entry.cpp` on owner branch does not wire RuntimeEngine / real-flow host driver; entry audit 2/10 source | `p28_runtime_audit.json` (`36b3900a...`) |
| P85-B08 | p28_runtime | OPEN_BLOCKED | p28 recovered runtime modules (`RuntimeStateTelemetry`, `bcs_runtime`, `scene3d`, `bcs_save`) are on owner branch only and absent from p85 tree | `p28_runtime_audit.json` (`36b3900a...`) |
| P85-B09 | p28_runtime | OPEN_BLOCKED | No `runtime_engine.*` or `docs/ps4/runtime_entry_v2.md` on owner branch; agent-9 host test only on `agent-9/help-p28` | `p28_runtime_audit.json` (`36b3900a...`), `branch_heads.json` (`51098140...`) |
| P85-B10 | p30_release | OPEN_BLOCKED | v2.1 repack with final p29+p28 runtime required (published PKG embeds p21 ELF `796913c1...`) | `live_release_verification_agent51.json` (`46d79674...`), `p28_runtime_audit.json` (`36b3900a...`), `p30_reference_verify.json` (`92a31af5...`) |
| P85-B11 | p30_release | OPEN_BLOCKED | `agent-4/p30` @ `75e5882` unmerged into `main` | `branch_heads.json` (`51098140...`), `release_gaps_wave5_agent11.json` (`36cf8186...`), `release_gaps_wave5_evidence_agent11.json` (`25c2367e...`) |
| P85-B12 | docs_claims | OPEN_BLOCKED | 0/12 console gates PASS; 12 PENDING with no PS4 hardware evidence | `truth_gate.json` (`ea8ec944...`), `signoff_12gate_truth_agent58.json` (`00dfc2fe...`) |
| P85-B13 | docs_claims | OPEN_BLOCKED | Canonical docs/register reconciliation was branch-local; `origin/main` at p85 retained stale wave-4 claims | `doc_audit_agent8.json` (`d7e95b18...`), `release_gaps_wave5_agent11.json` (`36cf8186...`), `release_gaps_wave5_evidence_agent11.json` (`25c2367e...`), `docs_claims_agent11.json` (`33982a0c...`), `branch_heads.json` (`51098140...`) |
| P85-B14 | docs_claims | OPEN_BLOCKED | 66-item dispositions: 37 partially addressed, 7 still open, 9 resolved on branch only, 6 hardware pending, 7 verified documented limitation | `release_gaps_wave5_agent11.json` (`36cf8186...`), `docs_claims_agent11.json` (`33982a0c...`) |
| P85-B15 | docs_claims | OPEN_BLOCKED | Wave-5 parity vs original and no-placeholder criteria unmet | `parity_placeholder_evidence.json` (`026cd13a...`), `wave5_no_placeholders.json` (`0e281750...`), `wave5_no_placeholders.txt` (`2cac6caa...`) |

Full per-blocker evidence hashes, bytes and the anchor manifest are in
`analysis/release_gate/p94_p85_blocker_audit.json` and the p94 report
(`reports/tasks/p94.md`). Closing a blocker requires fresh candidate evidence
from the owning task (p28/p91/p92/p93 for runtime + v2.1 repack, p86-p90 for
parity/no-placeholder, p95 for the final gate rerun, and a physical PS4 run for
the 12 hardware gates). Documentation reconciliation by itself does not close
P85-B13/B14; it records the truthful current state for the p95 rerun.

## 4. Releases and artifacts

Full per-asset tables, exact hashes, verification evidence and reproduction
commands are in [RELEASE_NOTES.md](RELEASE_NOTES.md). Summary at snapshot:

| Release tag | Published (UTC) | Assets | Total asset bytes | Status / meaning |
| --- | --- | ---: | ---: | --- |
| `originals` | 2026-12-29T09:35:22Z | 1 | 1,195,412,703 | Original UE5 core input archive (`original-ue5-core.zip`, SHA-256 `221beba263d4e536aeb30370ffc223acfed48029625b41662aa327bf555700f7`); not a port binary |
| `bundle-uniform720-v1` | 2026-12-29T22:31:25Z | 102 | 2,544,510,426 | Historical wave-4 converted bundle: 10 dgpack packs + 85 loose movies + 7 metadata files; precursor of v2, not final port |
| `ps4-fake-pkg-v1.0` | 2026-12-29T22:36:33Z | 5 | 2,554,215,341 | Historical wave-4 unsigned fake PKG packaging the clean-room prototype service shell; joined PKG 2,554,134,528 B; never hardware-validated |
| `agent-state` | 2026-12-29T10:18:58Z | 617 | 9,715,397,804 | Internal fleet checkpoints, not a game release |
| **`bundle-uniform720-v2`** | **2026-12-30T14:44:14Z** | **102** | **2,564,463,802** | **Wave-5 v2.0 prerelease** (id 504069780): 10 packs + 85 loose movies + 7 metadata; independently verified 102/102 assets, 24/24 checks PASS |
| **`ps4-fake-pkg-v2.0`** | **2026-12-30T14:24:03Z** | **7** | **2,574,936,406** | **Wave-5 v2.0 prerelease** (id 504042956): 2 split parts + 5 metadata; independently verified 7/7 assets, `pkg_validate` 28/0, `pkg_extract` 106/106; **embeds p21 ELF `796913c1...` -> v2.1 repack pending** |

`bundle-uniform720-v2` key facts: build id `game-bundle-v2`; **2,681 entries**
(2,596 packed + 85 loose), 10 packs; payload 2,563,189,791 B (packs
2,444,803,422 B + loose 118,386,369 B), budget 2,684,354,560 B, headroom
121,164,769 B; `manifest.json` 1,131,680 B SHA-256
`e74af7a2dbd5a71e31aa850bffa21bca8d87d45befd6f89010824fddc0754953`;
`bundle_lock.json` 21,630 B SHA-256
`f5ca5af289f41f8de6fe01d42ed9aab4cc57afa0f137ca62e98798b58aaf6e43`;
`SHA256SUMS` 8,165 B SHA-256
`294a0307752bc906f81f00baae9dc53af5aa7ec97d5867aa44f56832cffcc9c8`;
`sha256_index.json` 15,061 B SHA-256
`aa97b981106b203aed1f30e4fca42e9a9d2f28d864cab768aa591726f31b40e6`;
reference anchor `11333767...`; agent-56 re-downloaded all 102 assets and
verified 24/24 checks.

`ps4-fake-pkg-v2.0` key facts: joined PKG 2,574,843,904 B, SHA-256
`9fa31ab52e22639e3ba320b28d2e3f486b3faf64b1975ae69367c6b661994866`
(parts `part-aa` 1,992,294,400 B SHA-256
`56a2f7d0763aee9d23638ea67e7a0f578b08d30b49daef9b38709e74d1685a74`,
`part-ab` 582,549,504 B SHA-256
`350c8e502de3b97ac7fa7afdcfa03963dc60fd993e03d5a49d05733a715f1aa7`);
magic `7f434e54`; `PkgTool` v0.5.4 validate 28 OK / 0 FAIL; extract 106/106
matched; packaged eboot 3,142,016 B SHA-256 `b4efa12f...`; embedded runtime
ELF `796913c1cd43c978765925d1bd8e4a6f176817a3401493d58fce56aed5aca92c`
(4,212,768 B, p21 GNM-ON, no p29 markers / no p28 runtime). A **v2.1 repack**
with the final p29+p28(+GNM) runtime ELF and 5 `.sb` shaders is required before
the release can claim the final runtime (`p93`, then p92 ELF).

Live verification (agent-51, `analysis/release_gate/final/live_release_verification_agent51.json`,
generated 2026-12-30T15:12:17Z): **109/109 live assets** (102 bundle + 7 PKG;
5,139,400,208 B) re-downloaded and matched GitHub size+SHA-256 digests; 88/88
checks; exit 3 = `ARTIFACTS_VERIFIED_FINAL_RUNTIME_REPACK_PENDING`. This is
artifact verification, not hardware validation and not a release pass.

## 5. Hardware sign-off

[`docs/ps4/release_signoff.md`](ps4/release_signoff.md) has 12 numbered gates
and **all 12 are PENDING** at this snapshot (`0 PASS`, `0 FAIL`, `12 PENDING`).
No PS4 console or GoldHEN session is available. `p31` (done) is a **blocked
attempt**: 8,186 hosts x 4 ports = 32,744 connect attempts, 0 open endpoints,
attempt run `evaluate` exit 3 / `overall=pending` (0 pass / 0 fail / 10
pending), `signoff --strict` exit 3 / `PENDING`; report totals 0 PASS / 12
PENDING / 0 FAIL. Emulator attempts (fpPS4 hangs/aborts, shadPS4 swapchain
`ErrorMemoryMapFailed` on lavapipe) and synthetic marker fixtures are
explicitly **not** hardware evidence. Never mark a gate PASS from
host/offline/emulator runs.

## 6. Verification performed for this reconciliation (p94)

All commands below were run on agent-35 in `C:\dgps4-a35\repo` (Windows,
Python 3.12.x, branch `agent-35/p94`). Full output excerpts are in
`reports/tasks/p94.md`.

| Command | Observed result |
| --- | --- |
| `python -X utf8 tools\ci\check_release_gaps.py` | `Summary: 6 passed, 0 failed (subsystems=15, gates=12, placeholders_unknowns=66, artifacts=15, blockers=8, docs_links_checked=..., report_bytes=12889)`; `RESULT: PASS` (historical q08 register/signoff consistency only) |
| `python -X utf8 tools\ps4\release_gate\audit_p85_blockers_agent25.py --p85-snapshot-root analysis/release_gate/p94_p85_snapshot --require-p85-tree --quiet` | `PASS_15_OF_15_OPEN_BLOCKED_AT_P85 blockers=15 open_blocked=15 closed=0 evidence=36/36 checks=44/44 exit=0` |
| `python -X utf8 tools\ps4\release_gate\test_audit_p85_blockers_agent25.py` | 17/17 tests OK (positive fixture + reconciled-tree snapshot tests + negative tamper tests) |
| `python -X utf8 tools\ps4\release_gate\doc_claim_audit_agent8.py --out analysis\release_gate\p94_doc_audit_agent8.json` | verdict `BLOCKED_NOT_RELEASE_READY`; stale claims 0 (0 high / 0 medium / 0 low; archived q08 hits ignored 2); 64-hex occurrences 67 (matched_repo 18, historical_artifact 1, external_or_drift 48, unresolved 0); links checked 405 / missing 0; signoff rows 12 all PENDING; device_testing rows 10 all PENDING; register artifacts 15/15; checks: `wave5_deliverables_merged_on_tree=FAIL` expected on this docs/evidence branch (root `RELEASE_NOTES.md` not created and wave-5 work is unmerged), all other checks PASS |
| `python -X utf8 tools\ps4\release_gate\test_doc_claim_audit_agent8.py` | 15 tests OK |
| `python -X utf8 tools\ci\audit_repo.py --skip-history --json` | `passed=true`, 0 tree violations, 0 history violations (after Taming schema/scope support; was 36 violations on base tree) |
| `python -X utf8 -m unittest tools.ci.test_audit_repo` | 22 tests OK |
| `python -X utf8 tools\ci\validate_repo.py --quick` | `Summary: 22 passed, 0 failed, 13 skipped (35 checks, 221.8s)`; `RESULT: PASS`; repo-hygiene-audit 0 violations on 1,603 files / 129,833,223 B (Taming scope fix included); Python 3.12.10 |
| `git diff --check` + `python -m json.tool` on new JSON evidence | clean |

These checks validate the documentation/register consistency, the frozen p85
evidence audit and repository hygiene only. They **do not** validate wave-5
runtime code (not merged), a v2.1 PKG (not built), GNM PS4 rendering, or any
hardware gate.

## 7. Exact blockers and next steps for final completion

| Blocker | Owner task at snapshot | Evidence / next action |
| --- | --- | --- |
| No final runtime integrated (`p28_runtime` blockers B06-B09) | `p28` (a13, 25%, branch @ `20ad5406c6`, no report), `p91` (a23), `p92` (a48) | Finish RuntimeEngine core, wire PS4 entry, deliver `runtime_entry_v2.md`, build GNM-ON ELF with strict entry audit; merge into integration tree. |
| Published PKG embeds p21 ELF; v2.1 repack pending (B01, B10, B11) | `p93` (a51, 15%), `p92` | Build final ELF from p28+p91+p29 runtime, repack full-mode PKG v2.1 with 5 `.sb` shaders, verify/extract/split/join and publish; then `p95` reruns the final gate. |
| Strict no-placeholder gate FAIL (B05, 85 findings) | `p90` (a12, 8%) with p88/p89 slices | Fix 44 blocker + 41 warning findings or document justified exclusions; rerun `check_wave5_no_placeholders.py --strict`. |
| Original-vs-port parity not demonstrated (B03, B04, B15) | `p89` (a34, 25%), `p88` (a33), `p20` (a44, 25%) | Ingest real original captures/goldens into p14, produce original-vs-port screenshot pairs and trace parity; current port-vs-original diffs 0/6 pass. |
| Host flow/search/scoring/Fam still in progress | `p16` (a60, 90%), `p86` (a5), `p87` (a50) | Finish recovered logic conformance and merge into the host/integration tree. |
| No PS4 hardware validation (B02, B12) | `p31` (blocked attempt done) + operator console | Connect a jailbroken GoldHEN PS4, install final PKG, execute the 12-gate runbook, archive evidence, update signoff truthfully. Until then all 12 gates stay PENDING. |
| Docs/claims blockers (B13, B14) | `p94` (this task), `p95` (a2) | p94 reconciles docs to current evidence; p95 reruns the final gate on the integrated candidate and refreshes signoff. Stale wave-4 docs remain on `main` until integration merge. |
| Historical q08 register is wave-4 only | p32/p94 | `docs/RELEASE_GAPS.md` is archived provenance; wave-5 placeholder status is the p85 gate (85 findings) + p77 baseline (716 findings on branch), not the q08 66-item register. |
| Taming workstream schema/scope | p94 tooling fix | `tools/ci/audit_repo.py` now accepts `tamNN` IDs, `taming` area, `reports/taming/tamNN.md` report paths and exempts sanctioned Taming docs/board entries from Drunken Goddess mobile-port reference scanning; full `board/tasks.json` was not edited by p94. |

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
  2,543,275,823 B payload). Wave-5 `bundle-uniform720-v2` is published as a
  prerelease (2,681 entries / 2,563,189,791 B payload) and verified; it does
  not yet ship the final v2.1 PKG runtime. V2.1 handoff and commands are in
  [RELEASE_NOTES.md](RELEASE_NOTES.md).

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

On `main` (wave 1-4 modules) the root build covers **141 CTest cases**
(recorded by p33 on 2026-12-30). The p85 candidate tree (including p29 device
tests and p34 perf/parity tests) reported **144/144** CTest PASSED in its
evidence (`analysis/release_gate/final/host_build_tests.json`). Standalone
module test entry points remain:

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

### 8.5 Wave-5 branch-only verification pointers (not merged on `main`)

Checkout or merge the named branch first; these commands/paths are not on
`main` at snapshot.

| Task | Branch | Representative command / evidence |
| --- | --- | --- |
| p21 | `agent-4/p21` | `bash scripts/ps4/ci/build-ps4-gnm.sh`; 5 `.sb`, 3 sample ELFs/PKGs, runtime ELF GNM ON; `hardware_run=pending` |
| p29 | `agent-18/p29` | Device markers/telemetry wired into PS4 ELF; emitter contract 12/12; console PENDING |
| p30 | `agent-4/p30` | Bundle v2 + PKG v2.0 built/published; v2.1 repack pending (embedded p21 ELF) |
| p66 | `agent-31/p66` | `python tests\ps4\test_release_split.py` (17/17); `python tests\ps4\test_bundle_reference.py` (15/15) |
| p67 | `agent-56/p67` | GNM shader bank 37 `.sb`, manifest SHA-256 `3a1a8564...`; console PENDING |
| p68 | `agent-57/p68` | `python scripts\ps4\device\selftest.py` 90/90; `harness_selftest.py` 31/31; emulator probe 16/16; no hardware pass |
| p76 | `agent-60/p76` | `python tools\rev\validate_evidence.py check` |
| p77 | `agent-9/p77` | `python tools\qa\placeholder_scan.py --gate --strict-stale --baseline analysis\placeholder_scan.json` (passes against 716-finding baseline, 0 new/stale) |
| p78 | `agent-53/p78` | `python tools\ci\wave5_gates.py run --root .` (branch: 5 PASS + 1 SKIP; merged worktree: 6/6 PASS) |
| p82 | `agent-32/p82` | `python scripts\ps4\device\device_markers.py validate-spec` (16/16); `marker_selftest.py` 118/118; all 12 gates PENDING |
| p84 | `agent-46/p84` | `python tools\assets\bundle_v2_plan.py --check`; projection realized by p30 bundle v2 |
| p85 | `agent-2/p85` | `python tools\ps4\release_gate\release_gate.py --root . --evidence-dir analysis/release_gate/final --tree-label "agent-2/p85 final candidate"` -> BLOCKED exit 2, 15 blockers |

## 9. Historical wave 1-4 status and superseded docs

- Waves 1-4 completed all 141 board tasks historically and delivered the
  prototype modules, converted v1 bundle and v1 fake PKG. A board-done status
  and a passing host module suite are **not** a faithful PS4 port.
- The historical q08 audit ([docs/RELEASE_GAPS.md](RELEASE_GAPS.md),
  [`analysis/release_gaps.json`](../analysis/release_gaps.json), 2026-12-29 at
  `c8edad6d...`) is retained inside an explicit historical archive region: 15
  subsystems, 66 placeholder/unknown records, 12 PENDING hardware gates, 0
  PS4-ready subsystems. It describes the clean-room prototype on `main`, not
  the wave-5 branches. Keep `python tools\ci\check_release_gaps.py` passing for
  provenance/validator integrity.
- Historical wave 1-4 design docs remain on `main` with dated/scope banners
  pointing to this status and the wave-5 plan. They are evidence/design history,
  not current release claims.
