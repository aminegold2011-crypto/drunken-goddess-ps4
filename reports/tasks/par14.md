# par14 — Original-vs-port parity: full-game conformance sweep & mismatch closure

Owner: **agent-21** (branch `agent-21/par14`, base `origin/main` @ `b2ebf335ecd81101451d895c05157fc30f6a312b`).
Report-only parity audit: no production source or asset was modified by this branch.
Evidence bundle: `reports/evidence/par14/agent-21/` (24 files, `_manifest.json` hashes).
Helper report on row P14-C: `reports/helpers/par14-agent-5.md` (branch `agent-5/help-par14` @ `05308a40`, 19,689 B).

## Summary

**Overall par14 verdict: BLOCKED / NOT RELEASE_READY (NO-GO).** The port is **not yet proven
faithful end-to-end**. Host-scoped original-derived data, media, vectors and the canonical
package's boot chain reproduce well, but the PS4 runtime path is mock/disconnected/legacy-clean-room
in key subsystems, recovered logic has open mismatches, the committed release evidence and p20
golden are stale, and there is **no PS4 console evidence (0/12 release_signoff gates PASS,
12 PENDING)**.

Pinned inputs (all work below is against these exact pins):

| Item | Pin |
|---|---|
| Candidate source | `origin/agent-2/p95` @ `a520f1f10b4615923f5560f90e2937974afea171` (includes `agent-51/p93` @ `d8d0a25f` via merge `ee2d4d54`; clean worktree `work/par14/cand`) |
| Other refs | `origin/main` `b2ebf335`; `origin/agent-51/p93` `d8d0a25f634d0058f6997891dc3a73ffde1f6945`; tag `ps4-fake-pkg-v2.1` `35e15dee`; declared ELF source `5ad3c14a` (tag and 5ad3c14a unrelated, neither ancestor) |
| Canonical PKG | `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg` 2,784,952,320 B sha256 `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`; eboot 6,904,240 B `38ff5b9e...`; uroot 422 files / 2,762,823,233 B |
| Interim crash PKG | `TEST-INCOMPLETE-NOT-RELEASE-interim-6c411665.pkg` 2,783,248,384 B sha256 `6c41166548b9588d84bfcf3a9a592ccc409105c2f79b61a75a0a0b7dec343191`; eboot 6,372,928 B `7922a2a2d695...`; uroot 419 files / 2,761,293,162 B |
| Original source of truth | `C:\dgps4-cache\original` shipping exe 151,393,064 B sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`; pak 592,471,391 B `5ce71aed...`; ucas 390,163,568 B `03a5b87e...`; utoc 849,459 B `6a4290fe...`; global.ucas 3,485,872 B `40c9c3bb...`; global.utoc 842 B `df13f8e8...` |
| Host build | MinGW g++ 14.2.0 / CMake 3.31.6 / Ninja 1.13.2, Release, `DG_BUILD_TESTS=ON`, `DG_RENDER_PS4_GNM=ON`, `DG_UI_WITH_D04_RENDERER=ON`, `DG_VIDEO_ENABLE_FFMPEG=ON`, `DG_VIDEO_ENABLE_OPENH264=OFF`; build rc=0, ctest **198/198 passed** (37.45 s) |

Row verdicts:

| Row | Host / evidence verdict | Console verdict |
|---|---|---|
| P14-A Consolidated mismatch ledger | **PASS (ledger delivered)** — 52 reports (8 owner + 44 helper) from the refreshed origin snapshot, 35 deduped entries (11 BLOCKER, 19 HIGH, 3 MEDIUM, 1 GAP, 1 INFO); explicit coverage gap for owner reports not yet on origin (par03/par05/par09/par12/par13) | n/a |
| P14-B End-to-end scenario | **MISMATCH** — host build/ctest and fresh traces valid + deterministic; committed p20 trace/golden stale (`check-golden` FAIL 6 errors, audit 19/20 FAIL); original-vs-port state/visual comparison **BLOCKED / ORIGINAL_PARITY_GAP** (p89 0/6, 0 port screenshots vs 66 original) | BLOCKED |
| P14-C Crash/final readiness | **PASS host artifact/crash-chain reproduction** (canonical reaches title; interim fails `AssetMissing: Boot.umap` tick 1; all 3 pins required and reproduced) + **MISMATCH** stale release evidence/metadata + **BLOCKED** final readiness (fresh release gate rc=2, 19 blockers) | BLOCKED (0/12 gates) |
| P14-D Independent spot re-check | **PASS** for movies 85/85, cross-review 14 PASS/2 WARN/0 FAIL, 7/7 shaders + 3/3 boot pins, original hashes, `verify_boot_evidence` 366 checks; **MISMATCH found**: `placeholder_scan.py --gate` FAIL (32 NEW/61 STALE against stale baseline) and committed `parity_gate_agent4.json` FAIL is a wrong-binary artifact (fresh run PASS rc=0) | BLOCKED |
| P14-E Faithful/truthful verdict | **BLOCKED / NOT RELEASE_READY (NO-GO)** — go/no-go gaps listed below | BLOCKED |

Coverage note: helper `agent-5` delivered P14-C (real evidence, reproduced independently by owner;
a5-only items labelled). Helpers `agent-59` and `agent-31` only left auto-offer FLEET notes (no
branch, no report); the owner covered P14-D independently. Owner reports present at snapshot:
par01 `e2465b36`, par02 `e87c3c8a`, par04 `341db385`, par06 `0b842de0`, par07 `d86b33a4`,
par08 `c7af6d67`, par10 `2a4f717e`, par11 `70384cbe`; `done/par` refs: par01, par02, par04, par06,
par07, par08, par11.

## Findings

### P14-A — Consolidated mismatch ledger (deduped, classified, with open blockers)

Collector: refreshed `origin` refs at 2027-01-01T03:25Z; extracted the latest report per path from
all `agent-*/par*`, `agent-*/help-par*`, `done/par*` branches into `work/par14/reports_extract3/`
(52 unique report files: 8 owner + 44 helper) and hashed them in
`reports/evidence/par14/agent-21/p14a_reports_manifest.json` (sha256 `933a50ba...`).
Full machine-readable ledger: `p14a_ledger.json` (sha256 `3a48addd...`, 21,647 B);
table also in `p14a_ledger_table.md` (sha256 `ef82f804...`). Counts:
BLOCKER 11, HIGH 19, MEDIUM 3, GAP 1, INFO 1.

| ID | Severity | Area | Finding (deduped) | Status / fix | Sources |
|---|---|---|---|---|---|
| L01 | BLOCKER | console/release | No PS4 console verification (0/12 gates PASS) | BLOCKED | par13 a17 0512cc76; par13 a35 53576168; par14 P14-C fresh release_gate_fresh.json |
| L02 | BLOCKER | video/ps4-runtime | Canonical ELF has no working video decode backend: 4 return-false/null-writer stubs at VAs 0x4b8df0/0x4b8e00/0x4b8e10/0x4b8e20, 5 disabled-backend strings, `DG_VIDEO_ENABLE_OPENH264=OFF`, "PS4 decode hook factory returned null"; movies unwired | OPEN — fix05 (claimed a44) | par02 a31 e87c3c8a P02-A; par02 a33 e351d120; par01 a3 e2465b36 P01-B; par08 a26 c7af6d67 P08-D; par14 P14-C token scan |
| L03 | BLOCKER | gameplay/ps4-runtime | PS4 default gameplay path uses 89 mock/memory symbols (Memory*Service 68, SyntheticBootMediaPlayer 9, MemoryScriptRunner 6, MockConditionProvider 4, build_synthetic_screen 2) + 46 unresolved mechanics (bar 16, scoring 9, search 21) | OPEN — fix06 (claimed a28) | par02 a31 P02-A; par02 a33 e351d120 |
| L04 | BLOCKER | audio/ps4-runtime | PS4 production app audio disconnected: MemoryCueAssetProvider never populated, takeEvents drained into `(void)`, dg_ps4_app does not link dg_audio_service, Ps4AudioRuntime gets no voices/samples; no production AV grain feed | OPEN | par10 a53 2a4f717e P10-C/D |
| L05 | BLOCKER | save/ps4-runtime | PS4 target uses legacy clean-room DGRS save schema (not recovered BCS/GVAS/INI); legacy DrunkenGoddessReflux/*.sav scan not wired; strict policy rejects GVAS FileVersion>3 tolerated by original | OPEN — fix06 partial + follow-up | par07 a34 d86b33a4 P07-A/B/D; par07 a24 a1654f42; par07 a37 d489fd28 |
| L06 | BLOCKER | build/ps4-linkage | Host-only exe-backed modules excluded from PS4 link closure (34/62 CMake targets; scoring_ui 39 exe-VA cites, boot_harness 10; settings_ui/pause absent); GNM capture/MSAA limitation strings in ELF | OPEN — no dedicated fixNN | par02 a31 P02-A; par02 a33 e351d120 |
| L07 | BLOCKER | progression/gameplay | Level advance / rule-change cost / price_scale wiring gaps: `ctx.game_level_index` writes=0 (levels 2–5 unreachable), T13 never charges PayFamRuleChangeCost, price_scale stays 1.0; p95 cross-review 2 WARN | OPEN | par07 a34 P07-E; par04 a27 341db385 M3; par14 crossreview |
| L08 | BLOCKER | boot/startup | Startup-to-first-frame mismatch: original Language Select -> Legal Notice (ENTER) -> Alliance Arts splash -> logo video (Skip) -> Title; port synchronous headless auto-advance/auto-confirm 41.37 s, no splash, metadata-only logo | OPEN — fix01 (claimed a14) | par01 a3 e2465b36 P01-E |
| L09 | BLOCKER | entry/runtime | Entry wiring defects: duplicate dgpack mount ~4.55 GiB, first presented frame = Title/sync boot, memory-only boot save, metadata-only logo, language hard-pin `en`, no crash handler, doc drifts, packaging allowlist gap | OPEN — fix02 (claimed a26) | par01 a3 P01-D |
| L10 | BLOCKER | parity-oracle | No original runtime capture oracle: 3 original goldens reference-only (gate=false; no per-tick EventScript/save digest/audio/video); p89 0/6 exact, 0/6 runtime, 0/6 semantic, 0 port screenshots vs 66 original; p20 trace is scripted composition | BLOCKED / ORIGINAL_PARITY_GAP | par06 a11 0b842de0 P06-A/B; par14 P14-B |
| L11 | BLOCKER | story/endings | Endings/credits runtime flow: PlayStaffRoll has 0 effect handler; staffRolls/tables never read by src/; ending trigger T29 unobserved | MISMATCH / BLOCKED | par08 a26 c7af6d67 P08-C |
| L12 | HIGH | scoring | P02-C scoring M1–M4 (XPMultiplier +inf saturation; ApplyLevelRow one-shot/broadcast/cached-alcohol; AddBattleXP order/0xa0; difficulty uint8 vs int) — 23/129 cases | OPEN — fix03 (claimed a37) | par02 a17 acd90eb5; par02 a31 P02-C |
| L13 | HIGH | eventscript-vm | P02-C EventScript VM 7 mismatches P02C-01..09 (cond_array, switch_case, Wait, Jump, Random, RunScript, CallFunction) | OPEN — fix04 (claimed a24) | par02 a35 5362beff; par02 a31 P02-C |
| L14 | HIGH | level-data/fam | P04-E M5 RandomFamSkillPairCostPercent default 70 (orig CDO `[level+0x14c]`, ctor 0x144de6880) vs port 100 (C1–C5) | OPEN — NO fixNN yet (posted #proposals) | par04 a27 341db385 P04-E M5 |
| L15 | HIGH | level-data/fam | P04-E M6 SelectFamSkillCombo random-pair selection/cost flow missing (0x144df35a0; 32-attempt loop; cost formula) | OPEN — NO fixNN yet (posted #proposals) | par04 a27 P04-E M6 |
| L16 | HIGH | level-data | P04-B M1 stale levels.json SHA pins (a5c8bc3e vs actual 51dc316c) break 3 generators + C++ test; 5 stale a1 pins; stale evidence/docs | OPEN — fix07 (claimed a55) | par04 a27 P04-A/B M1; par04 a56 d1f9b1be |
| L17 | HIGH | level-data | P04-B M4 WeightScaling enum wrong: exe None=0/FamAlcoholRatio=1/FamAlcoholHalfDouble=2; port omits Ratio -> HalfDouble=1, applies ratio 0.5 vs 2.0; test asserts wrong value | OPEN — fix07 (claimed a55) | par04 a56 d1f9b1be; par04 a27 P04-B M4 |
| L18 | HIGH | level-data/legacy | P04-A M2 legacy fam_skill_runtime.cpp 30/832 a57 divergences (no live callers) | OPEN | par04 a27 P04-A M2 |
| L19 | HIGH | parity/trace | Committed p20 trace/golden stale: 8b579471 732 rec / 99,102 B / GameData 5752 B 7a3a1ba2 / SoulAssignments 12 vs fresh 47417b66 733 rec / 99,258 B / GameData 4623 B 7d65aa32 / 3; check-golden 6 errors; audit 19/20 FAIL; agent47 77/79 | OPEN — fix08 (claim conflict a10 earlier / a52 per par06 #lobby 03:14Z) | par06 a11 P06-A; par07 a34 P07-C; par06 a12 6074c6f7; par07 a44 e269c72e; par14 P14-B |
| L20 | HIGH | assets/movies | Tracked `analysis/video/prepared_movies_manifest.json` is stale 165,744 B `1df0c144` on main/p95/p93/5ad3c14a/tag; canonical PKG ships uniform720 292,017 B `370f53cf` ×3; 19/85 movie outputs mismatch | OPEN — fix09 / fix11 | par01 a3 P01-C; par02 a31 P02-E; par08 a26 P08-D/E; par09 a30 336a36d2; par11 a46 70384cbe; par14 P14-C/D |
| L21 | HIGH | assets/bundle | Tracked `analysis/bundle/manifest.json` stale v1 `2e4720f6` vs shipped PKG `e74af7a2` (2,681 entries, 10 packs) | OPEN — fix11 | par11 a46 70384cbe P11-A; par11 a12 d5cd9759 |
| L22 | HIGH | release-provenance | Non-hermetic packaging: tag 35e15dee unrelated to declared source 5ad3c14a; source_commit not ancestor of p93 d8d0a25f; uncommitted packaging hotfix; clean packager rejects canonical staging prefixes + CLI flag; prebuilt ELF input; main b2ebf335 lacks RuntimeEngine | OPEN — fix11 (claimed a30 per earlier thread; verify board) | par02 a31 P02-B/E; par02 a23 def219a5; par11 a46 P11-C; par14 P14-C |
| L23 | HIGH | release-metadata | Metadata defects: package-report param.sfo 504 B f8b6ad25 vs actual PKG entry 9 1,076 B f2d9feb3 (owner re-extracted); build-info pkg_report_sha256 mislabel (c1d9a22a=PKG sha vs package-report acecfb6f); extra_file_count 321 vs list 313; reproduce.sh 313 rows/312 unique host paths; P13-A 49/50 | OPEN — fix11 / cleanup | par14 P14-C pkg_extractentry; par13 a33 e0a65128 P13-A; par14 a5 05308a40 (a5-only: build-info/reproduce.sh/GitHub assets) |
| L24 | HIGH | text/localization | P08-B gameplay/text.json System table language-key casing defect: 99 missing values (33 System keys × zh-Hans/zh-Hant/pt-BR), also inside canonical PKG gameplay/text entry; localization.json itself 0 mismatches | OPEN — no fixNN yet | par08 a26 P08-B |
| L25 | HIGH | story/cues | P08-D CS_Trick_PukeyKiss drops 4 medium-strength name-ref voice waves (94/95 cue sets exact) | OPEN — no fixNN yet | par08 a26 P08-D |
| L26 | HIGH | audio/metadata | P10-A audio metadata: 4 SE loop flags missing (also bundle meta.loop), 4 SE bus SC_Voice->SFX, 6 CS cue-ref scripts differ, 3 catalog + 64 manifest rounding diffs, stale pending/x02 strings | OPEN — no fixNN yet | par10 a53 2a4f717e P10-A; par11 a46 P11-E |
| L27 | HIGH | audio/runtime-trace | P10-C p20 audio trace emits only unconditional PlayBGM/PlaySE at dispatch ticks (no StopBGM/volume/fades/duck/voice/WaitMovieTime; dup bgm130 ×2; me004 2596+2601; bgm150_2 omitted) | OPEN — no fixNN yet | par10 a53 P10-C |
| L28 | HIGH | story/build | P08-A stale story schema hash in compile_story --check (source.command_schema_sha256 553d6405 vs current d53eb1ef, rc=1) | OPEN — no fixNN yet | par08 a26 P08-A |
| L29 | HIGH | boot/wiring | P01-A M3 launch switches, M4 save path/persistence, M5 viewport 1280x720 vs 1920x1080, M6 85 duplicated movies, M7 manifest resolution order, M8 sync boot, M9 language default unproven | OPEN — fix01/fix02/fix09 | par01 a3 P01-A; par01 helpers a5/a18/a32/a49 |
| L30 | HIGH | video/boot-logo | P01-B boot-logo video transcoded 720p vs original 1080p and undecodable on ELF | OPEN — fix05/fix09 | par01 a3 P01-B; par13 a33 P13-A |
| L31 | MEDIUM | qa/placeholder-gate | `placeholder_scan.py --gate --strict-stale` FAILS against stale baseline: baseline 1be35d7b 554 findings vs current 525 findings/661 files, 32 NEW, 61 STALE, 136 suppressed; all 32 NEW are comments/strings/scripts (GAME-RULEHOOK 17, PH-GENERIC-PLACEHOLDER 7, GAME-HYPOTHESIS 3, STUB-PS4-BUILD-GNM-OFF 2, STUB-RENDER-BACKEND 2, CLAIM-UNVERIFIED 1) | OPEN — stale/un-ratcheted baseline; needs fix/ratchet | par14 P14-D; par06 a11 P06-C advisory |
| L32 | MEDIUM | release-evidence | Committed p95 release evidence stale vs a520f1f1: final_verdict 8f615b4d (tree p85 df88f5dd, BLOCKED), components 4fda8ec0 (tree 4bf6eace; 4 PASS/4 FAIL/5 BLOCKED), truth_gate 91a4c1e9 (tree 4bf6eace dirty; signoff input 159693ab vs tip fa7b77aa; 0 pass/12 pending); p95.md lacks gate results; committed parity_gate_agent4 FAIL used wrong binary (dg_runtime_app_tests.exe) while fresh run with dg_runtime.exe PASS rc=0 | OPEN — stale evidence; refresh on final commit | par14 P14-C fresh release_gate_fresh.json; par13 a17 0512cc76; par13 a35 53576168 |
| L33 | MEDIUM | docs/claims | Stale docs/limitations: audio_cue_manifest pending 0/890; runtime_entry_v2.md lists /app0 assets/fonts/movies PENDING; P01-D doc drifts; truth gate WAVE5_NOT_ON_TREE / 66 open gaps on main | OPEN | par10 a53; par01 a3 P01-D; par14 P14-C release gate blockers |
| L34 | GAP | coverage | Owner reports absent at snapshot for par03, par05, par09, par12, par13 (par10 owner report not yet done). Helper-only delivered: par03 P03-A a1/a15 PASS host, P03-C a8 PASS host (P03-B/D/E uncovered); par09 P09-A a30 PASS+MISMATCH manifest (L20), P09-D a28 PASS (P09-B/C/E uncovered); par13 P13-A a33 PASS_WITH_CAVEATS, P13-D a17/a35 BLOCKED (P13-B/C/E uncovered). par05/par12: zero delivered reports/branches. Non-delivered helpers: par04 a45/a23, par06 a50/a39, par10 a15/a49 | COVERAGE GAP (not passed) | reports_extract3/_manifest.json; done refs |
| L35 | INFO | scoring/verification | P03-A/P03-C host PASS with BLOCKED console caveats: P03-A 0 mismatches / 486 expected outputs, 88/88 fingerprints, 78/414 recomputed 78/78; 12/30 p07 dossier partial/15 blockers; P03-C p86 3249452b merged in 2c594d42/a520f1f1, synthetic victory_coin_reward=100 hook removed, scoring hooks wired/invoked Win/GameOver/Ending | PASS (host) / BLOCKED console | par03 a1 233b6587; par03 a15 6f49b530; par03 a8 c0258a8a |

Unresolved blockers and evidence links: L01–L11 (BLOCKER) with sources above; the ledger JSON
(`reports/evidence/par14/agent-21/p14a_ledger.json`) carries the same entries with full
status/fix fields. Fix queue snapshot (`audit_doc.md` §4, `fix01`–`fix11`): fix01 a14 in_progress,
fix02 a26, fix03 a37, fix04 a24 in_progress, fix05 a44, fix06 a28 in_progress, fix07 a55,
fix08 a10 earlier / a52 per par06 #lobby (conflict to reconcile on board), fix09 a1, fix10 a30,
fix11 a5 (per earlier thread snapshot; verify board). None of fix01–fix11 is merged into
`origin/main` or `agent-2/p95` at snapshot (main `b2ebf335` is the queue commit; candidate tip
`a520f1f1` predates it).

### P14-B — End-to-end host/capture scenario vs original reference

Fresh host build of candidate `a520f1f1` (`cmake --build work\par14\build -j 4`, log
`work/par14/build.log` 95,666 B; `build_rc.txt` `BUILD_RC=0`; `ctest --output-on-failure -j 4`:
**198/198 passed**, 37.45 s, log `work/par14/ctest.log` 30,998 B, `ctest_rc.txt` `CTEST_RC=0`).
`dg_playthrough.exe` = 5,894,406 B sha256 `36bc471d713fe737a5de460ab638d803e7f6bf567d397b6dbd47e31663ddbb56`.

Playthrough runs (`work\par14\build\bin\dg_playthrough.exe --repo-root work\par14\cand --out
work\par14\p14b\<dir> --trace work\par14\p14b\<dir>\trace.jsonl [--seed N]`; logs
`run1.log`/`run2.log`/`def1.log`/`def2.log`/`seed2.log`):

| Run | Seed | bytes | sha256 | records |
|---|---|---|---|---|
| run1 / run2 | `--seed 1` | 99,251 | `bd53207cc5a9729739f3b76b3a1b3d694725dea9296640eaf8a9652c6787a543` (both identical) | 733 |
| def1 / def2 | default | 99,258 | `47417b66e81e5f3919dbf66a590bb8138d8ce5b51328ad385efa5e3506c40f58` (both identical) | 733 |
| seed2 | `--seed 2` | 99,248 | `90f3e15604c0ff90c22e6c62b8aaea5dacedb0c5cfa8bdb0541ec31cb8179f02` | 733 |

The earlier "nondeterminism" was seed dependence (5 `setup_drink_deck` pattern records differ
between default and seed 1), not flakiness: repeated runs per seed are byte-identical.

`p20_trace_tool.py` / `run_parity.py` / audits on the fresh default trace (`def1`):

- `python tools\parity\p20_trace_tool.py validate --trace work\par14\p14b\def1\trace.jsonl` → **PASS**
  rc=0 `sha256=47417b66... bytes=99258 records=733 source=port scenario=p20.full_playthrough`.
- `python tools\parity\p20_trace_tool.py determinism --trace ...\def1\trace.jsonl --trace ...\def2\trace.jsonl`
  → **PASS** rc=0 `runs=2 identical=true` (also run1/run2 PASS rc=0).
- `python tools\parity\p20_trace_tool.py validate --trace ...\seed2\trace.jsonl` → PASS rc=0.
- `python tools\parity\run_parity.py validate --trace ...\def1\trace.jsonl` → **VALID** rc=0
  records=733 screens incl. gameplay/video.
- `python tools\parity\p20_trace_tool.py check-golden --trace ...\def1\trace.jsonl --golden analysis\parity\p20_trace_golden.json`
  → **FAIL rc=1** (6 error classes: `trace_sha256` golden `8b579471...` vs actual `47417b66...`;
  `trace_bytes` 99,102 vs 99,258; `records` 732 vs 733; `record_counts` event 557 vs 558; `cues`;
  `save_load` digest/matches differ). Committed reference trace
  `analysis/parity/p20_full_playthrough.trace.jsonl` = 99,102 B sha256 `8b579471bca03c72d49cae8211b87d056533d2c3f9905e9387834e57d8e342d8`; golden
  `analysis/parity/p20_trace_golden.json` = 2,595 B sha256 `48d78693...`. Summary delta: body
  records 730→731, records 732→733, GameData 5,752 B `7a3a1ba2...` → 4,623 B `7d65aa32...`,
  session entries 559→560, session trace hash `f142f4ea...`→`be9a6e1a...`, only
  `SearchState.SoulAssignments` 12→3 (par07 a44 independent). **MISMATCH = stale committed
  reference; not regenerated by this report-only task.**
- `python tools\qa\p20_agent35_acceptance_audit.py --repo-root work\par14\cand --binary
  work\par14\build\bin\dg_playthrough.exe --out ...` → **FAIL rc=2**, 19/20 hard checks OK, only
  `deliverables.reference_trace_and_golden` fails (`8b579471` vs `47417b66`); 8 gaps incl.
  `eventscript_vm_not_linked`, `hand_authored_stage_transitions`, `save_format_not_recovered_gvas_ini`.
  par06/par07 reproduce agent47 77/79 (`session.entries 559 vs 560`).

Parity gate (`tools\parity\goldens\manifest.json` sha256
`accc66b57af0f76d2f32eeb885dea9c5d106abe2d64da3187efa5fee1f3f8400`):

- `python tools\parity\run_parity.py gate --manifest tools\parity\goldens\manifest.json
  --require-original --host-smoke --host-binary work\par14\build\bin\dg_runtime.exe --report
  work\par14\p14b\gate_report_hostsmoke.json` → **PASS rc=0**: 9 entries, 6 gate_passed
  (all 6 synthetic replayed, 0 mismatches), 0 failed, 3 loaded-only original
  (p02.full_flow 178, p49.boot_title 32, p49.late_flow 106), coverage_ok=true, original_loaded=3,
  host-smoke PASS ticks=24 records=41 sha256=`dd7b82db...` deterministic=true.
- Committed `analysis/release_gate/final/parity_gate_agent4.json` records `pass=false`,
  `host_smoke_ok=false` (`dg_runtime did not write the requested trace file`, `ticks=24`) because
  it ran `dg_runtime_app_tests.exe`; reproduced FAIL rc=1 with that wrong binary
  (`work\par14\p14b\gate_wrongbin.log`). This is a **wrong-binary evidence artifact**, not a gate
  regression.

Original comparison anchor (no PS4 console; reference-only originals):

- `python tools\parity_audit\p89_port_compare.py --host-binary work\par14\build\bin\dg_runtime.exe`
  → rc=0 verdict **`ORIGINAL_PARITY_GAP`**: exact diffs **0/6**, runtime-profile **0/6**,
  semantic matches **0/6**, port screenshots **0** vs **66 original**; port screens
  {boot, gameplay, title}; missing port screens {bar_round, cutscene, load, menu, pause, result,
  search, settings}; output `work\par14\p14b\p89_port_vs_original_now.json` sha256
  `e9e5e8071d876e123d9ea577dee06be27be406dad1d0e0ddd263566d5c970e57`.
- `python tools\gameplay\p95_agent1_original_crossreview.py --root .` → rc=0 PASS: 14 PASS /
  2 WARN / 0 FAIL (16); WARNs `code.level_advance_and_rule_change_cost_wiring` and
  `code.reroll_cost_rule_multiplier_layer` (output `work\par14\p14d_crossreview.json` sha256
  `11c9fa0b...`).
- Original goldens in `tools/parity/goldens/originals/` are `source=original`, `gate=false`,
  reference-only (no per-tick EventScript trace, no save digests, 0 audio/video records); they
  cannot serve as an equality oracle (par06, par10).

**P14-B verdict: MISMATCH** (host build/determinism/trace validity PASS; committed golden/trace
stale; original runtime/visual parity **BLOCKED / ORIGINAL_PARITY_GAP**; console **BLOCKED**).

### P14-C — Crash/final readiness check

User crash package (`6c411665`) and canonical successor (`c1d9a22a`) were both freshly downloaded
from gofile (Chrome CDP helper, `work\par14\pkg\`), sha256-verified, validated with
`PkgTool.exe pkg_validate` (both **28 OK / 0 FAIL**, logs `validate_canonical.log` /
`validate_interim.log`), listed (`pkg_listentries` 14 entries; entry 9 PARAM_SFO size 0x434=1,076 B,
entry 13 ICON0_PNG 0x954D=38,221 B) and extracted (`pkg_extract`: canonical 422 files /
2,762,823,233 B; interim 419 files / 2,761,293,162 B; `extract_canonical.log`/`extract_interim.log`).

Extraction diff canonical vs interim (owner): only in canonical = exactly the 3 boot pins —
`analysis/gameplay/blueprint_probe.json` (119,926 B `f65d1295...`), `analysis/gameplay/extracted/event_scripts/title.json`
(8,457 B `f393fbe3...`), `analysis/video/video_inventory.json` (491,557 B `a706f8b9...`); 4 changed
= 3× `prepared_movies_manifest.json` (292,017 B `370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f`
→ 165,744 B `1df0c144...`) and `eboot.bin` (6,904,240 B `38ff5b9e...` → 6,372,928 B `7922a2a2d695...`).

Boot slice, own MinGW build `work\par14\build\bin\dg_boot_slice_cli.exe --repo-root
work\par14\extract_canonical\uroot --output-dir work\par14\p14c\pos` (and interim dir):

| Case | rc | ok | ticks | trace_hash | result |
|---|---|---|---|---|---|
| canonical extract | 0 | true | 2482 | `f476557f2ade1144` | reached_title=true, assets 12/12, logo_played=true, save_writes=2, golden_entries=319 |
| interim extract | 1 | false | 1 | `8aa089cfd8f274bd` | AssetMissing: missing asset: Boot.umap, assets 0/12, golden_entries=244 |
| A_minus_all3 | 1 | false | 1 | `8aa089cfd8f274bd` | Boot.umap missing, 0/12, golden 244 |
| B_plus_blueprint | 1 | false | 1 | `7a16c07247bdba74` | CS_Title_NewGame missing, 0/12, golden 244 |
| C_plus_title | 1 | false | 48 | `219fca26d40c0374` | MediaPlaybackFailed logo `T_PRERENDER_OP_EN.mp4`: cannot open `analysis/video/video_inventory.json` at stage path (path-dependent), 12/12, golden 262 |
| D_plus_video_inventory | 0 | true | 2482 | `f476557f2ade1144` | reached_title=true, 12/12, golden 319 |
| E_only_title_and_video_no_blueprint | 1 | false | 1 | `8aa089cfd8f274bd` | Boot.umap missing, 0/12, golden 283 |

(`work\par14\p14c_negatives.txt`, script `run_boot_negatives.ps1`, hardlinked 422-file stages.)
Conclusion: the user crash root cause is reproduced host-side and closed by the 3 missing pins;
all 3 are required; canonical reaches title. Eboot token scan (own): canonical
`Program Files/Git`=0, `/app0/assets/shaders`=1, `WelsCreateDecoder`=0,
`DG_VIDEO_ENABLE_OPENH264=OFF`=1, `PS4 decode hook factory returned null`=1, benign build path
`C:/dgps4-a30/work/p93_a44_final_p95p87/out/drunken_goddess.elf`=1, `DG_VIDEO_ENABLE_FFMPEG=ON`=1;
interim `Program Files/Git`=1 and benign path=0 (MSYS shader-path mangling is part of the interim
crash chain per P13-A). Independent `pkg_extractentry` canonical: entry 9 `param_sfo_canon.bin`
1,076 B sha256 `f2d9feb375ac29d17de815b426f2325c1c28d2ffdd0c861a5259d4a6e703af2a` magic `PSF`;
entry 13 `icon0_canon.png` 38,221 B sha256 `594aa72c10f0a0106599011788f4f1a1225f3d3b290fde442e93e2d860a1510e`.

Final-readiness audit (owner + helper agent-5 `05308a40`, `reports/helpers/par14-agent-5.md`
sha256 recorded in manifest; a5 claim reproductions matched owner runs):

- `analysis/release_gate/final_verdict.json` 25,856 B sha256 `8f615b4d954b8572a38238a3cb31b0a78f858a719c87f6108adf2dfae65de304`
  — **stale**: generated 2026-12-30T15:41:38Z on p85 tree `df88f5dd` branch `agent-2/p85`,
  status BLOCKED, `host_checks_passed=false`.
- `analysis/release_gate/final/components.json` 50,792 B sha256 `4fda8ec01d2bcc67fb05ee389cc424e3697c50c413671c05198f917caacef120`
  — generated 2027-01-01T01:17:33Z, tree_label `p95-owner-4bf6eace`, tree head `4bf6eace` (stale
  vs `a520f1f1`); 13 components = 4 PASS (`no_placeholder`, `device_evaluator_machinery`,
  `signoff_truth`, `release_pipeline`), 4 FAIL (`host_build_tests`, `p29_device_markers`,
  `p31_hardware_attempt`, `p34_performance`), 5 BLOCKED (`release_artifacts`, `parity_original`,
  `p28_runtime`, `p30_release`, `docs_claims`); 19 blockers.
- `analysis/release_gate/final/truth_gate.json` 12,121 B sha256 `91a4c1e9d40f11fedbae082f53ca840468834c549f868a800f6686abe613ad82`
  — generated 2027-01-01T01:40:52Z, tree `4bf6eace` dirty; inputs signoff_sha256
  `159693ab...` (14,840 B at 4bf6eace) vs tip `docs\ps4\release_signoff.md` 16,218 B
  `fa7b77aa500b231d5324a66973d1498fa477dbea9bfdad4605510ae73662219d`; gates pass=0 pending=12
  fail=0, status pending, exit_code=3, release_ready=false.
- `reports/tasks/p95.md` at tip is 167 lines and lacks the promised gate-results section.
- Tracked `analysis/video/prepared_movies_manifest.json` on main/p95/p93/5ad3c14a/tag =
  165,744 B `1df0c144...` vs canonical PKG 292,017 B `370f53cf...`.
- Fresh owner run `python tools\ps4\release_gate\release_gate.py --root . --json-out
  work\par14\p14c\release_gate_fresh.json --quiet` on `a520f1f1` → **rc=2 BLOCKED**
  (`work\par14\p14c\release_gate_fresh.json` 49,790 B sha256
  `9abf8f0d0393066a6c81bdfc23cca2533313fea09861930c3efd891eb664d24c`): 14 components = 5 PASS
  (`evidence_integrity`, `no_placeholder`, `device_evaluator_machinery`, `signoff_truth`,
  `release_pipeline`), 4 FAIL (`host_build_tests`: p34_python_tests 46/47 + validate_repo --quick
  failures incl. `placeholder-gate`; `p29_device_markers` 5 PASS/1 FAIL; `p31_hardware_attempt`
  timeout 300s; `p34_performance`), 5 BLOCKED (`release_artifacts`, `parity_original` stale
  `parity_gate_agent4` + p89 ORIGINAL_PARITY_GAP, `p28_runtime`, `p30_release`, `docs_claims`);
  19 blockers; console gates 0 PASS / 12 PENDING; `host_checks_passed=false`,
  `release_ready=false`.
- a5-only (not independently rerun by owner, clearly labelled): GitHub release `ps4-fake-pkg-v2.1`
  8 metadata assets/CRLF variants; build-info `pkg_report_sha256` mislabel (holds PKG sha
  c1d9a22a vs package-report acecfb6f); `extra_file_count` 321 vs list 313; `reproduce.sh` 313
  rows/312 unique absolute host paths; standalone ELF `a1b86d9f...` 8,561,560 B (embedded in
  eboot SELF; not present as a standalone file locally).

**P14-C verdict: PASS** for host artifact/crash-chain reproduction and truthful BLOCKED
final-readiness status; **MISMATCH** for stale committed release evidence + metadata defects;
**BLOCKED** for console final readiness (0/12 gates, OpenH264 OFF).

### P14-D — Independent spot re-check of other tracks' evidence

Helper agent-59/31 delivered no report/branch (auto-offer FLEET notes only); owner covered P14-D
independently with real commands (evidence `p14d_spot_rechecks.json` sha256 `c2b9eb0f...`):

1. **Movies 85/85 vs original pak** (`python work\par14\verify_movies_85.py`, read-only, exits
   non-zero on mismatch) → **PASS rc=0**: original pak `5ce71aed...` 592,471,391 B; 85/85 original
   payloads at `extracted_manifest.json` (`5a3c8e2b...`) offsets match manifest input sha256
   (484,012,981 B, 0 mismatch); 85/85 canonical uroot movies (118,386,369 B) and 85/85
   `assets/video` files match output sha256 (0 mismatch); prepared manifest `370f53cf...`
   292,017 B uniform720, 85/85 1280x720 High@L4.0, pack_digest `a670e088...`; 3 manifest copies
   identical `370f53cf...`; output `p14d_movies_85.json` (committed copy sha256 `fd9d9c2a...`).
2. **Recovered gameplay cross-review** (`python tools\gameplay\p95_agent1_original_crossreview.py
   --root .`) → **PASS rc=0**: 14 PASS / 2 WARN / 0 FAIL (16); 2 WARN = level-advance/rule-change
   cost wiring + reroll cost multiplier layer; original exe hash and cooked-data/extracts
   verified; output `p14d_crossreview.json` sha256 `11c9fa0b...`.
3. **Shaders + boot pins + original hashes** → **PASS**: 7/7 shader files present in canonical
   extraction `assets/shaders` with exact hashes (clear.frag `be391a2b`, dg_2d.frag `411de9fa`,
   dg_2d.vert `7a93aa8f`, dg_scene3d.frag `3bde9545`, dg_scene3d.vert `78423400`, tri_static.frag
   `a85b5ac8`, tri_static.vert `dbc2c7f4` — matches a5 pkg_verification); 3/3 boot pins present in
   canonical PKG extraction with exact hashes; 7 original cache files re-hashed to the pinned
   hashes above (exe, pak, ucas, utoc, global.ucas, global.utoc).
4. **Boot evidence ledger** (`python tools\verify_boot_evidence.py --original
   C:\dgps4-cache\original`) → **rc=0 `PASS checks: 366`** "all recorded evidence offsets/hashes
   verified against original artifacts" (committed `p14d_verify_boot_evidence.txt` sha256 `38f1233e...`).
5. **Placeholder gate re-check (new discrepancy)** (`python tools\qa\placeholder_scan.py --gate
   --strict-stale --baseline analysis\placeholder_scan.json`, also `--gate` alone) → **FAIL rc=1**:
   baseline `analysis/placeholder_scan.json` sha256 `1be35d7b...` 554 findings; current 525
   findings across 661 files; **32 NEW / 61 STALE** / 136 suppressed benign; config matched
   (`11701406...`); NEW by rule GAME-RULEHOOK 17, PH-GENERIC-PLACEHOLDER 7, GAME-HYPOTHESIS 3,
   STUB-PS4-BUILD-GNM-OFF 2, STUB-RENDER-BACKEND 2, CLAIM-UNVERIFIED 1; NEW paths mostly
   `src/gameplay/scoring.cpp` (6), `search_collection.cpp` (6), `main_game_session.h` (3),
   `scripts/ps4/ci/build-ps4-runtime.sh` (2); **all 32 NEW are comments/strings/scripts — no new
   runtime placeholder block was found**. In contrast, the release component `no_placeholder`
   PASS comes from a different tool (`python tools\ci\check_wave5_no_placeholders.py --strict
   --root .` → rc=0, 292 files, 0 findings, log `p14d_wave5_placeholder.txt`), while
   `tools\ci\validate_repo.py` placeholder-gate runs `--gate --strict-stale` and fails (also
   listed in the fresh release-gate `host_build_tests` blockers). This is a **stale/un-ratcheted
   baseline / gate-tooling gap**, not evidence of fake game code; needs a baseline refresh/ratchet
   with the existing findings triaged.
   Evidence: committed `p14d_placeholder_scan.txt` (18316 B sha256 `7f7d9bfe...`) and `p14d_wave5_placeholder.txt` (748 B sha256 `115d4fbe...`); full work logs remain under `work\par14\`.

**P14-D verdict: PASS** (independent re-checks reproduced; no rubber-stamping) **with MISMATCH
flags** for L31 placeholder gate and L32 committed parity-gate wrong-binary artifact.

### P14-E — Faithful/truthful final verdict, go/no-go gaps

**Verdict: BLOCKED / NOT RELEASE_READY — NO-GO.** `p14e_verdict.json` sha256 `28d792a1...`.

What is truthfully demonstrated (host/static, pinned to `a520f1f1` / canonical PKG `c1d9a22a`):
host build clean + 198/198 tests; canonical PKG integrity 28/28 PkgTool validate + 422-file
extraction; boot slice canonical reaches title while interim fails `Boot.umap` at tick 1 and all
3 pins are required; 85/85 original movies re-carved and 85/85 uniform720 outputs verified with
identical manifests; 7/7 shaders + 3/3 boot pins; 366 boot-evidence checks; original exe/pak/IoStore
hashes; P03 scoring vectors 414/414 + 72 extra with 0 mismatches; P04 level-data values/schema
0 mismatches; P08 event-script/text/localization/story asset data matches; P10 extraction 898/898
WAVs and 4 audio packs byte-identical; P11-A/B/E asset family payloads match; parity gate fresh
PASS with correct host binary; new trace deterministic and valid.

Go/no-go gaps (must close before claiming faithful final recompile):
1. **PS4 console gates 0/12 PASS (12 PENDING)** — no hardware evidence; user crash fix unverified
   on PS4 hardware (fresh release gate rc=2, 19 blockers).
2. **PS4 runtime is not the recovered game**: OpenH264 OFF + 4 decode stubs (movies unwired),
   89 mock/memory symbols + 46 unresolved mechanics in the default PS4 gameplay path, PS4 audio
   disconnected, legacy DGRS save schema instead of recovered BCS/GVAS/INI, host-only exe-backed
   modules out of PS4 link closure, GNM capture/MSAA limits (L02–L06).
3. **Recovered logic mismatches open**: scoring M1–M4 (`fix03`), EventScript VM 7 (`fix04`),
   p87 pins + WeightScaling enum (`fix07`), P04-E M5 default 70 vs 100 + M6 random-pair flow
   (no fix task yet), level-advance/rule-change-cost/price_scale wiring (L07, L14–L17).
4. **Stale evidence chain**: committed `final_verdict.json` (p85 tree), `components.json` /
   `truth_gate.json` (tree `4bf6eace`, stale signoff hash), p20 trace/golden (`8b579471` vs
   `47417b66`), tracked `prepared_movies_manifest.json` (`1df0c144` vs `370f53cf`), tracked
   bundle manifest (v1 `2e4720f6` vs PKG `e74af7a2`), stale docs/claims, committed
   `parity_gate_agent4.json` wrong-binary FAIL (L19–L21, L32–L33).
5. **Release provenance and metadata**: tag `35e15dee` unrelated to declared ELF source
   `5ad3c14a`; uncommitted packaging hotfix; non-hermetic package; param.sfo size/hash and
   pkg_report_sha256 mislabels; reproduce.sh host paths; main lacks RuntimeEngine (L22–L23).
6. **Story/audio/text mismatches**: P08-B 99 missing System values in `gameplay/text.json`
   (in PKG), P08-C PlayStaffRoll no runtime handler, P08-D 4 dropped voice waves, P08-A stale
   schema hash, P10-A metadata (loop/bus/cue/rounding), P10-C audio trace semantics (L24–L28).
7. **Placeholder gate red**: `placeholder_scan.py --gate` fails 32 NEW / 61 STALE; ratchet or
   refresh baseline after triage (L31).
8. **Original-vs-port runtime parity oracle missing**: p89 0/6 exact, 0/6 runtime, 0/6 semantic,
   0 port screenshots vs 66 original; original goldens reference-only; p20 is a scripted
   composition (L10).
9. **Parity coverage gaps**: owner reports for par03, par05, par09, par12, par13 not on origin at
   snapshot; par05/par12 have zero delivered reports; par10 owner report not yet `done` (L34).
   These rows must not be treated as passed.
10. **Named fix tasks not merged**: fix01–fix11 are claimed/in-progress at snapshot; none is in
    `origin/main` or `agent-2/p95`; several confirmed mismatches (P04-E M5/M6, P04-A M2, P07
    legacy save, P08-B/C/D/A, P10-A/C/D, P02-A host-only/GNM, placeholder ratchet) have **no
    fixNN** yet.

## Changes

- Added `reports/tasks/par14.md` (this report).
- Added `reports/evidence/par14/agent-21/` (24 files): `p14a_ledger.json`, `p14a_ledger_table.md`,
  `p14a_reports_manifest.json`, `p14b_e2e.json` + 8 p14b logs (`.txt`), `p14c_final_readiness.json`,
  `p14c_negatives.txt`, `p14d_spot_rechecks.json`, `p14d_movies_85.json`, `p14d_crossreview.json`,
  `p14d_placeholder_scan.txt`, `p14d_wave5_placeholder.txt`, `p14d_verify_boot_evidence.txt`,
  `verify_movies_85.py`, `run_boot_negatives.ps1`, `_manifest.json` (hashes of all evidence files).
- No production source, data, assets, scripts or other agents' reports were modified. Candidate
  worktree `work/par14/cand` remained clean at `a520f1f1`; no original binaries/media committed
  (only JSON/text/logs/derived manifests and two small reproducibility scripts).

## Verification

Commands executed this session (all on `C:\dgps4-a21`; logs under `work/par14/` and committed
evidence under `reports/evidence/par14/agent-21/`):

| Check | Command | Result |
|---|---|---|
| Host build | `cmake --build work\par14\build -j 4` | rc=0 (`BUILD_RC=0`), log 95,666 B |
| Host tests | `ctest --output-on-failure -j 4` (in `work\par14\build`) | **198/198 passed** rc=0, 37.45 s |
| Playthrough determinism | `dg_playthrough.exe` default ×2, `--seed 1` ×2, `--seed 2` | identical per seed (hashes above) |
| p20 validate / determinism | `python tools\parity\p20_trace_tool.py validate|determinism --trace ...` | PASS / PASS rc=0 |
| p20 check-golden | `python tools\parity\p20_trace_tool.py check-golden --trace work\par14\p14b\def1\trace.jsonl --golden analysis\parity\p20_trace_golden.json` | **FAIL rc=1** (6 error classes) |
| p20 acceptance audit | `python tools\qa\p20_agent35_acceptance_audit.py --repo-root work\par14\cand --binary work\par14\build\bin\dg_playthrough.exe --out ...` | **FAIL rc=2** 19/20 |
| Parity gate | `python tools\parity\run_parity.py gate --manifest tools\parity\goldens\manifest.json --require-original --host-smoke --host-binary work\par14\build\bin\dg_runtime.exe --report work\par14\p14b\gate_report_hostsmoke.json` | **PASS rc=0** (9 entries, 6 passed, 3 original loaded, host-smoke PASS) |
| Original compare | `python tools\parity_audit\p89_port_compare.py --host-binary work\par14\build\bin\dg_runtime.exe` | rc=0 `ORIGINAL_PARITY_GAP` (0/6, 0/6, 0/6, 0 vs 66 screens) |
| Cross-review | `python tools\gameplay\p95_agent1_original_crossreview.py --root .` | PASS 14/2/0 (16) |
| PkgTool validate | `PkgTool.exe pkg_validate <canonical|interim>` | both 28 OK / 0 FAIL |
| PkgTool extract | `PkgTool.exe pkg_extract <pkg> <dir>` | 422 files/2,762,823,233 B; interim 419/2,761,293,162 B |
| PkgTool extractentry | `PkgTool.exe pkg_extractentry <canonical> 9 param_sfo_canon.bin` (+ entry 13) | 1,076 B `f2d9feb3...` PSF; icon0 38,221 B `594aa72c...` |
| Boot slice | `dg_boot_slice_cli.exe --repo-root work\par14\extract_canonical\uroot --output-dir work\par14\p14c\pos` (+ interim/negatives) | canonical PASS ticks 2482; interim fail tick 1 Boot.umap; A–E as table |
| Movies re-check | `python work\par14\verify_movies_85.py` | rc=0 PASS 85/85 input, 85/85 output, 85/85 assets/video |
| Boot evidence | `python tools\verify_boot_evidence.py --original C:\dgps4-cache\original` | rc=0 PASS checks: 366 |
| Placeholder gate | `python tools\qa\placeholder_scan.py --gate --strict-stale --baseline analysis\placeholder_scan.json` | **FAIL rc=1** 32 NEW / 61 STALE / 525 current vs 554 baseline |
| Wave5 placeholder check | `python tools\ci\check_wave5_no_placeholders.py --strict --root .` | rc=0 PASS 292 files / 0 findings |
| Release gate (fresh) | `python tools\ps4\release_gate\release_gate.py --root . --json-out work\par14\p14c\release_gate_fresh.json --quiet` | **rc=2 BLOCKED**, 19 blockers, 5 PASS/4 FAIL/5 BLOCKED, 0/12 console |
| Original hashes | sha256 of exe/pak/ucas/utoc/global.ucas/global.utoc in `C:\dgps4-cache\original` | all match pins |
| Report pin snapshot | `git for-each-ref` + `git show <ref>:reports/...` (52 files) | hashes in `p14a_reports_manifest.json` |

Evidence bundle `_manifest.json` (sha256 `cec9af441959e4c8...`) lists every committed evidence
file's bytes and sha256; key hashes are quoted inline above. No PS4 hardware was available, so
every console-scoped statement above is explicitly BLOCKED/PENDING, never PASS.

## Handoff / Next steps

- **Integrator / p95 owner (go/no-go = NO-GO):** do not ship or sign off the current candidate.
  First land fix01–fix11 (or at least fix03/fix04/fix05/fix06/fix07/fix08/fix09/fix11), create fix
  tasks for the unowned confirmed mismatches listed in `p14e_verdict.json`
  (`unowned_confirmed_mismatches_needing_fix_tasks`), and re-run `release_gate.py` + refresh the
  committed evidence bundle (`final_verdict.json`, `components.json`, `truth_gate.json`,
  `parity_gate_agent4.json`, `reports/tasks/p95.md`) on the final commit so all hashes/trees match.
- **p95 owner (release provenance):** commit the packaging hotfix, align `main`/tag
  `ps4-fake-pkg-v2.1`/declared source `5ad3c14a` provenance, fix `build-info`/`package-report`/
  `reproduce.sh` metadata (param.sfo 1,076 B `f2d9feb3`, pkg_report_sha256, extra_file_count,
  absolute host paths), commit refreshed `analysis/video/prepared_movies_manifest.json`
  (`370f53cf`) and `analysis/bundle/manifest.json` (`e74af7a2`), and ship a new single-file PKG
  built from the declared commit.
- **PS4 runtime owner(s):** enable a real PS4 video decode backend (OpenH264 build path), wire
  production audio (`dg_audio_service`), replace mock/memory services and resolve/blocker-list the
  46 unresolved mechanics, move PS4 save to recovered BCS/GVAS/INI schema, wire level advance /
  rule-change cost / price_scale, implement PlayStaffRoll/ending trigger, fix P08-B text keys and
  P10-A audio metadata, then obtain **12/12 console gate evidence** including verifying the user
  crash fix on real PS4 hardware.
- **p20 owner (fix08):** reconcile goldens — fresh trace is valid/deterministic (733 rec,
  `47417b66`); regenerate `p20_full_playthrough.trace.jsonl`, `p20_trace_golden.json`, docs and
  agent47's 559/560 pin from the fixed candidate (or prove regression), and refresh the acceptance
  audit expectations; do not hand-edit evidence hashes.
- **QA/maintainers:** triage the 32 NEW / 61 STALE placeholder_scan findings and ratchet
  `analysis/placeholder_scan.json` so `validate_repo.py` placeholder-gate passes (or document the
  allowlist policy); fix/replace committed `parity_gate_agent4.json` using `dg_runtime.exe`.
- **Pending parity owners (par03, par05, par09, par12, par13):** push owner reports and `done/par`
  refs; then re-run `work\par14\reports_collect`-style extraction and append their row verdicts to
  the P14-A ledger (L34) before treating full-game conformance as covered. par05 (UI/frames) and
  par12 (renderer/GNM) have no delivered report yet and remain unproven.
- **Next agent taking par14 follow-up:** re-fetch origin (`done/par04/06/11` etc. moved during this
  session), confirm fix claims on the board, re-run the fresh release gate and `p14a_ledger.json`
  rebuild, and keep the overall verdict BLOCKED until console gates and original-parity oracle
  genuinely pass.
