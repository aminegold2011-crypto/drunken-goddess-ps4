# Release readiness gap register — Wave-5 audit (p32, q08 successor)

> **Task:** `p32` (agent-51, owner) · **Audit date:** 2026-12-30 · **Base tree:** `origin/main` @ `b4cdd43c996259a14821763893b747446bc8d85f`
> **Machine-readable register:** [`analysis/release_gaps_wave5.json`](../analysis/release_gaps_wave5.json) — schema `dgps4.release-gaps-wave5/1`, 621220 bytes, SHA-256 `e6d4163e9ccdefe18fde299e6e8a5111cec1c9c355407c96b4651e2ca8e1d226`, generated `2026-12-30T14:53:08Z` (branch snapshot captured `2026-12-30T14:28:00Z`).
> **Task report:** [`reports/tasks/p32.md`](../reports/tasks/p32.md) · **Historical wave-4 register (q08):** [`analysis/release_gaps.json`](../analysis/release_gaps.json) — preserved verbatim as the appendix of this document.
> **Release gates:** [`docs/ps4/release_signoff.md`](../docs/ps4/release_signoff.md) · [`docs/ps4/device_testing.md`](../docs/ps4/device_testing.md) · [`docs/ps4/device_run_checklist.md`](../docs/ps4/device_run_checklist.md) · **Plan:** [`docs/ps4/real_port_plan.md`](../docs/ps4/real_port_plan.md)

> **p85 final-gate reconciliation (post-snapshot, branch `agent-2/p85`, 2026-12-30).** The p32
> sections below are the frozen 14:28Z snapshot on `origin/main` @ `b4cdd43`; this block records
> what changed on the p85 gate branch and what still blocks release. The fail-closed orchestrator
> `tools/ps4/release_gate/release_gate.py` evaluated the gate tree with evidence bundle
> `analysis/release_gate/final/` and emitted
> `analysis/release_gate/final/release_gate_verdict.json` (schema
> `dgps4.p85.release-gate-verdict.v1`): **verdict BLOCKED (exit 2)**,
> `host_checks_passed=false`, **0 PASS / 12 PENDING / 0 FAIL** hardware gates (no physical PS4
> evidence; sign-off record still placeholder/incomplete).
> - **Integrated on `agent-2/p85`:** `p29` (`origin/agent-18/p29` @ `719e5cba`, independent
>   `verify_p29.py` `PASS_WITH_PENDING` 5 PASS / 0 FAIL / 1 PENDING, exit 0; real PS4 ELF
>   marker/telemetry/12-gate wiring; console still PENDING), `p30` (`origin/agent-4/p30` @
>   `75e58829`: real bundle v2 10 packs / 2681 entries / 2,563,189,791 B deterministic, full-mode
>   fake PKG v2 2,574,843,904 B SHA-256
>   `9fa31ab52e22639e3ba320b28d2e3f486b3faf64b1975ae69367c6b661994866`, `pkg_validate` 28 OK /
>   0 FAIL, `pkg_extract` 106/106, independent agent-37 `verify_p30_release.py` 124/124 release
>   mode + 173/173 with reference dir, GitHub releases `ps4-fake-pkg-v2.0` (7 assets) and
>   `bundle-uniform720-v2` (102 assets) fully uploaded and digest-verified; packaged ELF
>   `796913c1...` is the earlier p21 GNM-ON build, NOT the p29-wired runtime - follow-up v2.1
>   repack), `p32` (`origin/agent-51/p32` @ `e9b7f2d0`: wave-5 register
>   `analysis/release_gaps_wave5.json` 927 items, 15/15 subsystems `partial`, 17 rejected claims,
>   79 branch gaps; q08 preserved as appendix), `p33` docs, `p34` perf/memory (host +
>   PS4 cross-build only; console metrics PENDING), `p36` device-evaluator hardening
>   (HARDEN-1/2/3 fixed, selftest 116/116), and independent S1-S7 helper verifiers.
> - **Verified on the merged tree:** host Release build exit 0; `ctest` **144/144** passed;
>   device selftest **116/116**; `release_gate.py --selftest` **27/27**; agent-35 adversarial
>   controls 31/31 and hardening gaps closed 5/5; agent-41 independent contract + probes pass
>   (hardening gaps open 0).
> - **Remaining release blockers:** `p28` real runtime WIP (`origin/agent-13/p28` @ `20ad5406`)
>   without final report/ELF and not merged, so no ELF built from the final merged runtime;
>   published PKG uses the p21 GNM-ON ELF (not p29-wired) and no on-console execution exists
>   (`p31`: 32,744 connect attempts / 0 open endpoints, 12 PENDING); no-placeholder gate FAIL
>   (44 blockers / 41 warnings / 85 findings across 211 files, 10/10 rules); original parity
>   not demonstrated (0 original goldens / 0 real frame pairs; synthetic/calibration only);
>   docs audit 9 stale claims; 2 pre-existing main board-hygiene failures in `validate_repo
>   --quick`. Exact commands, counts and hashes: `reports/tasks/p85.md`. This block does not
>   alter the historical q08 appendix below.


## 0. Wave-5 verdict

**Status: `NOT_RELEASE_READY`** (`release_ready=false`, `wave5_merged_to_main=false`).

This is the wave-5 readiness register and independent parity / no-placeholder audit. It replaces the wave-4 q08 clean-room snapshot as the current gap inventory while retaining the q08 document as a historical appendix. It is a readiness audit, **not** a release approval.

Bottom line:

- **No wave-5 work is merged to `origin/main`.** `origin/main` at `b4cdd43` has no wave-5 integration merge; all wave-5 implementation lives on unmerged owner/helper branches.
- **All 15 subsystems are `partial`.** `0` `implemented+host-tested`, `0` `implemented+pending hardware`, `0` `missing`.
- **No-placeholder bar is not met on main.** Wave-5 gate `tools/ci/check_wave5_no_placeholders.py` reports **FAIL: 44 blockers, 41 warnings, 85 findings** across 211 files and 10/10 rules. The p77 placeholder scan baseline has **716 genuine findings** (137 blocker / 525 high / 54 medium) in 520 files plus 136 suppressed benign matches. The p77 ratchet gate passing (new=0, stale=0, config matched) only means no regression versus that baseline, not absence of placeholders.
- **Gameplay is still clean-room on main.** `src/gameplay` unresolved mechanics arrays total **65** entries (bar 24, search 21, scoring 20); branch work leaves 61 further unresolved entries on p71/p72.
- **Original parity is not demonstrated.** Original-build captures exist (p02 32 curated shots; p49 34 shots), but the only port-vs-original comparison (p18) is **full-frame 0/15 PASS** (UI near-match 2/15) and p22 is **0/10 PASS**; p14/p51/p52 are synthetic only.
- **No PS4 console evidence.** All **12** hardware gates are `PENDING` (0 PASS / 12 PENDING / 0 FAIL), all **4** preconditions are `PENDING`, and all **10** device-evaluator subsystems are `PENDING` (0 PASS).
- **Packaging/release is not real yet.** p84 is `PLAN_ONLY`; p30 pushed bundle-v2 metadata/manifest only (no owner report, no payload/PKG); p66 validates a synthetic fixture only; no v2 release exists (p33).

### 0.1 Register totals

| Measure | Count |
| --- | ---: |
| Subsystems | 15 |
| Subsystems `partial` / other statuses | 15 / 0 |
| Remaining items (all enumerated in JSON `remaining_items`) | 927 |
| — p77 placeholder scan findings on main | 716 |
| — wave-5 no-placeholder gate findings on main | 85 |
| — main unresolved mechanics (bar/search/scoring) | 65 |
| — branch unresolved mechanics (p71 bar / p72 search+scoring) | 61 |
| Branch report gaps (`branch_report_gaps`) | 79 |
| Parity evidence records | 15 |
| Proven findings | 10 |
| Rejected inflated claims | 17 |
| Independent audit re-runs | 10 |
| Hardware gates PASS / PENDING / FAIL | 0 / 12 / 0 |
| Device evaluator subsystems PASS / PENDING / FAIL | 0 / 10 / 0 |
| Owner branches present (of 85 wave-5 tasks, p32 excluded) / with reports | 81 / 77 |
| Helper branches | 161 |

Branch report gaps by kind: `approximation` 1, `blocker` 11, `capture_gap` 6, `hypothesis` 4, `parity_gap` 2, `pending_hardware` 5, `stale_claim` 4, `unresolved` 46.

### 0.2 Status vocabulary

| Status | Meaning |
| --- | --- |
| `implemented+host-tested` | Implemented and verified on host only; no known functional gap, but not release-ready without hardware validation. |
| `implemented+pending hardware` | Module implementation and host tests are complete; remaining work is PS4 integration and console validation, with no open functional logic or asset gap. |
| `partial` | Implemented with passing host tests but with open functional gaps, placeholders, unresolved mechanics, missing assets or unverified external components/unwired core flows. |
| `missing` | Not implemented. |

### 0.3 Audit basis and workspace

- Base: `origin/main` @ `b4cdd43c996259a14821763893b747446bc8d85f` (`fleet: enforce 1 helper cap per DG task even with explicit help; Taming tamXX cap 10`). Audit branch: `agent-51/p32`. Original cache: `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK` — 18 files / 1,138,899,912 B; exe `PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` 151,393,064 B SHA-256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082` (re-hashed during this audit).
- Snapshot: 81 owner branches present and 77 `reports/tasks/<task>.md` files on owner branches at `2026-12-30T14:28:00Z`; 161 helper branches. Owner branches missing at snapshot: `p20`, `p29`, `p34`. Owner branches present without a report: `p16`, `p28`, `p30`, `p85`.
- Post-snapshot observations (not rewritten into frozen snapshot counts): origin/agent-54/p36 advanced from f0f58b2d (snapshot) to 3a01b23e; evidence citations for p36 are pinned to snapshot SHA f0f58b2d. origin/agent-18/p29 exists at 719e5cba with reports/tasks/p29.md and reports/helpers/p29-agent-11.md; it was absent at the snapshot. origin/agent-30/help-p32 delivered independent helper verification at 13ec9ee2 with reports/helpers/p32-agent-30.md. origin/main remains b4cdd43c996259a14821763893b747446bc8d85f with no wave-5 integration merge.
- Late owner pushes recorded in the snapshot: p28 (`origin/agent-13/p28` 20ad5406), p30 (`origin/agent-4/p30` 744040a6), p36 (`origin/agent-54/p36` f0f58b2d), p85 (`origin/agent-2/p85` 21941ba2).
- Workspace limitation: no physical PS4 console, OpenOrbis/OpenGNM runtime toolchain, PSBC on-device build or real reference payload bundle exists in this Windows audit workspace. Host-only reruns are not console evidence. The original build was inspected only from `C:\dgps4-cache\original` and committed derived analysis; no iOS-port repository, code, report, asset or memory was used, and no original game binaries/media are committed.

## 1. Subsystem audit (15 subsystems)

| Subsystem | Name | Status | Remaining items (total: p77 / gate / main-unres / branch-unres) | Branch gaps |
| --- | --- | --- | --- | ---: |
| `boot_title` | Boot / title | `partial` | 64: 62 / 2 / 0 / 0 | 5 |
| `localization_fonts` | Localization / fonts | `partial` | 0: 0 / 0 / 0 / 0 | 5 |
| `audio` | Audio cues / mix | `partial` | 1: 1 / 0 / 0 / 0 | 5 |
| `video` | Video | `partial` | 29: 24 / 5 / 0 / 0 | 5 |
| `ui_screens` | UI screens | `partial` | 135: 95 / 40 / 0 / 0 | 9 |
| `gameplay_rules` | Gameplay rules | `partial` | 205: 152 / 7 / 24 / 22 | 8 |
| `search` | Search | `partial` | 99: 57 / 0 / 21 / 21 | 2 |
| `scoring_result` | Scoring / result | `partial` | 181: 143 / 0 / 20 / 18 | 3 |
| `fam_tricks` | Fam / tricks | `partial` | 4: 4 / 0 / 0 / 0 | 5 |
| `eventscript_flows` | EventScript flows | `partial` | 71: 71 / 0 / 0 / 0 | 5 |
| `saves_settings` | Saves / settings | `partial` | 1: 1 / 0 / 0 / 0 | 4 |
| `input` | Input | `partial` | 67: 46 / 21 / 0 / 0 | 4 |
| `renderer` | Renderer | `partial` | 54: 44 / 10 / 0 / 0 | 6 |
| `packaging` | Packaging | `partial` | 9: 9 / 0 / 0 / 0 | 8 |
| `telemetry` | Telemetry | `partial` | 7: 7 / 0 / 0 / 0 | 5 |

### 1.1 `boot_title` — Boot / title — `partial`

Boot/title recovery exists only on unmerged branches (p03 state machine, p75 harness, p50 live snapshots, p02/p49 captures). origin/main still runs the skeleton entry and Ps4RuntimePorts black-frame shell (W5-PS4-BLACKFRAME-SHELL, W5-PS4-GNM-WIRED); headless/replay paths still drive placeholder Boot->Title->Gameplay states; p75 is explicitly not an original capture and conflicts with p03 on BootNotice timing; no console evidence exists.

**Proven on branches/main:**
- Original exe identity: 151,393,064 B SHA-256 9c657b78...a082; 18 original files / 1,138,899,912 B in cache (p01).
- Recovered boot flow order and BootNotice CDO values HoldTime=5.0/FadeInEndTime=0.5/MinInputTime=0.5 are documented on p03/p75.
- Live original process produced p50 snapshots for 7 screen states plus watch stream; p02 produced 1,292 trace records and 32 curated 960x540 captures.
- Host p03 simulator exercised 37/38 transitions; t_notice_null_player explicitly left unexercised.

**Pending / gaps:**
- No wave-5 boot/title runtime is merged to main; main boots the skeleton/black-frame shell.
- p75 harness timing (0.75 s / 45 ticks) conflicts with CDO 5.0 s hold; p75 is harness output, not an original capture.
- p50 result-screen snapshot and ProcessEvent tracing absent; p02 session not demonstrated as fresh-launch replayable.
- All 12 hardware gates including boot remain PENDING (0 PASS / 12 PENDING / 0 FAIL).

Remaining item IDs (64): `W5-MAIN-043`, `W5-MAIN-044`, `W5-P77-013`, `W5-P77-014`, `W5-P77-015`, `W5-P77-016`, `W5-P77-017`, `W5-P77-018`, `W5-P77-019`, `W5-P77-020`, `W5-P77-021`, `W5-P77-022` ….
Branch report gap IDs (5): `W5-BRANCH-001`, `W5-BRANCH-002`, `W5-BRANCH-003`, `W5-BRANCH-004`, `W5-BRANCH-005`.

### 1.2 `localization_fonts` — Localization / fonts — `partial`

Localization data is the strongest recovered area (p55: 15 locales, 17 tables, 1,447 keys, 21,705 values; 47 atlas pages, 92,157 glyph records; p58: 759/760 refs resolved), but main still ships the deterministic 5x7 bitmap fallback in FontStack/TextRenderer (24 blocker findings), 2 manifest faces are unbaked, shaping/layout defaults remain inferred and untested against original captures, and 3 FText keys are unresolved.

**Proven on branches/main:**
- p55 locale parity: 15 shipped locales x 17 tables x 1,447 keys = 21,705 values; 47 atlas pages x 1024x1024 R8; 92,157 glyph records; 16,064/16,064 face coverage resolutions.
- p55 font manifest: 17 faces, 15 baked, 2 unbaked (noto_emoji, noto_serif_tibetan) with no required codepoints.
- p58 resolved 759/760 asset references and 44/44 EventScript refs; 25 BCS DataAsset classes catalogued.
- p35 branch removed the 5x7 fallback files and rewired TextRenderer to real font stacks/atlas.

**Pending / gaps:**
- Main still contains the 5x7 fallback path (24 W5-UI-5X7-FALLBACK blockers); p35 fallback removal is unmerged.
- p35 shaping lacks GPOS/bidi/Indic/Thai; native layout defaults inferred; FitTextBlock residuals; no direct original capture comparison; no cache host run.
- Two font faces unbaked; 3 FText keys on DA_FamSkillItem_0010 unresolved; 14 GUIDs remain.
- No console font-atlas upload or glyph rendering evidence.

Remaining item IDs (0): .
Branch report gap IDs (5): `W5-BRANCH-006`, `W5-BRANCH-007`, `W5-BRANCH-008`, `W5-BRANCH-009`, `W5-BRANCH-010`.

### 1.3 `audio` — Audio cues / mix — `partial`

Audio catalogs, WAV conversion paths and host audio services exist, but real audio assets/voice semantics are incomplete (p47 BLK-AV-01..06, p56 50 unresolved AV entries, p19 converted WAVs absent in default runs, p26 EventScript timing/selection not recovered), AudioOut init behavior is unverified on hardware, and no PS4 audio evidence exists.

**Proven on branches/main:**
- p56 AV inventory: 1,057 assets (898 WAV, 85 video, 74 flipbook) and 50 unresolved entries across 11 kinds.
- p26 host suite ran 531 checks; bounded manifest-order cue selection exists on its branch.
- p36 device gate table records audio gate PENDING with no console evidence.

**Pending / gaps:**
- p47 BLK-AV-01..06: auto text-key voice convention unproven, Abyss candidate IDs unresolved, LS_PukePlayer path-only, VoiceSync downstream UI, 10 missing voice keys, 5 VoiceAbyss no hashes.
- p19: converted WAV assets absent in default runs (AssetUnavailable); 42-command AV EventScript sequence was not executed.
- p26: EventScript script timing and cue selection not recovered from original; bounded manifest-order selection only.
- No physical PS4 AudioOut run; hardware double-init behavior unverified.

Remaining item IDs (1): `W5-P77-010`.
Branch report gap IDs (5): `W5-BRANCH-011`, `W5-BRANCH-012`, `W5-BRANCH-013`, `W5-BRANCH-014`, `W5-BRANCH-015`.

### 1.4 `video` — Video — `partial`

Video decode/present infrastructure is partial: DG_VIDEO_ENABLE_FFMPEG defaults OFF and the host decode hook is a stub (main gate blockers/warnings), original x01 payloads were absent so p24 used synthetic bytes, p25 did not run the full GNM build script end-to-end on Windows, p81 reports a 258,380,604 B video manifest mismatch, p68 emulator runs are host-only feasibility with no hardware evidence, and p23 torch flipbooks are not drawn.

**Proven on branches/main:**
- p56 AV inventory includes 85 video assets and 74 flipbook assets.
- p81 quantified bundle video bytes 118,386,369 vs prepared outputs 376,766,973 (delta 258,380,604 B).
- p68 fpPS4 reached frames only with a local diagnostic madvise stub, no audio/RESULT markers; shadPS4 aborted in swapchain.

**Pending / gaps:**
- FFmpeg decode is OFF by default on main and PS4 decode hook stub classes remain (W5-VIDEO-FFMPEG-DEFAULT-OFF, W5-VIDEO-DECODE-STUB-FALLBACK).
- No real Orbis/PS4 movie decode and VideoOut presentation evidence; p25 GNM script not run end-to-end and console PENDING.
- Original x01 payloads absent locally; p24 payload validation synthetic.
- p23: 9 world-space torch flipbooks not drawn; full gameplay flipbook state machine not wired.

Remaining item IDs (29): `W5-MAIN-041`, `W5-MAIN-045`, `W5-MAIN-046`, `W5-MAIN-047`, `W5-MAIN-048`, `W5-P77-693`, `W5-P77-694`, `W5-P77-695`, `W5-P77-696`, `W5-P77-697`, `W5-P77-698`, `W5-P77-699` ….
Branch report gap IDs (5): `W5-BRANCH-016`, `W5-BRANCH-017`, `W5-BRANCH-018`, `W5-BRANCH-019`, `W5-BRANCH-020`.

### 1.5 `ui_screens` — UI screens — `partial`

p18/p10/p53/p69 recovered real widget trees, layouts, textures and flow logic on branches, but main still ships hashed placeholder brush blocks (16 blockers) and 5x7 fallback glyphs (24 blockers), p18 reports 0/15 full-frame PASS and 13/15 UI_RESIDUAL, p22 reports 0/10 p02 parity, p53 contains 10 tree gaps and 3 asset gaps, and p53 own build_recovered_ui.py check fails on a stale ui_asset_hashes input.

**Proven on branches/main:**
- p10: 279 assets, 381 reference records, 583 site bindings; 6 explicit map gaps and 43 assets not runtime-bound.
- p18 branch: 18 screens, 28 scenarios, 37 flows/72 dispatch rules, 77 animations; all 28 host scenarios render with zero placeholder/unresolved counters; independent strict audit PASS 11/11 gap counters zero.
- p53 recovered UMG widget trees, slots, animations and hash map; p35 branch removed the 5x7 fallback and rewired real fonts.
- p69 rendered 44 frames deterministically from extracted widgets (89 files, 0 differing hashes).

**Pending / gaps:**
- Main still has 16 placeholder brush-block findings and 24 5x7 fallback findings; p35 branch removes 5x7 but still increments placeholder_quads and its scan stays FAIL (20 blockers/41 warnings).
- p18 full-frame PASS 0/15; UI_NEAR_MATCH 2/15; UI_RESIDUAL 13/15; background-blur stand-ins, sliders, 15 skipped placeholder text nodes, 12 button-guide glyphs pending, 102 design-time literals, 61 SlateSound cues not played, console parity PENDING.
- p53 check fails: generated UI artifacts stale against ui_asset_hashes.json; 10 tree gaps (WB_OverkillBonus native layout, 33 animation calls, 8 dynamic Set*, 14 root-targeted bindings) and 3 asset gaps (32 non-widget decoder, 4 MediaPlayer bindings, missing MP_MainGame_Runskill_Video fragment).
- p22 p02 parity 0/10; p69 background blur/slider approximations and layout autosize clipping; p10 43 unresolved assets.

Remaining item IDs (135): `W5-MAIN-001`, `W5-MAIN-002`, `W5-MAIN-003`, `W5-MAIN-004`, `W5-MAIN-005`, `W5-MAIN-006`, `W5-MAIN-007`, `W5-MAIN-008`, `W5-MAIN-009`, `W5-MAIN-010`, `W5-MAIN-011`, `W5-MAIN-012` ….
Branch report gap IDs (9): `W5-BRANCH-021`, `W5-BRANCH-022`, `W5-BRANCH-023`, `W5-BRANCH-024`, `W5-BRANCH-025`, `W5-BRANCH-026`, `W5-BRANCH-027`, `W5-BRANCH-028`, `W5-BRANCH-029`.

### 1.6 `gameplay_rules` — Gameplay rules — `partial`

Gameplay rules on main remain clean-room code with unresolved RuleHooks: bar 24, search 21, scoring 20 unresolved mechanics (65 total) plus 245 GAME-RULEHOOK / 102 GAME-HYPOTHESIS / 25 GAME-CLEANROOM scanner findings. Branch work (p71 bar 22 unresolved/12 active hooks, p72 49 contracts with 42 unresolved, p04 6 resolved/14 partial/4 blocked, p07 15 resolved/15 partial) improves evidence but is unmerged and incomplete; RNG/missing-target policies use documented host fallbacks.

**Proven on branches/main:**
- Main unresolved arrays enumerate 65 mechanics with file:line evidence (bar U01-U24, search U01-U21, scoring U01-U20) and all are retained in remaining_items.
- p04 bar rules: 6 resolved, 14 partial, 4 blocked (U02/U10/U16/U17), 442 vectors, 66 signatures, 38 BPs, 9 rank maps.
- p07 scoring/skill: 30 items, 15 resolved, 15 partial, 0 blocked, 17 blockers, 408/408 vectors, 86 constants.
- p71 branch reduces bar unresolved to 22 with 12 active blocked hooks and removes U11/U13; p72 native-resolves 5 contracts and data-resolves 2.

**Pending / gaps:**
- Main clean-room/rulehook/hypothesis code remains the shipping path; 65 unresolved mechanics are unimplemented on main.
- p71 12 active RuleHooks still block bar mechanics; p72 42/49 contracts unresolved; p04 4 blocked; p05 3 blockers (T12 partial, G13 dev path, T29 blocked); p06 U07 IMC zero vectors.
- p70 host defaults inferred (SplitMix64 seed 12345 fallback, Wait/Dialogue defaults); p51 normal host gameplay has no wired RNG; p14 original=0/synthetic=6; p52 19 synthetic pairs 7 pass/12 fail.

Remaining item IDs (205): `W5-MAIN-042`, `W5-MAIN-080`, `W5-MAIN-081`, `W5-MAIN-082`, `W5-MAIN-083`, `W5-MAIN-084`, `W5-MAIN-085`, `W5-P77-091`, `W5-P77-092`, `W5-P77-093`, `W5-P77-094`, `W5-P77-095` ….
Branch report gap IDs (8): `W5-BRANCH-030`, `W5-BRANCH-031`, `W5-BRANCH-032`, `W5-BRANCH-033`, `W5-BRANCH-034`, `W5-BRANCH-035`, `W5-BRANCH-036`, `W5-BRANCH-037`.

### 1.7 `search` — Search — `partial`

Search mode on main is clean-room search_collection code with 21 unresolved mechanics (U01-U21) and RuleHooks; p72 leaves the 21 search unresolved entries and routes through RuleHooks, p18 flags search_mode pairing mismatch, and p49 reports blind late-flow replay visually diverged while Scenario B still fails.

**Proven on branches/main:**
- Main search_collection.cpp defines 21 unresolved mechanics and 245 GAME-RULEHOOK findings cover search/scoring/bar rule hooks.
- p72 retains search 21 unresolved contracts behind RuleHooks; no native search resolution claimed.
- p49 delivered 21 late-flow 960x540 screens and honestly reports blind replay divergence and Scenario B failure.

**Pending / gaps:**
- All 21 search unresolved mechanics remain unresolved on main and p72.
- No original-parity UI/flow capture for search_mode; p18 pair mismatch and p22 missing x02/x08/x09/x10 payloads.
- Console/hardware search flow untested.

Remaining item IDs (99): `W5-P77-396`, `W5-P77-397`, `W5-P77-398`, `W5-P77-399`, `W5-P77-400`, `W5-P77-401`, `W5-P77-402`, `W5-P77-403`, `W5-P77-404`, `W5-P77-405`, `W5-P77-406`, `W5-P77-407` ….
Branch report gap IDs (2): `W5-BRANCH-038`, `W5-BRANCH-039`.

### 1.8 `scoring_result` — Scoring / result — `partial`

Scoring/result on main is clean-room scoring code with 20 unresolved mechanics (U01-U20); p72 resolves only native U01/U02 (18 remain U03-U20), p50 did not capture the result screen from the live original process, p18 flags game_over pairing mismatch, and no real parity capture proves scoring/result presentation.

**Proven on branches/main:**
- Main scoring.cpp unresolved_mechanics() lists 20 entries U01-U20.
- p72 native-resolves scoring U01/U02 cumulative XP table and max player level; 18 scoring entries U03-U20 remain unresolved; rule_contract has 49 contracts (5 native, 2 data, 42 unresolved).
- p50 reports result screen capture not yet obtained; p18 reports game_over pairing mismatch.

**Pending / gaps:**
- Scoring/result main code is clean-room with 20 unresolved mechanics.
- p72 leaves 18 scoring unresolved; p04 4 blocked scoring mechanics (U02/U10/U16/U17).
- No live original result-screen snapshot (p50) and no scoring/result parity capture; console result flow untested.

Remaining item IDs (181): `W5-P77-253`, `W5-P77-254`, `W5-P77-255`, `W5-P77-256`, `W5-P77-257`, `W5-P77-258`, `W5-P77-259`, `W5-P77-260`, `W5-P77-261`, `W5-P77-262`, `W5-P77-263`, `W5-P77-264` ….
Branch report gap IDs (3): `W5-BRANCH-040`, `W5-BRANCH-041`, `W5-BRANCH-042`.

### 1.9 `fam_tricks` — Fam / tricks — `partial`

Fam/trick recovery has substantial data work (p58 235 extracted assets, 25 BCS classes; p59 rule 0010 blocked/content-less, 20 Fam manifest gaps; p08 10 open blockers; p57 T_Comic_Test_00 gap), but main still has clean-room Fam runtime/asset catalog/render bridge code and no Fam parity or console validation; p53 lists missing non-widget decoder assets, MediaPlayer bindings and MP_MainGame_Runskill_Video.

**Proven on branches/main:**
- p58 extracted 235 assets across 25 BCS DataAsset classes; 759/760 references resolved; 44/44 EventScript refs resolved.
- p59: CS_EVENT_060_00 is a proven unreachable dead reference; T_SRS_G_NoGradient is a real shipped texture; rule 0010 is a disabled content-less placeholder.
- p08 found 10 open blockers; p57 records 16 gaps including T_Comic_Test_00 and 4,743,582 B scene inventory.
- p53 quantifies asset gaps: 32 non-widget packages lack decoder, 4 MediaPlayer bindings, 1 missing texture fragment.

**Pending / gaps:**
- Main Fam runtime/catalog/render bridge remain clean-room (p77 GAME-CLEANROOM-MARKER on 4 Fam headers).
- p08 10 open blockers and 3 unresolved FText keys; p58 235 non-confirmed field entries and 198 defaults needing CDO probe; p59 20 Fam runtime manifest gaps, legacy 0006-0008 excluded.
- p57 T_Comic_Test_00 unresolved; p53 32 non-widget assets without committed decoder, 4 MediaPlayer bindings, missing MP_MainGame_Runskill_Video fragment.
- No Fam runtime parity capture or PS4 hardware validation.

Remaining item IDs (4): `W5-P77-186`, `W5-P77-187`, `W5-P77-188`, `W5-P77-189`.
Branch report gap IDs (5): `W5-BRANCH-043`, `W5-BRANCH-044`, `W5-BRANCH-045`, `W5-BRANCH-046`, `W5-BRANCH-047`.

### 1.10 `eventscript_flows` — EventScript flows — `partial`

EventScript VM recovery (p09/p17/p70) is detailed but incomplete: p09 records 12 open items (U1-U12 incl P09_U10 FinishExecute, P09_U11 5 schema props without offsets, P09_U12 condition offsets), p17 reports 95 catalog-only classes modeled:false and CS_EVENT_060_00 absent, p26 timing/selection bounded manifest-order, p19 42-command AV sequence unexecuted, and main event runtime still carries placeholder/rulehook/hypothesis paths.

**Proven on branches/main:**
- p09: 169 native command handlers, 4 Blueprint command classes, 53 condition handlers, property defaults and all 126 decoded scripts documented with exe addresses; vectors 1,030,722 B.
- p17 acceptance PASS 20 / FAIL 0 / WARN 1; 95 catalog-only classes remain modeled:false; 33 state handlers recovered.
- p70 confirms CS_EVENT_060_00 sits behind an unentered DemoBuild+HasKey branch; missing-target policies verified only with synthetic scripts.
- p59/p06/p17 agree CS_EVENT_060_00 is absent/unreachable as shipped.

**Pending / gaps:**
- p09 12 open items remain, including U2 45 uncalled native classes with no schema, P09_U10 FinishExecute native body not decompiled, P09_U11 5 prop classes without offsets, P09_U12 condition offset table not parsed.
- p17 95 catalog-only classes modeled false; dossier rows not regenerated; p70 inferred defaults (SplitMix64 seed 12345, Wait/Dialogue fallback) and synthetic missing-target coverage.
- p26 EventScript timing/selection not recovered (bounded manifest-order selection); p19 42-command AV sequence not executed; console flows untested.

Remaining item IDs (71): `W5-P77-011`, `W5-P77-012`, `W5-P77-067`, `W5-P77-068`, `W5-P77-069`, `W5-P77-070`, `W5-P77-071`, `W5-P77-072`, `W5-P77-073`, `W5-P77-074`, `W5-P77-075`, `W5-P77-076` ….
Branch report gap IDs (5): `W5-BRANCH-048`, `W5-BRANCH-049`, `W5-BRANCH-050`, `W5-BRANCH-051`, `W5-BRANCH-052`.

### 1.11 `saves_settings` — Saves / settings — `partial`

Save/settings recovery is split: p73 implements GVAS/save parsing and GameUserSettings.ini handling on its branch but console-PENDING, p65 ships a clean-room DGRS envelope (not original UE GVAS saves), p36 flags save-root drift and missing saves emitter, and main paths.hpp still documents the save root as proposed/unverified on hardware.

**Proven on branches/main:**
- p73 GVAS parser preserves unknown fields, handles 4-byte trailer and UTF-16 FStrings, and refuses file_version4/future_data_version; 3 fixture save hashes documented.
- p65 load_all snapshot and 9 deterministic DGRS artifact digests observed, but DGRS envelope is clean-room.
- p82 confirms no source emits saves:/save: RESULT markers; p36 records save-root drift /data/DGR-PS4 vs /data/DrunkenGoddessReflux.

**Pending / gaps:**
- p73 console-PENDING; original GameUserSettings.ini difficulty mapping remains an open hypothesis.
- p65 DGRS is not the original UE GVAS/MySaveModule format; console/hardware checks PENDING.
- Save-root drift and missing saves emitter unresolved; main paths.hpp default remains proposed/unverified on hardware.

Remaining item IDs (1): `W5-P77-459`.
Branch report gap IDs (4): `W5-BRANCH-053`, `W5-BRANCH-054`, `W5-BRANCH-055`, `W5-BRANCH-056`.

### 1.12 `input` — Input — `partial`

Host input mapping and tests exist (p11 359 checks, DS4 mapping, 34-bit VAs), but the exact native IA_OpenSettingMenu pause handler was not located (p11 blocker), p27 Window::create is not linked into the PS4 ELF and PS-button quit/suspend is unobservable via OpenOrbis headers, main replay/input harness is a placeholder demo, and no physical pad evidence exists.

**Proven on branches/main:**
- p11 ran 359 checks, recovered 34-bit VAs and DS4 mapping (Options=button_escape mask 0x08), and confirmed IA_OpenSettingMenu config/widget evidence.
- p27 confirms OpenOrbis SystemService exposes only void stubs for some quit/system behavior and Window::create is not linked into drunken_goddess.
- p51 normal host gameplay has no wired RNG; host input-replay traces are synthetic.

**Pending / gaps:**
- p11 exact native handler consuming IA_OpenSettingMenu to pause/open game menu not located in stripped exe.
- p27 Window::create not linked into ELF; PS button/quit/suspend unobservable via OpenOrbis headers.
- Main replay includes record_placeholder_demo (21 W5-REPLAY-PLACEHOLDER-DEMO findings); no physical DualShock 4/pad RESULT PASS evidence (gate 6 PENDING).

Remaining item IDs (67): `W5-MAIN-059`, `W5-MAIN-060`, `W5-MAIN-061`, `W5-MAIN-062`, `W5-MAIN-063`, `W5-MAIN-064`, `W5-MAIN-065`, `W5-MAIN-066`, `W5-MAIN-067`, `W5-MAIN-068`, `W5-MAIN-069`, `W5-MAIN-070` ….
Branch report gap IDs (4): `W5-BRANCH-057`, `W5-BRANCH-058`, `W5-BRANCH-059`, `W5-BRANCH-060`.

### 1.13 `renderer` — Renderer — `partial`

Renderer remains partial: main has GnmStubRenderer/VulkanStubRenderer prototypes, black-frame Ps4RuntimePorts, 6 W5-RENDER-STUB-PROTOTYPES warnings and no GNM marker (W5-PS4-GNM-WIRED blocker); p67 compiles 37 baseline .sb shaders but explicitly does not implement recovered UE material-graph math; p23 partial visual match uses 93 1x1 white fallback draws and misses 9 torch flipbooks/21 gameplay SMCs; p79 G-01..G-10 and p81 GNM=OFF requirement remain; no PS4 hardware run.

**Proven on branches/main:**
- p67 compiles 37 .sb shaders (26,096 B, 20 unique SHA-256) reproducibly and validates them on host; scope is baseline ambient+lambert+emissive/rim+fog, not UE material graph.
- p23 extracted 305 materials (104 Material/159 MIC/42 other), 263 material params; 94/263 lack texture binding; 93 draws use 1x1 white fallback; partial visual match only, not pixel parity.
- p79 records G-01..G-10 gaps; p81 host renderer 15/18 runs within budget (3 software-rasterizer budget failures), PS4 ELF linked with OpenOrbis 7/7 checks but no hardware run.
- p28 helper/owner branches add GNM backend selection/presenter wiring but are unmerged and hardware-PENDING.

**Pending / gaps:**
- Main selects stubs/black-frame shell; real GNM backend not wired on main.
- p67 shaders are baseline, not recovered UE material-graph math; PS4 execution PENDING.
- p23 9 torch flipbooks not drawn, 21 gameplay StaticMeshComponents missing, full flipbook state machine not wired, 1x1 white fallback draws; p79 MediaTexture pixels missing, 15 unknown sRGB, 40 zero-direct-ref materials, GNM array upload pending; p81 GNM=OFF required on host/CI stub.
- p27 Window::create not linked; p28 WIP branch has no report; no console frame/firstlight evidence.

Remaining item IDs (54): `W5-MAIN-049`, `W5-MAIN-050`, `W5-MAIN-051`, `W5-MAIN-052`, `W5-MAIN-053`, `W5-MAIN-054`, `W5-MAIN-055`, `W5-MAIN-056`, `W5-MAIN-057`, `W5-MAIN-058`, `W5-P77-460`, `W5-P77-461` ….
Branch report gap IDs (6): `W5-BRANCH-061`, `W5-BRANCH-062`, `W5-BRANCH-063`, `W5-BRANCH-064`, `W5-BRANCH-065`, `W5-BRANCH-066`.

### 1.14 `packaging` — Packaging — `partial`

Packaging is not release-ready: main PS4 scripts keep DG_RENDER_PS4_GNM default OFF and nullptr GCM hook; p84 is plan-only; p66 validates a synthetic fixture only and explicitly claims no real bundle-v2/wave-5 PKG; p30 branch pushed late with bundle-v2 metadata/manifest only and no owner report; p85 release_gate.py is fail-closed on a branch (no owner report); p31 is BLOCKED 0 PASS/12 PENDING/0 FAIL and p33 confirms no merge to main and no v2 release.

**Proven on branches/main:**
- p84 bundle-v2 plan anchors: manifest 2,563,189,791 B, delta 19,913,968 B, headroom 121,164,769 B, overlay 509,100 B; plan hash 06f64f63..., status PLAN_ONLY.
- p30 branch pushed late with analysis/bundle_v2 metadata (2,681 entries, 10 packs, total 2,563,189,791 B, manifest sha e74af7a2...) and no reports/tasks/p30.md; no payload/release evidenced.
- p66 synthetic fixture only: 28 OK/0 FAIL, 19/19 extract, 3 parts; explicitly no real bundle-v2/wave-5 PKG claimed.
- p31 signoff BLOCKED 0 PASS/12 PENDING/0 FAIL; reachability 8,186 hosts/32,744 attempts/0 endpoints; p33 confirms no v2 release, no wave-5 merge, report sha 0fdf631c...; p36 host hardening only.

**Pending / gaps:**
- No wave-5 integration merge to main (base b4cdd43); no real bundle-v2 payload build, release, or v2 PKG.
- p30 has no owner report and no payload evidence; p85 has no owner report; p31 remains BLOCKED with 0 console gates PASS.
- Main scripts keep GNM default OFF and nullptr GCM hook; p82 has 16 stale marker expectations and missing saves/console_commands emitters.

Remaining item IDs (9): `W5-P77-001`, `W5-P77-002`, `W5-P77-003`, `W5-P77-004`, `W5-P77-005`, `W5-P77-006`, `W5-P77-007`, `W5-P77-008`, `W5-P77-009`.
Branch report gap IDs (8): `W5-BRANCH-067`, `W5-BRANCH-068`, `W5-BRANCH-069`, `W5-BRANCH-070`, `W5-BRANCH-071`, `W5-BRANCH-072`, `W5-BRANCH-073`, `W5-BRANCH-074`.

### 1.15 `telemetry` — Telemetry — `partial`

Telemetry logging exists on main (AppTelemetry milestones, frame stats every 300 frames), but phase budgets are marked ASSUMED, markers are inconsistent/incomplete (ui2d vs ui_2d, video-smoke vs video, no saves/console_commands emitters, fatal path host-only, no MEMORY schedule in PS4 entry), and device evaluation remains 10/10 PENDING and 12/12 hardware gates PENDING. p36 hardens host-side signoff/manifest/capture validation but adds no console evidence.

**Proven on branches/main:**
- p36 fixed three host-side evaluator defects: stale signoff trust (HARDEN-1), manifest path escape (HARDEN-2), truncated PNG magic-only capture (HARDEN-3); selftest 116/116, probe_run 18/18, console reachability 0 open endpoints.
- p82 marker selftest 118 assertions, validate-spec 16/16, selftest 90/90; documents emitter mismatches and 16 stale wave1-4 expectations.
- p31 signoff BLOCKED 0 PASS/12 PENDING/0 FAIL; p36 retains PASS 0/PENDING 12/FAIL 0.
- p50 live introspection captured 7 screen states + watch snapshots; p02 captured 1,292 trace records.

**Pending / gaps:**
- p82 emitter mismatches unresolved on main (ui2d:/video-smoke: vs required ui_2d:/video:; missing saves:/console_commands: emitters; host-only fatal; no MEMORY schedule in PS4 entry).
- Telemetry phase budgets marked [ASSUMED] in src/core/telemetry.h; main headless events are placeholder menu events.
- p36 hardening host-side only; no PS4 ELF/PKG rebuilt and no console evidence; all 12 gates and all 10 device evaluator subsystems remain PENDING.
- p50 ProcessEvent tracing not done; result screen snapshot missing.

Remaining item IDs (7): `W5-P77-066`, `W5-P77-453`, `W5-P77-454`, `W5-P77-455`, `W5-P77-456`, `W5-P77-457`, `W5-P77-458`.
Branch report gap IDs (5): `W5-BRANCH-075`, `W5-BRANCH-076`, `W5-BRANCH-077`, `W5-BRANCH-078`, `W5-BRANCH-079`.

## 2. No-placeholder gate and scanner rules

### 2.1 Wave-5 no-placeholder gate on `origin/main` @ `b4cdd43`

`tools/ci/check_wave5_no_placeholders.py` → **FAIL**; blockers **44**, warnings **41**, findings **85**, files scanned 211, rules 10/10 triggered (json SHA-256 `751b4b22665b6e600cd5a62385cd2d118f2a73d2f2217756bcf2de70c08a1419`).

| Rule | Severity | Findings |
| --- | --- | ---: |
| `W5-UI-PLACEHOLDER-BLOCKS` — hashed placeholder UI brush blocks in ship UI renderer | blocker | 16 |
| `W5-UI-5X7-FALLBACK` — embedded 5x7 bitmap fallback glyphs in ship UI paths | blocker | 24 |
| `W5-VIDEO-FFMPEG-DEFAULT-OFF` — DG_VIDEO_ENABLE_FFMPEG defaults to OFF | blocker | 1 |
| `W5-PS4-BLACKFRAME-SHELL` — black-frame service shell on the PS4/host entry path | blocker | 2 |
| `W5-PS4-GNM-WIRED` — PS4 runtime entry selects the real GNM backend | blocker | 1 |
| `W5-VIDEO-DECODE-STUB-FALLBACK` — PS4 decode hook stub/unavailable backend classes remain | warning | 4 |
| `W5-RENDER-STUB-PROTOTYPES` — host stub renderer prototypes remain under src/render/ps4 | warning | 6 |
| `W5-PLATFORM-WINDOW-STUB` — window_ps4.cpp boundary stub and TODO markers remain | warning | 4 |
| `W5-REPLAY-PLACEHOLDER-DEMO` — placeholder_demo replay scenario still in replay module/goldens | warning | 21 |
| `W5-GAMEPLAY-UNRESOLVED-HOOKS` — unresolved gameplay mechanics still assigned at runtime | warning | 6 |

### 2.2 p77 placeholder scanner baseline on `origin/main` @ `b4cdd43`

`tools/qa/placeholder_scan.py` → 716 genuine findings, 136 suppressed benign, 520 files; severity blocker 137 / high 525 / medium 54; config SHA-256 `117014065a6779ae8b27f00a111c41b72c79ed67fdb01d94570413649597320e`; scan JSON SHA-256 `2118ddf349e6cf4e31ab351165406d51511bcea89c28b81afb2b1d4d7cc45214`. Gate: PASS (ratchet: new=0, stale=0, config matched) — baseline ratchet, not zero placeholders.

| p77 rule | Findings |
| --- | ---: |
| `GAME-RULEHOOK` | 245 |
| `PH-PLACEHOLDER-STATE` | 119 |
| `GAME-HYPOTHESIS` | 102 |
| `PH-5X7-FALLBACK-GLYPH` | 44 |
| `GAME-DIAGNOSTIC-CONTINUE` | 40 |
| `STUB-RENDER-BACKEND` | 39 |
| `PH-GENERIC-PLACEHOLDER` | 31 |
| `GAME-CLEANROOM-MARKER` | 25 |
| `PH-HASHED-BLOCK` | 20 |
| `CLAIM-UNVERIFIED` | 18 |
| `STUB-DECODE-HOOK` | 15 |
| `STUB-PS4-BUILD-GNM-OFF` | 8 |
| `STUB-TODO-MARKER` | 5 |
| `STUB-BLACK-FRAME-SHELL` | 3 |
| `STUB-VIDEO-FFMPEG-DEFAULT-OFF` | 2 |

### 2.3 Main unresolved-mechanics sources

| Source | Path | Line | Count | Extra |
| --- | --- | ---: | ---: | --- |
| main bar | `src/gameplay/bar_rules.cpp` | 736 | 24 | definitions `unresolved_mechanics()` |
| main search | `src/gameplay/search_collection.cpp` | 448 | 21 | definitions `unresolved_mechanics()` |
| main scoring | `src/gameplay/scoring.cpp` | 554 | 20 | definitions `unresolved_mechanics()` |
| p71 bar | `src/gameplay/bar_rules.cpp` | 1348 | 22 | 12 active blocked hooks (`origin/agent-19/p71`) |
| p72 search | `src/gameplay/search_collection.cpp` | 448 | 21 | `origin/agent-42/p72` |
| p72 scoring | `src/gameplay/scoring.cpp` | 558 | 18 | `origin/agent-42/p72` |

## 3. Proven findings

- **W5-PROVEN-01** — Original binary/data identity verified from cache: exe 151,393,064 B sha 9c657b78..., 18 files / 1,138,899,912 B; p01 derived indexes 292,539 functions, 106,930 strings/xrefs.
- **W5-PROVEN-02** — origin/main b4cdd43 has no wave-5 integration merge; wave-5 gate reports FAIL 44 blockers / 41 warnings / 85 findings across 10/10 rules on 211 files; p77 baseline has 716 genuine findings and 136 benign suppressions on 520 files.
- **W5-PROVEN-03** — Main unresolved mechanics arrays total 65 entries (bar 24, search 21, scoring 20) and are enumerated line-by-line in remaining_items; p71 branch has 22 bar entries with 12 active blocked hooks; p72 rule_contract has 49 contracts with 42 unresolved.
- **W5-PROVEN-04** — p53 UI recovery branch artifacts are stale against ui_asset_hashes.json and its own check fails; independent rerun reproduced exit 1 at build_recovered_ui.py:2780.
- **W5-PROVEN-05** — p18 branch host UI flow renders 28 scenarios with zero placeholder/unresolved counters and passes strict independent audit (11/11 gap counters zero); full-frame parity remains 0/15 PASS.
- **W5-PROVEN-06** — p55 localization: 15 locales / 17 tables / 1,447 keys / 21,705 values; 47 atlas pages / 92,157 glyph records; 15/17 faces baked; 2 unbaked; p58 parsed 235 DataAssets with 759/760 refs resolved.
- **W5-PROVEN-07** — p67 compiles/validates 37 PSBC .sb shaders (26,096 B, 20 unique hashes) but implements baseline shading, explicitly not recovered UE material-graph math; PS4 execution PENDING.
- **W5-PROVEN-08** — p31 hardware signoff is BLOCKED 0 PASS / 12 PENDING / 0 FAIL; p36 host evaluator hardening passes 116/116 selftest and 18/18 probe tests with 0/32744 console endpoints; all 10 device evaluator subsystems PENDING.
- **W5-PROVEN-09** — p84 bundle-v2 plan is PLAN_ONLY and p30 pushed metadata only (2,681 entries/10 packs/2,563,189,791 B; manifest sha e74af7a2...); p66 synthetic fixture explicitly is not a real bundle-v2/PKG; no v2 release exists (p33).
- **W5-PROVEN-10** — p14 original=0/synthetic=6 with --require-original failing; p52 synthetic sampling 19 pairs 7 pass/12 fail; p70 host defaults inferred with SplitMix64 seed 12345; p51 host traces synthetic. No original gameplay parity is proven.

## 4. Parity evidence

| ID | Status | Finding |
| --- | --- | --- |
| `W5-PAR-01` | `verified_identity` | Original shipping exe identity confirmed: 151,393,064 B, SHA-256 9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082; originals cache 18 files / 1,138,899,912 B. |
| `W5-PAR-02` | `captured_not_replayable` | p02 live WARP session captured 3,864 s, 1,292 trace records, 122 real SendInput events, 162 raw shots, 32 curated 960x540 shots in 8 segments; next probes still require authoring a fresh-launch replay plan. |
| `W5-PAR-03` | `verified_reference_captures` | p49 committed two independently verified compact capture bundles: 13 boot/title screens + 21 late_flow screens = 34 960x540 PNGs (16,278,951 B), all 34 .b64 payloads match manifests. |
| `W5-PAR-04` | `host_only_pass` | p18 branch renders 28 host scenarios with zero placeholder/unresolved/glyph/upload counters and passes independent strict audit with all 11 gap counters 0; independent flow-golden check 29/29 invariants, 28 scenarios, 15 locales, 10 p02 pairs. |
| `W5-PAR-05` | `live_snapshot_partial` | p50 read-only live introspection captured 7 screen states (boot language, boot logo video, title, settings, difficulty, search walk-in, bar board) plus watch stream, 8 JSONL snapshots (830,957 B); result screen missing and ProcessEvent tracing not done. |
| `W5-PAR-06` | `failed_parity` | p22 p02 parity: 0/10 PASS at default tolerance (full 1920x1080 scene/movie/HUD references vs widget layers; x02/x08/x09/x10 payloads missing). Host quad-vs-d04 cross-check 3/3 PASS only. |
| `W5-PAR-07` | `failed_original_requirement` | p14 golden corpus holds 6 synthetic unit vectors (130 records); original=0, synthetic=6; --require-original fails because no real capture was ingested. |
| `W5-PAR-08` | `synthetic_fixture_only` | p52 sampling check is synthetic-only: 19 pairs, 7 pass / 12 fail; no real goldens; 46 tests. |
| `W5-PAR-09` | `host_rendered_approximations` | p69 rendered 44 frames deterministically (89 files, 0 differing hashes) from extracted widgets with zero errors/placeholders/fallback glyphs; records 8 background-blur non-simulations, 5 slider solid primitives, layout autosize clipping and unsupported brush quads. |
| `W5-PAR-10` | `host_budget_only` | p81 host renderer runs: 15/18 within budget, 3 software-rasterizer budget failures, preload 138,063,163 B; PS4 build path 7/7 checks produced 2,063,024 B ELF64 but required -DDG_RENDER_PS4_GNM=OFF and no hardware run. |
| `W5-PAR-11` | `pending_no_console` | p31 hardware validation BLOCKED 0 PASS / 12 PENDING / 0 FAIL (signoff sha 0f6e480c...); reachability 8,186 hosts / 32,744 attempts / 0 endpoints. p36 host-side evaluator hardening selftest 116/116 and probe_run 18/18 but no console evidence. |
| `W5-PAR-12` | `marker_tooling_pass_emitters_fail` | p82 marker selftest 118 assertions / validate-spec 16/16 / selftest 90/90; but ui2d:/video-smoke: namespace mismatches, missing saves:/console_commands: emitters, host-only fatal, no PS4 MEMORY schedule and 16 stale expectations remain. |
| `W5-PAR-13` | `stale_ui_artifacts` | p53 own check fails: generated_from.ui_asset_hashes input changed since build. Expected 231,640 B sha 0f15d3f1...; actual 225,172 B sha 4d23d1da...; widget_assets_map sha 6ed5943a..., recovered_widget_trees sha e0537d64.... |
| `W5-PAR-14` | `metadata_plan_only` | p84 bundle-v2 plan is PLAN_ONLY (anchors 2,563,189,791 B; delta 19,913,968; headroom 121,164,769; overlay 509,100 B); p30 late branch adds bundle-v2 metadata only (2,681 entries, 10 packs, total 2,563,189,791 B, manifest sha e74af7a2...); no payload release/PKG. |
| `W5-PAR-15` | `ledger_tooling_warnings` | p76 evidence validator: 39 tests OK (1 skipped); validator PASS ledgers=1 claims=3 errors=0 warnings=10,233 (uncited legacy warnings). |

- **W5-PAR-01 caveat:** Identity is established; it does not prove parity of the port.
- **W5-PAR-02 caveat:** Live session is not an automated fresh-launch replay; independent check found 32 PNG valid 960x540, trace 1,292 lines, manifest 8 segments.
- **W5-PAR-03 caveat:** Owner automation honest limits: blind timed late-flow replay visually diverged on second launch; Scenario B still fails; captures are reference evidence, not port parity.
- **W5-PAR-04 caveat:** Host software sink only; full-frame parity 0/15, UI_NEAR_MATCH 2/15, UI_RESIDUAL 13/15; console PENDING.
- **W5-PAR-05 caveat:** Snapshots are live reference evidence; no port parity comparison is proven by them.
- **W5-PAR-06 caveat:** Partial UI assets render, but full-frame parity fails; 3/3 host quad check is not frame parity.
- **W5-PAR-07 caveat:** Synthetic vectors are labeled fixtures, not game evidence.
- **W5-PAR-08 caveat:** Failure count on synthetic pairs is not original parity evidence.
- **W5-PAR-09 caveat:** Host approximation only; not original-pixel parity and not console evidence.
- **W5-PAR-10 caveat:** Host/CI checks do not satisfy PS4 console gates.
- **W5-PAR-11 caveat:** Emulator runs (fpPS4/shadPS4) are host feasibility only, not hardware proof.
- **W5-PAR-12 caveat:** Marker tooling self-tests do not mean the PS4 ELF emits required markers.
- **W5-PAR-13 caveat:** Artifacts must be regenerated before p53 can be treated as verified.
- **W5-PAR-14 caveat:** Plan/metadata are not a built bundle or published release; p30 and p84 have no release artifact evidence.
- **W5-PAR-15 caveat:** Warnings are uncited claims across legacy reports; not evidence of wave-5 parity.

## 5. Rejected inflated claims

The audit explicitly rejects the following claims as not supported by the observed evidence:

| ID | Rejected claim | Why (evidence) |
| --- | --- | --- |
| `W5-REJECT-01` | Wave-5 real port is merged to main and release-ready. | origin/main b4cdd43 contains no wave-5 integration merge; gate finds 44 blockers/85 findings, p77 716 findings, no v2 release, no console evidence. |
| `W5-REJECT-02` | Hardware gates passed / PS4 validated via fpPS4 or shadPS4 emulator. | p31 is 0 PASS/12 PENDING; p68 fpPS4/shadPS4 runs are host feasibility only with no audio/RESULT/hardware evidence; no console reachable. |
| `W5-REJECT-03` | p14 golden parity suite proves original game behavior. | p14 holds 6 synthetic vectors only, original=0; --require-original fails; synthetic vectors are not game evidence. |
| `W5-REJECT-04` | p52 sampling results prove scoring parity. | p52 is synthetic-only: 19 pairs, 7 pass / 12 fail, no real goldens. |
| `W5-REJECT-05` | p66 fixture run is a real wave-5 bundle-v2/PKG release. | p66 explicitly validates a synthetic fixture only and claims no real bundle-v2/wave-5 PKG. |
| `W5-REJECT-06` | p84/p30 means v2 bundle and wave-5 PKG are released. | p84 is PLAN_ONLY; p30 branch has metadata only, no report, no payload/release evidence; p33 confirms no v2 release. |
| `W5-REJECT-07` | p67 GNM shaders implement the recovered UE material graph. | p67 explicitly states baseline ambient+lambert+emissive/rim+fog and grade/vignette/depth/LUT, not recovered UE material-graph math; PS4 execution PENDING. |
| `W5-REJECT-08` | p23 partial visual match proves pixel parity. | p23 is partial visual match only: 93 draws use 1x1 white fallback because 94/263 materials lack base-colour texture bindings, 9 torch flipbooks not drawn, 21 gameplay SMCs missing; console PENDING. |
| `W5-REJECT-09` | p53 recovered UI artifacts are fully verified. | p53 own build_recovered_ui check fails because ui_asset_hashes input changed since build; 10 tree gaps and 3 asset gaps remain. |
| `W5-REJECT-10` | p18 host UI rendering proves UI parity. | p18 full-frame PASS 0/15, UI_NEAR_MATCH 2/15, UI_RESIDUAL 13/15; all measurements host software sinks, console parity PENDING. |
| `W5-REJECT-11` | p22 parity checks passed. | p22 p02 parity is 0/10 PASS at default tolerance; only host quad-vs-d04 3/3 cross-check passes and missing x02/x08/x09/x10 payloads remain. |
| `W5-REJECT-12` | p35 fallback removal makes main UI clean of placeholders. | p35 is unmerged; its branch still increments placeholder_quads and shard gate remains FAIL (20 blockers/41 warnings/61 findings); main still has 5x7 fallback and placeholder blocks. |
| `W5-REJECT-13` | Audio/EventScript flows are complete. | p47 BLK-AV-01..06 blockers, p19 42-command AV sequence not executed and WAVs AssetUnavailable, p26 timing/selection bounded manifest-order, p09 12 open items. |
| `W5-REJECT-14` | p70 host gameplay defaults are recovered original semantics. | p70 explicitly lists inferred host defaults including SplitMix64 fallback seed 12345; missing-target policies verified with synthetic scripts; CS_EVENT_060_00 branch not entered. |
| `W5-REJECT-15` | All wave-5 owner branches are delivered with reports. | Snapshot: owner branches present 81, reports 77; p16/p28/p30/p85 lack reports/tasks/<task>.md; missing owner branches p20/p29/p34; helper branches 161. |
| `W5-REJECT-16` | p31 or p36 closes console validation. | p31 is BLOCKED 0/12/0; p36 is host-side hardening only with no ELF/PKG change and gate totals PASS 0/PENDING 12/FAIL 0. |
| `W5-REJECT-17` | p50 live snapshots / p02 traces prove port parity or full state coverage. | p50 covers 7 screen states only, result screen missing, ProcessEvent tracing not done; p02 requires fresh-launch replay plan; neither is compared against merged port output with passing parity. |

## 6. Independent re-runs (audit evidence)

| ID | Status | Tool | Target | Observed |
| --- | --- | --- | --- | --- |
| `RR-01` | FAIL | `tools/ci/check_wave5_no_placeholders.py` | origin/main b4cdd43 (h48 worktree) | files_scanned=211 rules=10/10 blockers=44 warnings=41 findings=85 |
| `RR-02` | PASS (baseline 716 findings) | `tools/qa/placeholder_scan.py` | origin/main b4cdd43 | findings=716 suppressed=136 files=520 blockers=137 high=525 medium=54; gate PASS new=0 stale=0 matched=716/716; tests 35 OK |
| `RR-03` | FAIL | `tools/ci/check_wave5_no_placeholders.py` | origin/agent-57/p35 | files_scanned=211 rules=9/10 blockers=20 warnings=41 findings=61; 24 5x7 blockers removed; 3 placeholder_quads increments added at ui_screen_renderer.cpp:272,280,295; 16 placeholder blockers remain |
| `RR-04` | FAIL | `tools/ci/check_wave5_no_placeholders.py` | origin/agent-32/p18 | files_scanned=251 rules=10/10 blockers=45 warnings=41 findings=86; added real_screen_renderer.h:48 placeholder_quads and ui_screen_runtime.h:59 5x7 comment |
| `RR-05` | FAIL | `tools/ci/check_wave5_no_placeholders.py` | origin/agent-24/help-p28 | files_scanned=213 rules=9/10 blockers=43 warnings=41 findings=84; blackframe moved to ps4_runtime_ports.cpp:442; GNM-WIRED rule no longer triggers |
| `RR-06` | FAIL exit 1 | `tools/ue5/build_recovered_ui.py` | origin/agent-41/p53 | generated_from.ui_asset_hashes: input changed since build analysis/ui/ui_asset_hashes.json; expected 231640 B sha 0f15d3f161e6222fa3716704bbea8f6c4b6c8fd6ae8613c82e2b5081b2ce94c7; actual 225172 B sha 4d23d1da6ed79699b55278f99a7f17c8ebf7dad89c78af6d0574314113e8e03a; failure at tools/ue5/build_recovered_ui.py:2780 |
| `RR-07` | PASS | `tools/ui/p18_agent49_audit.py audit --strict; tools/ui/p18_agent36_flow_golden.py check` | origin/agent-32/p18 | audit PASS all 11 gap_counts=0, json sha 27536f1f603a18ffad9119304e14bf3529b43add4feb39d72003bfb0170a87c5; flow golden 29/29 invariants scenarios=28 locales=15 p02_pairs=10 exit 0 |
| `RR-08` | PASS | `audit script (b64/manifest/sha256/dimensions)` | origin/agent-37/p49 + origin/agent-6/p02 capture bundles | p49 34/34 .b64 match manifests (boot_title 13 + late_flow 21), all 960x540, 16278951 B; p02 32 PNG valid 960x540 (15366996 B), trace.jsonl 1292 lines, manifest 8 segments |
| `RR-09` | OBSERVED (plan/metadata only) | `sha256/json + byte comparison` | origin/agent-46/p84 + origin/agent-4/p30 | p84 plan byte-identical anchors manifest 2563189791 B delta 19913968 headroom 121164769 overlay 509100 B sha 002a1f52... plan sha 06f64f63...; p30 manifest 1131680 B sha e74af7a2dbd5a71e31aa850bffa21bca8d87d45befd6f89010824fddc0754953; reference 1259 B sha 11333767... |
| `RR-10` | OBSERVED (synthetic/partial) | `report/artifact inspection` | origin/agent-29/p52 + origin/agent-17/p14 + origin/agent-27/p50 | p52 sample 19 pairs 7 pass 12 fail synthetic-only; p14 original=0 synthetic=6 --require-original fails; p50 8 JSONL snapshots 830957 B, result screen snapshot missing, ProcessEvent tracing not done |

### 6.1 Verification refresh (this session)

- Register evidence verification: 511 evidence objects — 50 `origin/main` verified against the working tree, 461 branch evidence verified against fetched branch tips (0 mismatches). origin/main evidence checked against the working tree at b4cdd43; branch evidence checked against fetched branch tips, with origin/agent-54/p36 pinned to snapshot SHA f0f58b2d because the branch advanced to 3a01b23e after the snapshot.
- p77 scan re-run on main: 716 findings, 136 suppressed benign, 520 files; severity blocker 137 / high 525 / medium 54; JSON SHA-256 `2118ddf349e6cf4e31ab351165406d51511bcea89c28b81afb2b1d4d7cc45214`; scanner SHA-256 `ef735d88b310ffc385987327076b24016321238b465d5dbb959ef270cb6ee012`; gate: PASS new=0 stale=0 config matched (ratchet vs baseline, not zero placeholders).
- Wave-5 gate re-run on main: FAIL — blockers 44, warnings 41, findings 85, files 211, rules 10/10; JSON SHA-256 `751b4b22665b6e600cd5a62385cd2d118f2a73d2f2217756bcf2de70c08a1419`; tool SHA-256 `910d193ea77498c2a10c1d87b32fdb544f3e083b6df2ea240d56787a6f376d8a`.
- Wave-5 gate re-run on `origin/agent-32/p18`: FAIL — blockers 45, warnings 41, findings 86, files 251, rules 10/10 (an unmerged branch that still fails the gate).

### 6.2 Independent helper cross-check (agent-30)

Helper `agent-30` delivered an independent verification slice on `origin/agent-30/help-p32` @ `13ec9ee2469936f24d32c440c6cf23d15eed37b8` (report `reports/helpers/p32-agent-30.md`, delivered 2026-12-30T14:47:19Z, status `delivered_cross_check_agrees`). Its conclusions agree with this register:

- Independent p77 re-scan on main is identical to baseline: 716 findings / 136 suppressed / 520 files, 137 blocker / 525 high / 54 medium; 9 sampled wave-5 branches keep blocker=137; best p35 reduces only fallback-glyph highs (716 to 675).
- p02 and p49 captures are original-build evidence (exe sha256 matches cache); p49 34/34 b64 shots and p02 32/32 curated PNGs verified; p14 and p51 are synthetic only; p52 is a 19-pair synthetic calibration matrix; p18 full-frame parity is 0/15 and 0/13 with UI near-match 2/15 and 3/13.
- UI textures 93/93 resolved, fonts 17/17, sounds 10/10, videos 4/4 via prepared_movies_manifest alias, 23/23 layout widgets present; open item WB_OverkillBonus has no widget tree (101 widget blueprints / 100 trees).
- q08 register counts are internally consistent but historical wave-4 (base c8edad6); main host ctest 141/141 passed; validate_repo --quick fails 2 pre-existing board/tasks.json tam06 hygiene checks; PS4 hardware remains 0/12 gates PASS (12 PENDING).

## 7. Hardware acceptance checklist (12 gates, all PENDING)

Reference: [`docs/ps4/release_signoff.md`](../docs/ps4/release_signoff.md); runbook: [`docs/ps4/device_testing.md`](../docs/ps4/device_testing.md); checklist template: [`docs/ps4/device_run_checklist.md`](../docs/ps4/device_run_checklist.md); evaluator: `scripts/ps4/device/device_run.py`.

Snapshot: **0 PASS / 12 PENDING / 0 FAIL**; preconditions **0/4 closed**; device evaluator subsystems **0/10 PASS, 10 PENDING**. No console or hardware run was performed in this audit; host-only tooling and emulator feasibility runs are not console evidence.

### 7.1 Preconditions (all PENDING)

- **`PRE-01` — PENDING** — Wire the game flow and device harness markers into the PS4 ELF (boot/title/UI/gameplay/search/scoring/Fam/EventScript plus ui_2d, audio, video, pad, saves, console_commands, cleanup markers).
  - Command/work: `implementation work: docs/ps4/runtime_entry.md section 6; docs/ps4/release_signoff.md rules`
  - Pass criteria: PS4 ELF drives real screens/gameplay rather than only the RuntimePorts black-frame shell, and emits every marker required by device_run.py.
- **`PRE-02` — PENDING** — Build PSBC .sb shaders and PS4 artifacts with GNM and Orbis FFmpeg enabled; stage shaders under /app0/assets/shaders.
  - Command/work: `bash scripts/ps4/ci/build-ps4-gnm.sh (Linux CI) and DG_RENDER_PS4_GNM=ON; DG_VIDEO_ENABLE_FFMPEG=ON DG_VIDEO_PS4_ORBIS=ON`
  - Pass criteria: 5 validated .sb shaders; dg_ps4_firstlight, dg_ps4_ui2d, drunken_goddess, dg_ps4_video_smoke and dg_ps4_probe build and published artifact SHA-256 matches SHA256SUMS.
- **`PRE-03` — PENDING** — Reconcile bundle lock drift, build the real payload bundle (uniform720) and package it in full mode.
  - Command/work: `python tools\assets\build_game_bundle.py --video-variant uniform720 --out build\assets\bundle_uniform720 --clean --check-determinism --json; PS4_PACKAGE_MODE=full PS4_BUNDLE_DIR=build\assets\bundle_uniform720 bash scripts/ps4/ci/build-ps4-full-package.sh`
  - Pass criteria: Full-mode package report shows pkg_validate OK, pkg_extract hashes verified, bundle within 2,684,354,560 B and PKG/ELF SHA-256 recorded.
- **`PRE-04` — PENDING** — Confirm the 22 CONFIRM console/environment items with the console owner (model, firmware, exploit entry, GoldHEN build, ports/auth, loader protocol, capture route) and prepare an evidence directory outside git.
  - Command/work: `python scripts\ps4\device\selftest.py; python scripts\ps4\device\ps4_probe.py <ps4-host> --ports 2121,9090,3232,744 --json`
  - Pass criteria: Offline selftest 90/90 passes; CONFIRM items recorded without secrets; expected ports reachable; evidence directory prepared outside git.

### 7.2 Hardware release gates

#### Gate 1 - `boot` — Boot / startup milestones — **PENDING**

- Device evaluator subsystem: `boot`
- Required evidence: logs/telemetry.log (or Klog fallback) passes telemetry_check.py --full-startup; the skeleton profile is acceptable only for early bring-up, not release sign-off.
- Pass criteria: Milestones process_start, platform_ready, package_ready, title_ready, interactive_ready, startup_complete present in order with consistent seq/delta_ms/t_ms, no FATAL and no over_budget or hard-cap violation (400/250/1500/700/3000 ms).

#### Gate 2 - `gnm_firstlight` — GNM first-light — **PENDING**

- Device evaluator subsystem: `gnm_firstlight`
- Required evidence: logs/firstlight.log with first-light: RESULT PASS + rejected=0; valid captures/gnm_firstlight.png; PSBC shaders staged.
- Pass criteria: first-light: frame N presented (... rejected=0) lines match --frames, final first-light: RESULT PASS, and the capture is valid PNG/JPG showing dark blue #102040 clear plus RGB triangle.

#### Gate 3 - `ui_2d` — 2D UI first render — **PENDING**

- Device evaluator subsystem: `ui_2d`
- Required evidence: ui_2d: RESULT PASS marker + valid captures/ui_2d.png; device UI harness wired.
- Pass criteria: logs contain ui_2d: RESULT PASS and a non-empty valid ui_2d.png capture showing rendered UI/text.

#### Gate 4 - `audio` — Audio output — **PENDING**

- Device evaluator subsystem: `audio`
- Required evidence: open=true running=true sampleRate=48000 channels=2 deviceErrors=0; 9 audio checks in runbook section 5.3.
- Pass criteria: Audio telemetry keys open=true running=true sampleRate=48000 channels=2 deviceErrors=0 are observed and all 9 audio checks in section 5.3 pass.

#### Gate 5 - `video` — Video playback — **PENDING**

- Device evaluator subsystem: `video`
- Required evidence: video: RESULT PASS + valid captures/video*; docs/ps4/video_backend.md section 7 checks complete.
- Pass criteria: logs contain video: RESULT PASS, valid video* captures exist, and section 7 checks (FFmpeg decode, VideoOut, color range, triple buffering, A/V sync, seek/pause/end, fail-closed) pass.

#### Gate 6 - `pad` — DualShock 4 input — **PENDING**

- Device evaluator subsystem: `pad`
- Required evidence: pad: RESULT PASS after physical mapping and deadzone checks.
- Pass criteria: logs contain pad: RESULT PASS covering buttons, sticks, triggers, deadzones, hold/repeat and reconnect behavior.

#### Gate 7 - `saves` — Saves — **PENDING**

- Device evaluator subsystem: `saves`
- Required evidence: saves: RESULT PASS after save/load round-trip and corrupt-save recovery on a confirmed PS4 save root.
- Pass criteria: logs contain saves: RESULT PASS; save root confirmed on console; round-trip and corruption recovery verified.

#### Gate 8 - `telemetry_fatal` — Telemetry and fatal path — **PENDING**

- Device evaluator subsystem: `telemetry_fatal`
- Required evidence: Clean telemetry (0 FATAL, budgets/memory within caps) + logs/fatal_injection.log containing [FATAL] crash: FATAL message=.
- Pass criteria: Telemetry parses with 0 FATAL records, MEMORY_TOTAL peak <= 2496 MiB and category caps, no milestone/frame budget violations, and fatal_injection.log contains [FATAL] crash: FATAL message=.

#### Gate 9 - `console_commands` — On-console CLI commands — **PENDING**

- Device evaluator subsystem: `console_commands`
- Required evidence: console_commands: RESULT PASS in logs/console_commands.log.
- Pass criteria: logs/console_commands.log records console_commands: RESULT PASS with all expected CLI behaviors observed on device.

#### Gate 10 - `cleanup` — Console and workstation cleanup — **PENDING**

- Device evaluator subsystem: `cleanup`
- Required evidence: cleanup: RESULT PASS in logs/cleanup.log; /data/pkg staging removed; XMB restored.
- Pass criteria: logs/cleanup.log records cleanup: RESULT PASS; /data/pkg staging is removed and the console returns to the XMB.

#### Gate 11 - `evidence_manifest` — Evidence manifest — **PENDING**

- Device evaluator subsystem: n/a (workflow gate)
- Required evidence: evidence_manifest.py <run-dir> --verify --json exits 0 on the final evidence tree.
- Pass criteria: Manifest creation succeeds and --verify exits 0 with no missing, extra or mismatched evidence files; raw evidence stays outside git.

#### Gate 12 - `workflow_evaluation` — Workflow evaluation — **PENDING**

- Device evaluator subsystem: n/a (workflow gate)
- Required evidence: device_run.py evaluate <run-dir> --json exits 0 (10/10 subsystems PASS, no failures, manifest OK).
- Pass criteria: evaluate exits 0 with all 10 device subsystems PASS and manifest OK; signoff --strict exits 0 and fills the release sign-off record without pending gates.

## 8. What must happen before release

1. **Integrate wave-5 branches into `main`** through the authorized integrator path and re-run this audit on the merged tree; the current base has no wave-5 merge.
2. **Drive the placeholder baseline to zero.** Clear the 44 main-gate blockers (16 placeholder UI blocks, 24 5x7 fallback, FFmpeg-off default, black-frame shell, GNM unwired, decode/rendering stubs) and ratchet the p77 baseline below 716 findings without suppressions.
3. **Replace clean-room gameplay.** Resolve the 65 main unresolved mechanics (plus 61 branch entries) and the `GAME-RULEHOOK` / `GAME-HYPOTHESIS` / `GAME-CLEANROOM-MARKER` findings with exe-backed logic.
4. **Prove original parity.** Ingest the p02/p49 original-build captures into a fresh-launch replay and drive p18 full-frame parity (currently 0/15, UI near-match 2/15; p22 0/10) toward passing; keep synthetic-only suites (p14/p51/p52) labeled as fixtures.
5. **Close delivery and packaging gaps.** Produce reports for `p16`/`p28`/`p30`/`p85`, deliver or de-scope `p20`/`p29`/`p34`, regenerate stale p53 UI artifacts, replace plan/metadata-only packaging (p84 PLAN_ONLY, p30 metadata) with a real bundle-v2 build and v2 PKG, and fix the pre-existing main hygiene failures in `tools/ci` / `board/tasks.json` so `validate_repo.py --quick` is green.
6. **Run the 12 hardware gates on a real PS4 console** (0 PASS now) with the 4 preconditions closed, then complete the sign-off record in `docs/ps4/release_signoff.md`.

## 9. Maintaining and verifying this register

```powershell
python tools\ci\check_release_gaps.py
python tools\ci\check_wave5_no_placeholders.py --root .
python -m json.tool analysis\release_gaps_wave5.json > $null
git diff --check
```

`tools/ci/check_release_gaps.py` still validates the historical q08 register and requires this document to retain the q08 anchors (all 15 subsystem IDs, all 4 statuses, the 66 q08 placeholder/unknown IDs, 4 preconditions, 12 gate headings and the `66`/`12`/`15`/`PENDING` tokens); those are preserved in the appendix below. Wave-5 counts and IDs live in `analysis/release_gaps_wave5.json` and the sections above.

---

# Appendix — q08 historical release gap register (wave 4, 2026-12-29)

> The following is the wave-4 q08 audit retained verbatim for history and for `tools/ci/check_release_gaps.py` anchor coverage. Its `implemented+pending hardware` statuses describe the superseded clean-room prototype, not the wave-5 real port. See sections 0–9 above and `analysis/release_gaps_wave5.json` for the current wave-5 verdict (15/15 `partial`, NOT_RELEASE_READY).

# Release readiness gap register and final PS4 acceptance checklist

> **HISTORICAL WAVE-4 AUDIT (task `q08`), retained for validator/evidence provenance.**
> This register audited the clean-room prototype on `main` at `c8edad6d8d31fed35eca24fefcb8597af090f761`
> on 2026-12-29. It is **not** a wave-5 audit and does **not** describe the wave-5 task branches.
> Current 2026-12-30 canonical status: [project_status.md](project_status.md) ·
> release reconciliation/commands: [RELEASE_NOTES.md](RELEASE_NOTES.md) · wave-5 plan:
> [real_port_plan.md](ps4/real_port_plan.md) · hardware gates (all 12 **PENDING**):
> [release_signoff.md](ps4/release_signoff.md). Wave-5 placeholder status is tracked separately
> by the branch-only `p77` baseline (716 genuine findings on that branch tree), not by this
> 66-item q08 register. `tools/ci/check_release_gaps.py` is kept passing as a historical
> consistency check only.

> **Task:** `q08` (agent-32) · **Audit date:** 2026-12-29 · **Base tree:** `origin/main` @ `c8edad6d8d31fed35eca24fefcb8597af090f761`
> **Machine-readable register:** [`analysis/release_gaps.json`](../analysis/release_gaps.json)
> **Release gates:** [`docs/ps4/release_signoff.md`](../docs/ps4/release_signoff.md) · [`docs/ps4/device_testing.md`](../docs/ps4/device_testing.md) · [`docs/ps4/device_run_checklist.md`](../docs/ps4/device_run_checklist.md) · [`scripts/ps4/device/README.md`](../scripts/ps4/device/README.md)

## 1. Readiness at a glance

This is the final feature-by-feature gap audit of the clean-room PS4 port of *Drunken Goddess Reflux* against the original Windows UE5.8 build evidence and all committed reports and analysis on `origin/main` at `c8edad6d8d31fed35eca24fefcb8597af090f761`. It is a readiness register, **not** a release approval: no physical PS4 console, OpenOrbis/OpenGNM runtime, PSBC shader build or real ~2.5 GiB reference payload was available in this Windows audit workspace.

**Bottom line:** none of the 15 subsystems is release-ready on PS4 today. `0` are `implemented+host-tested`, `4` are `implemented+pending hardware`, `11` are `partial`, and `0` are `missing`. The zero `implemented+host-tested` count is deliberate: every subsystem still has either an open functional gap/placeholder or an on-console acceptance check. All 12 hardware release gates are `PENDING`; none has ever passed on hardware.

### 1.1 Subsystem status counts

| Status | Count | Definition | Subsystems |
| --- | ---: | --- | --- |
| `implemented+host-tested` | 0 | Implemented and verified on host only; no known functional gap, but not release-ready without hardware validation. | (none) |
| `implemented+pending hardware` | 4 | Module implementation and host tests are complete; remaining work is PS4 integration and console validation, with no open functional logic or asset gap. | `localization_fonts`, `audio`, `input`, `telemetry` |
| `partial` | 11 | Implemented with passing host tests but with open functional gaps, placeholders, unresolved mechanics, missing assets or unverified external components/unwired core flows. | `boot_title`, `video`, `ui_screens`, `gameplay_rules`, `search`, `scoring_result`, `fam_tricks`, `eventscript_flows`, `saves_settings`, `renderer`, `packaging` |
| `missing` | 0 | Not implemented. | (none) |
| **Total** | **15** | | |

### 1.2 Gate and evidence counts

| Measure | Total | Pass / done | Pending / open |
| --- | ---: | ---: | ---: |
| Hardware release sign-off gates (`docs/ps4/release_signoff.md`) | 12 | 0 | 12 |
| Device-evaluator subsystems (`device_run.py`) | 10 | 0 | 10 |
| Hardware preconditions in this register | 4 | 0 | 4 |
| Explicit placeholders / unknowns in this register | 66 | — | 66 |

Placeholders/unknowns by kind: `placeholder` 13, `unknown` 26, `assumption` 5, `unwired` 9, `limitation` 5, `missing` 4, `drift` 4.

### 1.3 Board and repository snapshot

| Snapshot item | Value |
| --- | --- |
| Board tasks | 140 total · 138 done · 2 claimed (`b16`, `q08`) · 0 open |
| Committed task reports on `origin/main` | 137 `.md` reports (plus `repo/reports/tasks/d11-timing-report.txt`) |
| Task reports in the tree after adding `q08` | 138 `.md` reports |
| Committed `dg.asset-fragment/1` documents | 13 (`x01`–`x11`, `x10` uniform720 variant, and extra `x13` font atlas fragment) |
| `b16` state | Still claimed on the board with no pushed report; its gameplay state-machine questions remain open in `gameplay_rules`. |
| Evidence baseline | Audit basis is the c8edad6 tree plus committed reports, docs and analysis. q07 branch origin/agent-52/q07 (not merged into main) carries an updated project status; this register cites only paths present at c8edad6. |
| Workspace limitation | No physical PS4 console, OpenOrbis/OpenGNM runtime toolchain, PSBC build or real reference bundle payloads exist in this Windows workspace; all hardware and real-payload checks are PENDING. |

The original build was inspected only from `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK` and committed derived analysis; no iOS-port repository, code, report, asset or memory was used. Original game binaries/media are not committed.

### 1.4 Reference bundle snapshot (`uniform720`)

| Bundle field | Value |
| --- | --- |
| Build ID / video variant | `game-bundle-v1` / `uniform720` |
| Registry fragments | 11/11 present (0 gaps) |
| Entries | 2,633 |
| Payload / budget / headroom | 2,543,275,823 B / 2,684,354,560 B / 141,078,737 B |
| Packs / loose videos | 10 packs (2,424,889,454 B) + 85 loose videos (118,386,369 B) |
| Largest pack | `textures.dgpack` (1,064,824,576 B) |
| Action video variant | raw video 376,766,973 B; projected total 2,801,656,427 B, over budget by 117,301,867 B |

Reference metadata: [`analysis/bundle/manifest.json`](../analysis/bundle/manifest.json), [`analysis/bundle/budget_report.json`](../analysis/bundle/budget_report.json), [`reports/tasks/x12.md`](../reports/tasks/x12.md), [`docs/ps4/bundle_build.md`](../docs/ps4/bundle_build.md).
The bundle lock and budget report have known drift (section 6.2); no real reference payload has been packaged in full mode.

## 2. Scope, method and status vocabulary

**Method.** Every board-done task report on `origin/main`, the subsystem documentation, the generated analysis/manifests, the PS4 entry/ports sources, the release sign-off table and the device helper runbook were cross-checked. Two offline verification suites were run during this audit and are recorded in `reports/tasks/q08.md`: `python tools\ci\validate_repo.py --quick` (25 passed, 0 failed, 10 skipped; 35 checks, `RESULT: PASS`) and `python scripts\ps4\device\selftest.py` (90/90 checks passed). Offline tests prove only the host/offline tooling; they are **not** console evidence.

**Evidence rules.** Confirmed facts cite committed reports or files. Hypotheses and assumptions are listed explicitly in section 5 with a `kind` label. A feature is only `implemented+pending hardware` when its module implementation and host tests are complete and the remaining work is PS4 integration/console validation; open mechanics, placeholders, missing assets or unwired core gameplay flows make a subsystem `partial`.

**Status vocabulary:**

| Status | Meaning |
| --- | --- |
| `implemented+host-tested` | Implemented and verified on host only; no known functional gap, but not release-ready without hardware validation. |
| `implemented+pending hardware` | Module implementation and host tests are complete; remaining work is PS4 integration and console validation, with no open functional logic or asset gap. |
| `partial` | Implemented with passing host tests but with open functional gaps, placeholders, unresolved mechanics, missing assets or unverified external components/unwired core flows. |
| `missing` | Not implemented. |

## 3. Top blockers

### 1. `BLK-HW-01` — No physical PS4 console is available in the fleet; no on-console run has ever been executed.

- **Impact:** All 12 hardware release sign-off gates and all 10 device-evaluator subsystems are PENDING. Nothing may be signed off from offline selftests.
- **Unblock:** Execute the hardware acceptance checklist in docs/RELEASE_GAPS.md section 8 on a test kit (GoldHEN + FTP/payload/Klog capture) and archive the run evidence outside git.
- **Evidence:** [`docs/ps4/release_signoff.md`](../docs/ps4/release_signoff.md), [`docs/ps4/device_testing.md`](../docs/ps4/device_testing.md), [`reports/tasks/s15.md`](../reports/tasks/s15.md)

### 2. `BLK-ARCH-02` — The PS4 ELF is a service shell, not the game: Ps4RuntimePorts initializes platform/assets/persistence/renderer/audio/input/video and steps a black frame without driving boot/title/UI/gameplay/search/scoring/Fam/EventScript.

- **Impact:** Every gameplay-facing subsystem is only exercised by host builds (dg_runtime and module tests); the PS4 path has no UI/game content, and the r11 binding seam remains future work.
- **Unblock:** Wire the host runtime flow (boot slice, ScreenManager, gameplay session, EventScript router, fam runtime, video/audio cue controllers) into the PS4 entry and add the device harness markers required by q06.
- **Evidence:** [`src/ps4_app/ps4_runtime_ports.cpp`](../src/ps4_app/ps4_runtime_ports.cpp), [`reports/tasks/s12.md`](../reports/tasks/s12.md), [`docs/ps4/runtime_entry.md`](../docs/ps4/runtime_entry.md), [`reports/tasks/r11.md`](../reports/tasks/r11.md)

### 3. `BLK-REND-03` — PSBC shader binaries (.sb) are absent, DG_RENDER_PS4_GNM is OFF by default, no console frame has been presented, 3D rendering features and compressed texture GPU upload are missing.

- **Impact:** The gnm_firstlight and ui_2d gates cannot pass; 3D characters/models and GPU texture paths (including font atlas upload) have no implemented PS4 pipeline.
- **Unblock:** Build PSBC .sb via the s08 CI pipeline, stage under /app0/assets/shaders, enable DG_RENDER_PS4_GNM=ON, and run dg_ps4_firstlight on console; scope or implement 3D/compressed-texture work.
- **Evidence:** [`reports/tasks/s06.md`](../reports/tasks/s06.md), [`reports/tasks/s08.md`](../reports/tasks/s08.md), [`docs/rendering/features.md`](../docs/rendering/features.md), [`scripts/ps4/ci/build-ps4-runtime.sh`](../scripts/ps4/ci/build-ps4-runtime.sh)

### 4. `BLK-VID-04` — Real Orbis FFmpeg decode and VideoOut presentation are unproven; the host decode hook is a stub by default and s10 dg_ps4_video_smoke (DGOD00004) was never cross-compiled, packaged or run.

- **Impact:** The video gate is PENDING; the PS4 app video service stays idle without a packaged prepared-movie manifest, and color range, triple buffering and A/V sync remain assumptions.
- **Unblock:** Build with DG_VIDEO_ENABLE_FFMPEG=ON and DG_VIDEO_PS4_ORBIS=ON, wire uploader into the app entry, then run the video smoke and section 7 checks on console.
- **Evidence:** [`reports/tasks/s05.md`](../reports/tasks/s05.md), [`reports/tasks/s10.md`](../reports/tasks/s10.md), [`docs/ps4/video_backend.md`](../docs/ps4/video_backend.md), [`docs/ps4/device_testing.md`](../docs/ps4/device_testing.md)

### 5. `BLK-PKG-05` — Full packaging with the real ~2.5 GiB payload has never run, hosted build-ps4.yml jobs were never observed, and reference bundle metadata has lock drift (x10/x11 plus stale overlay resolution).

- **Impact:** There is no verified real release PKG artifact or SHA-256; the action video variant is over budget by 117,301,867 B and only the uniform720 variant fits.
- **Unblock:** Reconcile bundle_lock/budget_report, build the real bundle, run full-mode packaging in CI, publish artifacts and SHA256SUMS, then install/launch the PKG on console.
- **Evidence:** [`reports/tasks/x12.md`](../reports/tasks/x12.md), [`reports/tasks/s14.md`](../reports/tasks/s14.md), [`analysis/bundle/bundle_lock.json`](../analysis/bundle/bundle_lock.json), [`analysis/bundle/budget_report.json`](../analysis/bundle/budget_report.json)

### 6. `BLK-GAME-06` — Gameplay, search, scoring, Fam and EventScript logic still carry unresolved mechanics and unknown command classes isolated behind hooks/diagnostics.

- **Impact:** g01 U01-U24, g02 H1-H10 + U01-U20, g03 U01-U21, 20 Fam manifest gaps, 4 generic-unknown EventScript commands (17 exports), missing CS_EVENT_060_00 and b16 open state-machine questions leave native behavior unconfirmed.
- **Unblock:** Work the per-report next-investigation tables (native disassembly / typed cooked payload probes) or explicitly accept documented reference fallbacks; complete b16.
- **Evidence:** [`reports/tasks/g01.md`](../reports/tasks/g01.md), [`reports/tasks/g02.md`](../reports/tasks/g02.md), [`reports/tasks/g03.md`](../reports/tasks/g03.md), [`reports/tasks/g04.md`](../reports/tasks/g04.md), [`reports/tasks/r27.md`](../reports/tasks/r27.md), [`reports/tasks/r02.md`](../reports/tasks/r02.md)

### 7. `BLK-UI-07` — UI and data layers rely on placeholders and unknown items: placeholder image blocks, 5x7 fallback glyphs, placeholder/empty widgets, 19 r13 unknown items and missing x07 navigation rules.

- **Impact:** Screens can run headlessly on host but do not represent final visuals/flow; UI and localization visual acceptance cannot be claimed.
- **Unblock:** Replace placeholder brushes/glyphs/widgets with decoded assets and atlas/GNM draws, resolve r13/r17 items, and wire the UI harness on PS4 for the ui_2d gate.
- **Evidence:** [`reports/tasks/r06.md`](../reports/tasks/r06.md), [`reports/tasks/r13.md`](../reports/tasks/r13.md), [`reports/tasks/r17.md`](../reports/tasks/r17.md)

### 8. `BLK-DEV-08` — Device harness markers are not emitted by the PS4 ELF, device_testing.md status text is stale, and telemetry budgets/memory caps and save paths are [ASSUMED] unvalidated values.

- **Impact:** Even with hardware, the automated evaluator would stay PENDING for ui_2d/audio/video/pad/saves/console_commands/cleanup until markers are wired; doc drift can mislead the console operator.
- **Unblock:** Wire the markers, reconcile device_testing.md with s12 runtime_facade/Ps4RuntimePorts, and validate telemetry budgets and PS4 paths during the console run.
- **Evidence:** [`docs/ps4/release_signoff.md`](../docs/ps4/release_signoff.md), [`docs/ps4/device_testing.md`](../docs/ps4/device_testing.md), [`docs/architecture/telemetry.md`](../docs/architecture/telemetry.md), [`reports/tasks/s12.md`](../reports/tasks/s12.md)

## 4. Subsystem gap register

The 15 subsystems below are the full audit scope named in the `q08` brief. Each entry states the honest status, evidence, verified host/offline results, exact remaining acceptance checks and links to its placeholder/unknown records (detailed in section 5).

### 4.1 `boot_title` — Boot / title — **partial**

Boot state machine (g06/b18) and host boot-to-title slices (r01/r12/r11) are implemented and host-tested; the PS4 ELF runs a RuntimeFacade service shell that emits startup milestones and a black frame but does not drive the boot notice/logo/title flow or install the r11 host shell.

**Evidence:** [`reports/tasks/g06.md`](../reports/tasks/g06.md), [`reports/tasks/b18.md`](../reports/tasks/b18.md), [`reports/tasks/r01.md`](../reports/tasks/r01.md), [`reports/tasks/r12.md`](../reports/tasks/r12.md), [`reports/tasks/r11.md`](../reports/tasks/r11.md), [`reports/tasks/s12.md`](../reports/tasks/s12.md), [`docs/gameplay/boot_state_machine.md`](../docs/gameplay/boot_state_machine.md), [`docs/ps4/runtime_entry.md`](../docs/ps4/runtime_entry.md), [`src/ps4_app/ps4_runtime_ports.cpp`](../src/ps4_app/ps4_runtime_ports.cpp), [`src/ps4_app/runtime_facade.cpp`](../src/ps4_app/runtime_facade.cpp)

**Host / offline verified:**

- g06 boot state machine: 46/46 host tests (boot_checks, optional splash, loading, first-run language select, notice, logo movie, title).
- b18 resolved u1/u3 (notice keys SYS_ATTENTION_010/020, WB_Boot 0.5/4.5/0.5 s timeline, logo culture en/ja/zh-Hans, 40.541667 s fallback) and narrowed u2/u4-u7.
- r12 real-data boot-to-title slice: 12/12 tests, 2,482 ticks, 12/12 assets loaded, beta golden 319 keys verified.
- r11 host shell dg_runtime: 17/17 app tests and 132/132 CTest at delivery; r01 vertical slice 39/39 CTest.
- s12 PS4 ELF (4,033,832 B, 118 named imports / 0 unresolved, 28/28 pkg_validate) drives RuntimeFacade through all six milestones (inside s12's locally built ELF).

**Remaining acceptance checks:**

1. Wire the boot notice/logo/title flow (r12 boot slice or r11 dg_runtime session) into the PS4 entry and replace the black-frame RuntimePorts shell.
2. On a test kit run the boot gate with --full-startup: telemetry_check.py <run-dir>/logs/telemetry.log --full-startup --json must confirm process_start -> platform_ready -> package_ready -> title_ready -> interactive_ready -> startup_complete in order within hard caps 400/250/1500/700/3000 ms.
3. Capture the boot notice and title screen on console and tie the title capture to the ui_2d gate evidence.
4. Confirm boot CDO timing defaults (u2) and system-slot storage keys (u4) on hardware or explicitly accept the documented clean-room defaults.

**Placeholder/unknown records:** `BOOT-01`, `BOOT-02`, `BOOT-03`, `BOOT-04`, `BOOT-05` (5 items; see section 5).

### 4.2 `localization_fonts` — Localization / fonts — **implemented+pending hardware**

The 15-language localization dataset, formatter/Localizer, 75 font stack plans and the x13 pre-baked glyph atlas are implemented and host-tested; on-console atlas upload and glyph rendering are unverified and the PS4 ELF does not instantiate the text/UI path.

**Evidence:** [`reports/tasks/x04.md`](../reports/tasks/x04.md), [`reports/tasks/x13.md`](../reports/tasks/x13.md), [`reports/tasks/r05.md`](../reports/tasks/r05.md), [`reports/tasks/r22.md`](../reports/tasks/r22.md), [`docs/text/localization.md`](../docs/text/localization.md), [`docs/text/loc_ui_runtime.md`](../docs/text/loc_ui_runtime.md), [`docs/ui/font_atlas.md`](../docs/ui/font_atlas.md), [`docs/ui/fonts.md`](../docs/ui/fonts.md), [`analysis/text/loc_ui_integration_report.json`](../analysis/text/loc_ui_integration_report.json), [`analysis/fonts/font_atlas_manifest.json`](../analysis/fonts/font_atlas_manifest.json)

**Host / offline verified:**

- r22 loc_ui integration: 8,456 checks / 0 failures; r22 report records report all_ok=true with 9/9 checks (committed report 233,367 B, sha256 5214ea5c...).
- 1,447 keys / 21,705 values; 3 keys carry 45 positional placeholders, 0 syntax errors, 0 mismatches; 0 missing/fallback lookups across compiled data.
- 75 font stack plans (5 roles x 15 languages); whole-dataset glyph audit 0 missing across 11,538 codepoint checks.
- x13 atlas: 47 pages, 49,283,072 B, 92,157 glyph records, 16,064/16,064 required glyphs baked, 30 unbaked codepoints, 16 faces baked / 2 unbaked.

**Remaining acceptance checks:**

1. Package and stage the 47 x13 atlas pages for the PS4 text renderer and verify texture upload and glyph rendering on console through the ui_2d gate.
2. Render representative en/ja/zh-Hans and Thai/fallback samples (e.g. U+0E3F) on console and confirm replacement/missing-box behavior.
3. Verify first-run language selection, saved-language seeding and runtime language switching on console.

**Placeholder/unknown records:** `LOC-01`, `LOC-02`, `LOC-03`, `LOC-04` (4 items; see section 5).

### 4.3 `audio` — Audio cues / mix — **implemented+pending hardware**

Audio conversion (890 entries), cue manifest (100 cues), offline mixer/AudioService/CueController and the PS4 sceAudioOut runtime/thread/clock pump are implemented and host-tested; the PS4 ELF opens Ps4AudioRuntime, but no console audio check has run and the device audio marker is not wired.

**Evidence:** [`reports/tasks/x02.md`](../reports/tasks/x02.md), [`reports/tasks/g05.md`](../reports/tasks/g05.md), [`reports/tasks/r20.md`](../reports/tasks/r20.md), [`reports/tasks/s02.md`](../reports/tasks/s02.md), [`reports/tasks/s11.md`](../reports/tasks/s11.md), [`reports/tasks/s12.md`](../reports/tasks/s12.md), [`docs/audio/audio_service.md`](../docs/audio/audio_service.md), [`docs/audio/ps4_audio_runtime.md`](../docs/audio/ps4_audio_runtime.md), [`docs/ps4/audio_backend.md`](../docs/ps4/audio_backend.md), [`docs/audio/PS4_AUDIO_BACKEND.md`](../docs/audio/PS4_AUDIO_BACKEND.md), [`data/audio/audio_cue_manifest.json`](../data/audio/audio_cue_manifest.json), [`data/audio/audio_catalog.json`](../data/audio/audio_catalog.json), [`analysis/audio/audio_fragment.json`](../analysis/audio/audio_fragment.json)

**Host / offline verified:**

- x02 converted 890/890 audio entries (audio_fragment.json); catalog: 890 entries, 73 stream, 817 on-demand, 988,820,236 raw bytes.
- g05 cue controller: 100 cues (5 SC + 95 CS), 17/17 tests / 6,351 checks.
- r20 AudioService: 12 suites / 3,265 checks, 0 unexplained missing IDs.
- s02 sceAudioOut backend 10/10 tests / 26,867 checks; s11 PS4 audio runtime 10 suites / 5,730 checks; s12 opens Ps4AudioRuntime (48 kHz stereo, 64 voices) in the PS4 ELF.

**Remaining acceptance checks:**

1. Complete the 9 console audio checks in docs/ps4/device_testing.md section 5.3 (48 kHz stereo tone, open/start keys, pause/resume/seek, mute/gain, hardware volume, stop/drain/restart x10, cue queue, A/V clock observer, 10 min stress).
2. Emit and capture the audio gate evidence: open=true running=true sampleRate=48000 channels=2 deviceErrors=0.
3. Drive BGM/SE/Voice cues through the wired PS4 game loop and confirm ducking, voice limits and missing-asset counters.

**Placeholder/unknown records:** `AUD-01`, `AUD-02`, `AUD-03`, `AUD-04` (4 items; see section 5).

### 4.4 `video` — Video — **partial**

Host video runtime, A/V sync runtime, PS4 presenter/bridge/GNM flip queue and the 85-movie prepared pack exist and are host-tested with synthetic clips; the host decode hook is a stub by default, real Orbis FFmpeg decode/VideoOut playback is unproven, and the s10 video smoke was never built or run on console.

**Evidence:** [`reports/tasks/r21.md`](../reports/tasks/r21.md), [`reports/tasks/r25.md`](../reports/tasks/r25.md), [`reports/tasks/s05.md`](../reports/tasks/s05.md), [`reports/tasks/s10.md`](../reports/tasks/s10.md), [`reports/tasks/x10.md`](../reports/tasks/x10.md), [`reports/tasks/e10.md`](../reports/tasks/e10.md), [`docs/ps4/video_backend.md`](../docs/ps4/video_backend.md), [`docs/ps4/video_presenter.md`](../docs/ps4/video_presenter.md), [`docs/ps4/movie_preparation.md`](../docs/ps4/movie_preparation.md), [`docs/architecture/video_runtime.md`](../docs/architecture/video_runtime.md), [`docs/architecture/avsync.md`](../docs/architecture/avsync.md), [`analysis/video/video_fragment_uniform720.json`](../analysis/video/video_fragment_uniform720.json), [`analysis/video/extracted_manifest.json`](../analysis/video/extracted_manifest.json)

**Host / offline verified:**

- r21 video runtime: 4,238 checks / 0 failures against the 85-movie prepared manifest; 94/94 CTest at delivery.
- r25 A/V sync and presentation scheduler runtime integration tests pass on host.
- s10 PS4 presenter, bridge and 3-target GNM flip queue plus RGBA8/YUV420p/NV12 conversion host-tested; report records 4 targeted binaries green and host CTest 133/133.
- x10 prepared 85 movies: uniform720 variant 118,386,369 B fits the budget; action variant 376,766,973 B is over budget.

**Remaining acceptance checks:**

1. Build the real Orbis FFmpeg decode path with DG_VIDEO_ENABLE_FFMPEG=ON and DG_VIDEO_PS4_ORBIS=ON, wire Ps4VideoOutUploader/Ps4VideoDecodeSource into the app entry, and complete docs/ps4/video_backend.md section 7.
2. Cross-compile, package and run dg_ps4_video_smoke (DGOD00004) on console; capture the video marker and valid video* captures for the video gate.
3. Verify 720p H.264 baseline/high decode, color range (A8B8G8R8_SRGB / 0x80000000), triple-buffer flip timing at 24/30/60 fps, audio clock sync, pause/seek/end hold and fail-closed paths on console.
4. Freeze all 85 prepared movies in the uniform720 variant and confirm packaged playback with audio sync on console.

**Placeholder/unknown records:** `VID-01`, `VID-02`, `VID-03`, `VID-04`, `VID-05` (5 items; see section 5).

### 4.5 `ui_screens` — UI screens — **partial**

The data-driven UI layout/screen runtime, extracted layouts, navigation and settings/pause menus are implemented and host-tested; image/text/widget placeholders remain, 19 r13 unknown items and missing x07 navigation rules are open, and PS4 UI rendering/marker wiring does not exist.

**Evidence:** [`reports/tasks/r06.md`](../reports/tasks/r06.md), [`reports/tasks/r13.md`](../reports/tasks/r13.md), [`reports/tasks/r17.md`](../reports/tasks/r17.md), [`reports/tasks/r23.md`](../reports/tasks/r23.md), [`reports/tasks/x07.md`](../reports/tasks/x07.md), [`reports/tasks/b06.md`](../reports/tasks/b06.md), [`docs/architecture/ui_runtime.md`](../docs/architecture/ui_runtime.md), [`docs/architecture/ui_screens.md`](../docs/architecture/ui_screens.md), [`docs/ui/settings_pause_ui.md`](../docs/ui/settings_pause_ui.md), [`docs/formats/ui_runtime_bundle.md`](../docs/formats/ui_runtime_bundle.md), [`analysis/ui/ui_fragment.json`](../analysis/ui/ui_fragment.json)

**Host / offline verified:**

- r06 layout/screen runtime: 14 new tests (dg_ui_tests 45/45 at delivery), extracted catalog screens and 960x540 title golden; sample render visited 54 nodes, 12 text blocks, 14 placeholders.
- r13 screen manager/navigation: 58/58 dg_ui_tests after r13 (11 r13 tests), 19 documented unknown items, 326 resolved bindings and 2 missing_text_key.
- r23 settings/pause UI: 15/15 tests; 15 PS4-editable settings options and pause-menu flow.
- x07 compiled 1 UI layouts fragment; r06/r13 consume extracted layouts and localized labels.

**Remaining acceptance checks:**

1. Wire ScreenManager and ScreenRenderer/dg_ui rendering into the PS4 ELF and capture ui_2d: RESULT PASS plus a valid captures/ui_2d.png for the ui_2d gate.
2. Replace placeholder image blocks, 5x7 fallback glyphs and flat Slider/ProgressBar/BackgroundBlur approximations with decoded textures/atlas/GNM draws, or record accepted visual gaps.
3. Resolve the r13 19 unknown items and missing x07 navigation rules; resolve r17 placeholder widgets/UI conventions and choose the result-screen composition flow.
4. Verify settings/pause menus and language selection navigation on console.

**Placeholder/unknown records:** `UI-01`, `UI-02`, `UI-03`, `UI-04`, `UI-05` (5 items; see section 5).

### 4.6 `gameplay_rules` — Gameplay rules — **partial**

Bar/drink/skill-item rules, loader, runtime adapter and session controller are implemented and host-tested; 24 unresolved mechanics (U01-U24) are isolated behind RuleHooks, session hypotheses Q1-Q8 and Q7/G13 remain unwired, b16 is still claimed on the board, and gameplay is not wired into the PS4 ELF.

**Evidence:** [`reports/tasks/g01.md`](../reports/tasks/g01.md), [`reports/tasks/r03.md`](../reports/tasks/r03.md), [`reports/tasks/r16.md`](../reports/tasks/r16.md), [`reports/tasks/r15.md`](../reports/tasks/r15.md), [`reports/tasks/b05.md`](../reports/tasks/b05.md), [`docs/gameplay/bar_runtime.md`](../docs/gameplay/bar_runtime.md), [`docs/gameplay/state_machine.md`](../docs/gameplay/state_machine.md), [`docs/gameplay/session_controller.md`](../docs/gameplay/session_controller.md), [`docs/formats/gameplay_data.md`](../docs/formats/gameplay_data.md), [`analysis/gameplay/state_machine.json`](../analysis/gameplay/state_machine.json), [`data/gameplay/r03_bundle.json`](../data/gameplay/r03_bundle.json), [`data/gameplay/bar_rules.json`](../data/gameplay/bar_rules.json)

**Host / offline verified:**

- g01 bar/drink/skill rules: 15/15 tests, 14 event rule IDs, unresolved U01-U24 + T01-T27 evidence tables; host CTest 62/62 at delivery.
- r03 data loader/rules: 22 test functions across 3 executables (json 6/6, loader 7/7, rules 9/9), CTest 65/65 at delivery.
- r16 runtime adapter: 7/7 tests; preserves g01 RuleHooks and unresolved propagation.
- r15 session controller: 28/28 tests; Q1-Q8 policies isolated.

**Remaining acceptance checks:**

1. Resolve or explicitly accept g01 U01-U24 using the next-investigation steps in reports/tasks/g01.md (strong/weak classification U01, rank parameter U15/U22, deck pattern, skill outcome rolls, etc.).
2. Complete b16 main state-machine questions and wire Q7/G13; confirm hypothesized transitions T06/T08/T19/T29/G09/G13 and mixed T10/T23/T24/T25/T27.
3. Wire gameplay rules/session controller into the PS4 ELF and complete a full bar round and state-machine flow on console with telemetry.
4. Confirm Fam rule 0010 localization/abilities handling and legacy disabled skill placeholder policy.

**Placeholder/unknown records:** `GAME-01`, `GAME-02`, `GAME-03`, `GAME-04` (4 items; see section 5).

### 4.7 `search` — Search — **partial**

Search/collection rules and runtime integration are implemented and host-tested; 21 unresolved mechanics (U01-U21), unresolved Base FText placeholders, missing CS_EVENT_060_00 and T_SRS_G_NoGradient and unconfirmed native policies remain, with no PS4 wiring.

**Evidence:** [`reports/tasks/g03.md`](../reports/tasks/g03.md), [`reports/tasks/r18.md`](../reports/tasks/r18.md), [`reports/tasks/b10.md`](../reports/tasks/b10.md), [`docs/gameplay/search_runtime.md`](../docs/gameplay/search_runtime.md), [`docs/gameplay/search_mode.md`](../docs/gameplay/search_mode.md), [`analysis/gameplay/search_mode.json`](../analysis/gameplay/search_mode.json)

**Host / offline verified:**

- g03 search/collection rules: 22/22 tests, 33 evidence rule IDs and U01-U21 unresolved table.
- r18 search runtime: 11/11 tests; AwardSoul/profile persistence and stool/bar flow adapters host-tested.
- g03/r18 default hooks and documented policy defaults are deterministic on host.

**Remaining acceptance checks:**

1. Resolve or explicitly accept g03 U01-U21 and the r18 host policies for assignment generation/validation and persistence.
2. Resolve missing CS_EVENT_060_00 and T_SRS_G_NoGradient, or document the fallback/EventScriptMissing behavior.
3. Confirm native assignment RNG/fields and soul/owned persistence on console.
4. Wire search runtime into the PS4 ELF and exercise a search flow on console.

**Placeholder/unknown records:** `SEARCH-01`, `SEARCH-02`, `SEARCH-03`, `SEARCH-04` (4 items; see section 5).

### 4.8 `scoring_result` — Scoring / result — **partial**

Scoring, difficulty and result-screen logic plus the UI adapter are implemented and host-tested; hypotheses H1-H10 and unresolved mechanics U01-U20 remain hook-isolated, result UI uses placeholder widgets/unconfirmed conventions, and there is no PS4 wiring.

**Evidence:** [`reports/tasks/g02.md`](../reports/tasks/g02.md), [`reports/tasks/r17.md`](../reports/tasks/r17.md), [`reports/tasks/b14.md`](../reports/tasks/b14.md), [`docs/gameplay/scoring.md`](../docs/gameplay/scoring.md), [`analysis/gameplay/scoring.json`](../analysis/gameplay/scoring.json), [`data/gameplay/scoring.json`](../data/gameplay/scoring.json), [`src/gameplay/scoring_data.inc`](../src/gameplay/scoring_data.inc)

**Host / offline verified:**

- g02 scoring: 17/17 tests, 60 evidence rule IDs, H1-H10 hypotheses and U01-U20 unresolved table; generated scoring_data.inc verified.
- r17 scoring UI adapter: 11/11 tests with 20 locked FNV-1a hashes; CTest 116/116 at delivery.

**Remaining acceptance checks:**

1. Resolve or explicitly accept g02 hypotheses H1-H10 and unresolved mechanics U01-U20 via the next-investigation steps.
2. Resolve WB_OverkillBonus empty/placeholder widgets, WB_Choise/HandCheckButton placeholder and U09/H8 deck bonus presentation.
3. Decide result-screen composition (WB_GameOver + WB_Choise vs WB_Ending) and confirm adapter UI conventions on console.
4. Wire scoring/result UI adapter into the PS4 ELF and verify a full game-over/ending result flow on console.

**Placeholder/unknown records:** `SCORE-01`, `SCORE-02`, `SCORE-03`, `SCORE-04` (4 items; see section 5).

### 4.9 `fam_tricks` — Fam / tricks — **partial**

Fam data, runtime, sequence player and integration are implemented and host-tested; 20 manifest gaps remain, the FamTrickCutIn Value condition is missing, media loop defaults are unresolved, 3D rendering is absent, and Fam is not wired into the PS4 ELF.

**Evidence:** [`reports/tasks/g04.md`](../reports/tasks/g04.md), [`reports/tasks/r19.md`](../reports/tasks/r19.md), [`reports/tasks/b11.md`](../reports/tasks/b11.md), [`reports/tasks/b17.md`](../reports/tasks/b17.md), [`reports/tasks/x08.md`](../reports/tasks/x08.md), [`docs/gameplay/fam_runtime.md`](../docs/gameplay/fam_runtime.md), [`analysis/gameplay/fam_runtime_manifest.json`](../analysis/gameplay/fam_runtime_manifest.json), [`analysis/gameplay/fam_animations.json`](../analysis/gameplay/fam_animations.json)

**Host / offline verified:**

- g04 Fam runtime: 15/15 tests; CTest 83/83 at delivery.
- r19 Fam integration: CTest 127/127 at delivery; manifest union 786 packages, 29 trick assets, 72 animation DAs (62 media-backed, 10 flipbook-backed), 126 scripts.
- x08 model/materials metadata fragment (354 entries) exists for data reference only; no 3D renderer path consumes it on PS4.

**Remaining acceptance checks:**

1. Resolve or explicitly accept the 20 fam_runtime_manifest gaps and the missing FamTrickCutIn.Value condition.
2. Implement 3D model/cut-in rendering or formally scope Fam visuals to flipbook/media-based 2D presentation.
3. Wire Fam runtime/sequences into the PS4 ELF and verify animations, tricks and cut-ins on console.

**Placeholder/unknown records:** `FAM-01`, `FAM-02`, `FAM-03`, `FAM-04` (4 items; see section 5).

### 4.10 `eventscript_flows` — EventScript flows — **partial**

The EventScript decoder/VM, condition providers, event router and typed command handlers are implemented and host-tested; 4 Blueprint command classes remain generic unknown (17 exports), one RunScript target CS_EVENT_060_00 is missing, and flows are not wired into the PS4 ELF.

**Evidence:** [`reports/tasks/r02.md`](../reports/tasks/r02.md), [`reports/tasks/r27.md`](../reports/tasks/r27.md), [`reports/tasks/r14.md`](../reports/tasks/r14.md), [`reports/tasks/b04.md`](../reports/tasks/b04.md), [`reports/tasks/x06.md`](../reports/tasks/x06.md), [`docs/gameplay/story_bundle.md`](../docs/gameplay/story_bundle.md), [`analysis/gameplay/story_bundle.json`](../analysis/gameplay/story_bundle.json), [`analysis/gameplay/story_index.json`](../analysis/gameplay/story_index.json), [`analysis/gameplay/event_command_handlers.json`](../analysis/gameplay/event_command_handlers.json)

**Host / offline verified:**

- r02 decoder/VM: 126/126 scripts decoded, 215/215 classes in schema, 0 unknown payloads/classes, 45/45 CTest with MinGW C++17/C++20 and Clang C++20.
- r14 event runtime/router: 17 tests; 158 event kinds mapped, generic commands classified unknown/unrouted.
- r27 typed handlers: 132/173 command classes specialized (128 typed + 4 explicit generic unknown), 165 typed-event + 4 silent-control classes, 285 field descriptors; CTest 86/86.

**Remaining acceptance checks:**

1. Resolve or explicitly accept the 4 generic-unknown Blueprint command classes (17 exports: AddCoinBattleWin, HideCoinUI, HideSelectGlassGuide, ShowSelectGlassGuide).
2. Resolve the missing RunScript target CS_EVENT_060_00 referenced by CS_Serach_ConfirmFinishSearch export 44.
3. Wire the EventScript VM/router into the PS4 ELF and execute representative story/title/menu flows on console.

**Placeholder/unknown records:** `EVT-01`, `EVT-02`, `EVT-03`, `EVT-04` (4 items; see section 5).

### 4.11 `saves_settings` — Saves / settings — **partial**

Save schema/model, settings/pause UI, persistence service and boot migrations are implemented and host-tested; native save layout still has documented hypotheses/unknown files, legacy untyped slot JSON migration is intentionally absent, and PS4 save-root behavior is unvalidated.

**Evidence:** [`reports/tasks/r04.md`](../reports/tasks/r04.md), [`reports/tasks/r23.md`](../reports/tasks/r23.md), [`reports/tasks/r28.md`](../reports/tasks/r28.md), [`reports/tasks/b08.md`](../reports/tasks/b08.md), [`reports/tasks/b20.md`](../reports/tasks/b20.md), [`docs/architecture/persistence.md`](../docs/architecture/persistence.md), [`docs/architecture/persistence_service.md`](../docs/architecture/persistence_service.md), [`docs/architecture/save_schema_evidence.md`](../docs/architecture/save_schema_evidence.md), [`docs/gameplay/save_schema.md`](../docs/gameplay/save_schema.md), [`docs/ui/settings_pause_ui.md`](../docs/ui/settings_pause_ui.md), [`analysis/gameplay/save_schema.json`](../analysis/gameplay/save_schema.json), [`analysis/gameplay/b20_token_evidence.json`](../analysis/gameplay/b20_token_evidence.json)

**Host / offline verified:**

- r04 save/settings schema/model: 30 tests / 1,106 checks in both normal and PS4-sim binaries.
- r23 settings/pause UI: 15/15 tests, 15 PS4-editable settings options.
- r28 persistence/settings service: 25/25 dg_persistence tests; full CTest 88/88 at delivery; tool suite 30 tests / 1,106 checks.
- b20 token evidence: 17 required / 22 not required / 0 unknown save tokens; 39 b08 transient tokens analyzed.

**Remaining acceptance checks:**

1. On console confirm the PS4 save root/path composition, save/load round-trip, first-run defaults and corrupt-save quarantine/backup recovery; emit saves: RESULT PASS for the saves gate.
2. Resolve or explicitly accept native schema unknowns (AchievementPending_EOS.sav, BCS_SystemSaveGame layout, BCS_SearchSaveState/SearchSavedRabbitAssignment fields, keyMappings/keySwaps, settings bounds/defaults).
3. Implement legacy untyped slot JSON migration or formally drop it with a clean version cutover.
4. Verify settings/pause UI edits persist and reload on console.

**Placeholder/unknown records:** `SAVE-01`, `SAVE-02`, `SAVE-03`, `SAVE-04`, `SAVE-05` (5 items; see section 5).

### 4.12 `input` — Input — **implemented+pending hardware**

The input abstraction, replay/regression harness, PS4 scePad backend and runtime input integration are implemented and host-tested, and the PS4 ELF creates and polls make_ps4_runtime_input; physical DS4 mapping/deadzone checks and the pad marker await console, and the replay corpus only has a built-in placeholder scenario.

**Evidence:** [`reports/tasks/s04.md`](../reports/tasks/s04.md), [`reports/tasks/r26.md`](../reports/tasks/r26.md), [`reports/tasks/r07.md`](../reports/tasks/r07.md), [`reports/tasks/r24.md`](../reports/tasks/r24.md), [`reports/tasks/s03.md`](../reports/tasks/s03.md), [`reports/tasks/s12.md`](../reports/tasks/s12.md), [`docs/input_architecture.md`](../docs/input_architecture.md), [`docs/input_ps4_hookup.md`](../docs/input_ps4_hookup.md), [`docs/input_runtime_hook.md`](../docs/input_runtime_hook.md), [`docs/ps4/input_ps4.md`](../docs/ps4/input_ps4.md), [`analysis/input/input_map.json`](../analysis/input/input_map.json), [`analysis/input/ps4_mapping.json`](../analysis/input/ps4_mapping.json), [`src/platform/window_ps4.cpp`](../src/platform/window_ps4.cpp)

**Host / offline verified:**

- s04 PS4 input backend: 52 tests / 2,230 checks with host fakes.
- r26 PS4 input integration: 72 tests / 2,698 checks with host fake/stub.
- r07/r24 replay harness: deterministic placeholder_demo (33 frames, 54 events, trace hash 9effc228...); codec/validation tests pass.
- s12 PS4 ELF calls make_ps4_runtime_input and polls input each frame.

**Remaining acceptance checks:**

1. On console confirm physical DualShock 4 mapping, deadzones, hold/repeat behavior and reconnect flow; emit pad: RESULT PASS for the pad gate.
2. Confirm user-service selection/login behavior on console; vibration/light-bar remain optional and outside required acceptance.
3. Expand the replay corpus beyond placeholder_demo and wire window_ps4.cpp pad/system events if a windowed PS4 backend is used.

**Placeholder/unknown records:** `INPUT-01`, `INPUT-02`, `INPUT-03`, `INPUT-04` (4 items; see section 5).

### 4.13 `renderer` — Renderer — **partial**

Software/null renderers, GNM backend/device code, PSBC shader build pipeline and presenter integration exist and pass host/build tests; PSBC .sb binaries are absent locally, GNM is OFF by default, 3D features and compressed texture upload are missing, window_ps4 remains a stub and no frame has rendered on console.

**Evidence:** [`reports/tasks/s06.md`](../reports/tasks/s06.md), [`reports/tasks/s08.md`](../reports/tasks/s08.md), [`reports/tasks/s10.md`](../reports/tasks/s10.md), [`reports/tasks/d04.md`](../reports/tasks/d04.md), [`reports/tasks/e09.md`](../reports/tasks/e09.md), [`reports/tasks/x01.md`](../reports/tasks/x01.md), [`docs/architecture/renderer.md`](../docs/architecture/renderer.md), [`docs/ps4/renderer_plan.md`](../docs/ps4/renderer_plan.md), [`docs/rendering/features.md`](../docs/rendering/features.md), [`docs/rendering/texture_pipeline.md`](../docs/rendering/texture_pipeline.md), [`docs/ps4/shaders.md`](../docs/ps4/shaders.md), [`src/render/CMakeLists.txt`](../src/render/CMakeLists.txt), [`src/ps4_app/ps4_runtime_ports.cpp`](../src/ps4_app/ps4_runtime_ports.cpp)

**Host / offline verified:**

- s06 GNM backend: 408 checks / 0 failures (dg_ps4_gnm_tests) and 468 checks / 0 failures (dg_render_tests); CTest 32/32; dg_ps4_firstlight.elf (2,005,616 B) built host-side, never executed.
- s08 GNM integration/PSBC pipeline (per report): host tests 468/408 checks and dg_ui_tests 33/33; hosted CI artifact 15,319,247 B, opengnm-psbc 48,018,040 B, 5 validated .sb shaders.
- s10 presenter/uploader host tests green; s12 runtime ELF builds with DG_RENDER_PS4_GNM=OFF and Software renderer default.

**Remaining acceptance checks:**

1. Generate and stage PSBC .sb shaders under /app0/assets/shaders, enable DG_RENDER_PS4_GNM=ON, and pass the gnm_firstlight gate on console (first-light: RESULT PASS, rejected=0, valid captures/gnm_firstlight.png).
2. Scope and implement missing 3D features (mesh/depth/postprocess/materials/particles) and compressed texture upload, or formally declare a 2D-only renderer.
3. Wire the 2D UI renderer/dg_ps4_ui2d harness into the app ELF and pass the ui_2d gate.
4. Replace the window_ps4.cpp boundary stub with real present/pacing integration and validate GPU memory against the 2496 MiB cap on console.

**Placeholder/unknown records:** `REND-01`, `REND-02`, `REND-03`, `REND-04` (4 items; see section 5).

### 4.14 `packaging` — Packaging — **partial**

OpenOrbis cross-build scripts, fixture/dry-run/full-package pipeline, fake PKG and the s12 runtime ELF packaging are implemented and locally exercised with fixtures; real ~2.5 GiB payload packaging, hosted CI runs, PSBC shaders, bundle lock reconciliation and console install/launch are unexecuted.

**Evidence:** [`reports/tasks/c04.md`](../reports/tasks/c04.md), [`reports/tasks/i02.md`](../reports/tasks/i02.md), [`reports/tasks/s12.md`](../reports/tasks/s12.md), [`reports/tasks/s14.md`](../reports/tasks/s14.md), [`reports/tasks/x12.md`](../reports/tasks/x12.md), [`reports/tasks/s10.md`](../reports/tasks/s10.md), [`reports/tasks/s15.md`](../reports/tasks/s15.md), [`docs/ps4/packaging.md`](../docs/ps4/packaging.md), [`docs/ps4/bundle_build.md`](../docs/ps4/bundle_build.md), [`docs/ps4/video_presenter.md`](../docs/ps4/video_presenter.md), [`scripts/ps4/package_full.py`](../scripts/ps4/package_full.py), [`scripts/ps4/ci/build-ps4-full-package.sh`](../scripts/ps4/ci/build-ps4-full-package.sh), [`scripts/ps4/ci/build-ps4-runtime.sh`](../scripts/ps4/ci/build-ps4-runtime.sh), [`analysis/bundle/manifest.json`](../analysis/bundle/manifest.json), [`analysis/bundle/bundle_lock.json`](../analysis/bundle/bundle_lock.json), [`analysis/bundle/budget_report.json`](../analysis/bundle/budget_report.json)

**Host / offline verified:**

- s12 runtime ELF/OELF/eboot/fake PKG built locally: ELF 4,033,832 B sha256 34ada541..., OELF 4,149,464 B, eboot 2,991,728 B, fake PKG 6,619,136 B with 28/28 pkg_validate checks OK.
- s14 fixture full-chain run: 9 packs / 18 entries fixture, 15/15 inner-PFS extract hashes verified, 28 pkg_validate checks OK; dry-run, non-reference full-mode smoke and reference-rejection negative test passed.
- x12 reference metadata: 11/11 fragments, 2,633 entries, 2,543,275,823 B payload / 2,684,354,560 B budget, headroom 141,078,737 B, 10 packs + 85 loose videos.
- q08 host verification: validate_repo.py --quick 25 passed / 0 failed / 10 skipped (35 checks); device selftest 90/90.

**Remaining acceptance checks:**

1. Reconcile x10/x11 bundle lock drift and regenerate budget_report.json; build the real bundle with payloads and package in full mode, verifying pkg_validate and pkg_extract hashes.
2. Observe hosted build-ps4.yml jobs (ps4-runtime, ps4-full-package, cross-compile matrix, ps4-gnm) complete green and publish artifact SHA256SUMS.
3. Cross-compile/package dg_ps4_video_smoke (DGOD00004) and dg_ps4_probe, then install and launch the fake PKG on console through the release gates.
4. Freeze the final video variant (uniform720 fits; action is over budget by 117,301,867 B) and decide whether to keep the clean-room procedural icon0 or supply custom art.

**Placeholder/unknown records:** `PKG-01`, `PKG-02`, `PKG-03`, `PKG-04`, `PKG-05` (5 items; see section 5).

### 4.15 `telemetry` — Telemetry — **implemented+pending hardware**

The telemetry module, AppTelemetry hooks, six-milestone PS4 RuntimeFacade, fatal path and offline device workflow (device_run, telemetry_check, evidence_manifest, probe_run, selftest 90/90) are implemented and host/offline-verified; no console evidence exists, all 12 release gates and 10 evaluator subsystems are PENDING, harness markers are not wired and budgets/paths remain assumptions.

**Evidence:** [`reports/tasks/s07.md`](../reports/tasks/s07.md), [`reports/tasks/s13.md`](../reports/tasks/s13.md), [`reports/tasks/s12.md`](../reports/tasks/s12.md), [`reports/tasks/c12.md`](../reports/tasks/c12.md), [`reports/tasks/q06.md`](../reports/tasks/q06.md), [`reports/tasks/s15.md`](../reports/tasks/s15.md), [`docs/architecture/telemetry.md`](../docs/architecture/telemetry.md), [`docs/ps4/device_testing.md`](../docs/ps4/device_testing.md), [`docs/ps4/device_run_checklist.md`](../docs/ps4/device_run_checklist.md), [`docs/ps4/release_signoff.md`](../docs/ps4/release_signoff.md), [`scripts/ps4/device/README.md`](../scripts/ps4/device/README.md), [`scripts/ps4/device/device_run.py`](../scripts/ps4/device/device_run.py), [`src/ps4_app/runtime_facade.cpp`](../src/ps4_app/runtime_facade.cpp)

**Host / offline verified:**

- s07/s13 telemetry + AppTelemetry + fatal hooks: host unit/CTests pass (s13 CTest 115/115 at delivery; PS4 compile-only stub checks pass).
- s12 PS4 entry forwards all six milestones (process_start, platform_ready, package_ready, title_ready, interactive_ready, startup_complete) to AppTelemetry via RuntimeFacade.
- q06 device helpers: offline selftest 90/90 (q08 rerun), synthetic evidence run passes telemetry_check/evaluate/signoff, dry-run coverage all helpers.
- s15 dg_ps4_probe host tests pass and probe_run offline/parse/ingest selftest passes; q08 validate_repo.py --quick 25 passed / 0 failed / 10 skipped (35 checks).

**Remaining acceptance checks:**

1. Execute all 12 gates in the hardware checklist on a physical PS4; device_run.py evaluate <run-dir> --require-manifest --json must exit 0 (10/10 subsystems PASS) and signoff --strict must exit 0.
2. Validate or update [ASSUMED] milestone budgets and the 2496 MiB memory hard cap from console telemetry (telemetry_check.py).
3. Run the fatal-injection path (logs/fatal_injection.log containing [FATAL] crash: FATAL message=), console CLI command checks and cleanup checks on device.
4. Reconcile stale device_testing.md status text and confirm PS4 log/save paths, telemetry capture and evidence manifest integrity.

**Placeholder/unknown records:** `TELE-01`, `TELE-02`, `TELE-03`, `TELE-04`, `TELE-05` (5 items; see section 5).

## 5. Consolidated placeholder and unknown register

All **66** explicit placeholders, unknowns, assumptions, unwired paths, limitations, missing items and documentation drift items found in the audit are listed below. None is silently treated as complete; each cites the report or file where it is documented.

| Kind | Count |
| --- | ---: |
| `placeholder` | 13 |
| `unknown` | 26 |
| `assumption` | 5 |
| `unwired` | 9 |
| `limitation` | 5 |
| `missing` | 4 |
| `drift` | 4 |
| **Total** | **66** |

| ID | Subsystem | Kind | Item | Evidence |
| --- | --- | --- | --- | --- |
| `BOOT-01` | `boot_title` | `unwired` | PS4 ELF runs Ps4RuntimePorts/RuntimeFacade service shell with a black frame; boot notice/logo/title flow is not wired on PS4. | [`reports/tasks/s12.md`](../reports/tasks/s12.md) |
| `BOOT-02` | `boot_title` | `unknown` | u2: cooked CDO floats for BootNoticeWidget HoldTime/FadeInEndTime/MinInputTime/TimeoutSeconds and BCS_GameUserSettings values are unconfirmed; host BootTiming uses synthetic defaults. | [`reports/tasks/b18.md`](../reports/tasks/b18.md) |
| `BOOT-03` | `boot_title` | `unknown` | u4: exact MySaveModule system slot filename and native persisted keys for boot-flow-played/language/NoLanguageSelect are unresolved; BCS_SystemSaveGame reflects only SaveDataVersion and CultureName. | [`reports/tasks/b18.md`](../reports/tasks/b18.md) |
| `BOOT-04` | `boot_title` | `assumption` | BootNoticeAutoAdvance=true default is inferred; u5-u7 (culture switch/second-run skip edge cases, boot window title override, per-movie Windows/PS4 playback class) are narrowed only. | [`reports/tasks/g06.md`](../reports/tasks/g06.md) |
| `BOOT-05` | `boot_title` | `drift` | docs/ps4/device_testing.md sections 2.4 and 5.1 still describe a 3-milestone src/main.cpp skeleton and pending audio/input ELF wiring, while src/ps4_app/runtime_facade.cpp emits all six milestones and s12 wires audio/input. | [`docs/ps4/device_testing.md`](../docs/ps4/device_testing.md) |
| `LOC-01` | `localization_fonts` | `limitation` | Named placeholders are not supported; shipped data uses only positional {0}-style placeholders (3 keys / 45 occurrences). | [`reports/tasks/r22.md`](../reports/tasks/r22.md) |
| `LOC-02` | `localization_fonts` | `limitation` | 30 of 16,064 required codepoints are unbaked and use replacement/missing-box policy; 2 faces are unbaked (noto_emoji, noto_serif_tibetan). | [`reports/tasks/x13.md`](../reports/tasks/x13.md) |
| `LOC-03` | `localization_fonts` | `unwired` | PS4 GPU/atlas upload and glyph rendering are unverified; the PS4 ELF does not instantiate UI/text runtime, and atlas pages are not staged for a console run. | [`docs/ui/font_atlas.md`](../docs/ui/font_atlas.md) |
| `LOC-04` | `localization_fonts` | `placeholder` | Host ScreenRenderer uses 5x7 fallback glyphs and placeholder image blocks until real atlas/sfnt rendering is verified on target. | [`reports/tasks/r06.md`](../reports/tasks/r06.md) |
| `AUD-01` | `audio` | `unknown` | sceAudioOutOutput blocking cadence for 256..2048-frame blocks, drain semantics and underrun observability are hardware assumptions. | [`docs/ps4/device_testing.md`](../docs/ps4/device_testing.md) |
| `AUD-02` | `audio` | `drift` | data/audio/audio_cue_manifest.json pending_conversion still reports converted=0 / pending=890 from g05 even though x02 converted all 890 entries. | [`data/audio/audio_cue_manifest.json`](../data/audio/audio_cue_manifest.json) |
| `AUD-03` | `audio` | `unknown` | Cue manifest unresolved mapping notes list 100 unmapped waves (19 bgm / 53 se / 28 voice), 14 unreferenced assets and 4 waves without an embedded SoundClass (SC fallback). | [`reports/tasks/g05.md`](../reports/tasks/g05.md) |
| `AUD-04` | `audio` | `unwired` | Device audio harness/marker (open=true running=true sampleRate=48000 channels=2 deviceErrors=0) is not emitted by the PS4 ELF. | [`docs/ps4/release_signoff.md`](../docs/ps4/release_signoff.md) |
| `VID-01` | `video` | `placeholder` | Host default video decode hook is ps4-decode-hook-stub; DG_VIDEO_ENABLE_FFMPEG is OFF by default; AvPlayer/Videodec2 Orbis headers contain only empty void stubs. | [`reports/tasks/s05.md`](../reports/tasks/s05.md) |
| `VID-02` | `video` | `unknown` | Real Orbis FFmpeg decode, VideoOut presentation, color range, triple buffering and H.264 baseline/high playback are unverified on console. | [`docs/ps4/device_testing.md`](../docs/ps4/device_testing.md) |
| `VID-03` | `video` | `unwired` | s10 dg_ps4_video_smoke (DGOD00004) was not locally cross-compiled, packaged or run; the video marker harness is not wired in the app ELF. | [`reports/tasks/s10.md`](../reports/tasks/s10.md) |
| `VID-04` | `video` | `unknown` | PS4 app video service stays idle unless a prepared movie manifest is packaged under /app0; the s12 ELF does not prove the DG_VIDEO_PS4_ORBIS uploader path. | [`reports/tasks/s12.md`](../reports/tasks/s12.md) |
| `VID-05` | `video` | `placeholder` | Host video tests use synthetic DGFV clips; real decoded media playback on host and console remains follow-up work. | [`reports/tasks/r21.md`](../reports/tasks/r21.md) |
| `UI-01` | `ui_screens` | `placeholder` | ScreenRenderer draws FNV-1a-hashed placeholder image blocks and 5x7 fallback glyphs; ProgressBar/Slider/BackgroundBlur are flat clean-room approximations. | [`reports/tasks/r06.md`](../reports/tasks/r06.md) |
| `UI-02` | `ui_screens` | `unknown` | One Unknown widget class/instance (NiagaraUIWidget in WB_CardBurnFX); 19 r13 unknown items; all x07 navigation rules are missing so runtime uses geometric scoring fallback. | [`reports/tasks/r13.md`](../reports/tasks/r13.md) |
| `UI-03` | `ui_screens` | `placeholder` | r17 reports WB_OverkillBonus extracted with empty/placeholder widgets, WB_Choise/HandCheckButton as a placeholder with no child nodes, and the extracted deck bonus '+28' placeholder cleared until resolved. | [`reports/tasks/r17.md`](../reports/tasks/r17.md) |
| `UI-04` | `ui_screens` | `unknown` | r17 adapter UI conventions (forcing HeadingRoot visible, placing the ending voice line in HeadingSerifTextBlock) are unconfirmed; result-screen composition owner remains open. | [`reports/tasks/r17.md`](../reports/tasks/r17.md) |
| `UI-05` | `ui_screens` | `unwired` | PS4 UI harness/marker ui_2d: RESULT PASS is not wired in the PS4 ELF; screens are not instantiated by Ps4RuntimePorts. | [`docs/ps4/release_signoff.md`](../docs/ps4/release_signoff.md) |
| `GAME-01` | `gameplay_rules` | `unknown` | g01 U01-U24 unresolved mechanics are isolated behind RuleHooks; no missing formula was invented (e.g. U01 strong/weak classification, U15 ClearCards raw vs localized, U22 zero payload defaults). | [`reports/tasks/g01.md`](../reports/tasks/g01.md) |
| `GAME-02` | `gameplay_rules` | `unknown` | r15 session controller carries b05 hypotheses Q1-Q8 (6 hypothesized transitions T06/T08/T19/T29/G09/G13; 5 mixed T10/T23/T24/T25/T27); Q7/G13 spec present but not wired. | [`reports/tasks/r15.md`](../reports/tasks/r15.md) |
| `GAME-03` | `gameplay_rules` | `placeholder` | Fam rule 0010 is blocked (missing localization keys SYS_01RUL_10_00/01 and no abilities); legacy disabled skill placeholders DA_SkillItem_0006..0008 reuse IDs 6-8 alongside V2 skills. | [`reports/tasks/g01.md`](../reports/tasks/g01.md) |
| `GAME-04` | `gameplay_rules` | `unwired` | Gameplay rules/session are not driven by the PS4 ELF; b16 state-machine follow-up is still claimed on the board with no pushed report. | [`src/ps4_app/ps4_runtime_ports.cpp`](../src/ps4_app/ps4_runtime_ports.cpp) |
| `SEARCH-01` | `search` | `unknown` | g03 U01-U21 unresolved mechanics are isolated behind RuleHooks; unresolved Base FText placeholders are preserved verbatim as @text:Base:<hash> (e.g. bar glass label). | [`reports/tasks/g03.md`](../reports/tasks/g03.md) |
| `SEARCH-02` | `search` | `missing` | Missing CS_EVENT_060_00 and T_SRS_G_NoGradient: the stool branch flags missing_asset=true + EventScriptMissing and the texture is not modeled. | [`reports/tasks/g03.md`](../reports/tasks/g03.md) |
| `SEARCH-03` | `search` | `unknown` | Native assignment generation RNG/fields (SpotName/bFound/LockDrink/bResetGlassLocation) and host policies are unconfirmed. | [`reports/tasks/r18.md`](../reports/tasks/r18.md) |
| `SEARCH-04` | `search` | `unwired` | Search runtime is not wired into Ps4RuntimePorts or the PS4 ELF. | [`src/ps4_app/ps4_runtime_ports.cpp`](../src/ps4_app/ps4_runtime_ports.cpp) |
| `SCORE-01` | `scoring_result` | `unknown` | g02 H1-H10 hypotheses and U01-U20 unresolved mechanics are exposed through ScoringHooks (e.g. U08 victory coin reward, U09 CalcDrinkDeckBonus OutBonusResult, U14 AddCoinBattleWin/HideCoinUI graphs). | [`reports/tasks/g02.md`](../reports/tasks/g02.md) |
| `SCORE-02` | `scoring_result` | `placeholder` | U09/H8: extracted deck bonus '+28' placeholder is cleared and bind_deck_bonus collapses HorizontalBox_59 until a hook resolves; WB_OverkillBonus has empty/placeholder widgets. | [`reports/tasks/r17.md`](../reports/tasks/r17.md) |
| `SCORE-03` | `scoring_result` | `placeholder` | WB_Choise/HandCheckButton is an embedded WB_MainGame_HandCheckButton_C placeholder with no child nodes; adapter UI conventions are unconfirmed. | [`reports/tasks/r17.md`](../reports/tasks/r17.md) |
| `SCORE-04` | `scoring_result` | `unknown` | Result-screen composition owner is open (game-over/choice vs ending screens) and awaits integration and console verification. | [`reports/tasks/r17.md`](../reports/tasks/r17.md) |
| `FAM-01` | `fam_tricks` | `unknown` | 20 fam_runtime_manifest gaps: BP function bodies not decompiled (BP_BT0000, GA_MainGame_*, animation BPs, widgets), engine/plugin runtime behavior inferred, chooser evaluator only host-selftested. | [`reports/tasks/g04.md`](../reports/tasks/g04.md) |
| `FAM-02` | `fam_tricks` | `unknown` | Missing Value on the FamTrickCutIn entry condition leaves cut-in condition polarity unresolved. | [`reports/tasks/g04.md`](../reports/tasks/g04.md) |
| `FAM-03` | `fam_tricks` | `assumption` | MediaPlayer DataAssets serialize no Loop property; runtime defaults loop=false with loop_source=media_player_setting_unresolved while 10 flipbook DAs use bLooping. | [`reports/tasks/g04.md`](../reports/tasks/g04.md) |
| `FAM-04` | `fam_tricks` | `missing` | No 3D character/model/cut-in rendering pipeline exists in the runtime (x08 is metadata only). | [`reports/tasks/r19.md`](../reports/tasks/r19.md) |
| `EVT-01` | `eventscript_flows` | `unknown` | 4 generic unknown command classes with no schema mapping: BP_ChobiCommand_AddCoinBattleWin_C (4 exports), HideCoinUI_C (6), HideSelectGlassGuide_C (4), ShowSelectGlassGuide_C (3); 17 exports total. | [`analysis/gameplay/event_command_handlers.json`](../analysis/gameplay/event_command_handlers.json) |
| `EVT-02` | `eventscript_flows` | `missing` | Single missing RunScript target CS_EVENT_060_00 (referenced by CS_Serach_ConfirmFinishSearch export 44); current VM default is diagnostic + continue. | [`reports/tasks/r02.md`](../reports/tasks/r02.md) |
| `EVT-03` | `eventscript_flows` | `assumption` | Jump TargetPath[].Index is interpreted as top-level execution_order position (65 Jump exports); generic/unknown commands are routed as category unknown/unrouted. | [`reports/tasks/r14.md`](../reports/tasks/r14.md) |
| `EVT-04` | `eventscript_flows` | `unwired` | EventScript VM/router is not wired into the PS4 ELF entry. | [`reports/tasks/s12.md`](../reports/tasks/s12.md) |
| `SAVE-01` | `saves_settings` | `assumption` | Clean-room choices for settings bounds/defaults/migration (LookSensitivity 0.1-5.0 default 1.0, FOV 60-120 default 90, MoveSpeed 10-200 default 100, text-speed thresholds) and string-token save types are unverified guesses. | [`reports/tasks/r04.md`](../reports/tasks/r04.md) |
| `SAVE-02` | `saves_settings` | `unknown` | BCS_SystemSaveGame layout is unknown and AchievementPending_EOS.sav format is unknown/not emulated; keyMappings/keySwaps struct semantics remain unresolved. | [`reports/tasks/r04.md`](../reports/tasks/r04.md) |
| `SAVE-03` | `saves_settings` | `limitation` | Legacy untyped slot JSON migration is intentionally not implemented. | [`reports/tasks/r28.md`](../reports/tasks/r28.md) |
| `SAVE-04` | `saves_settings` | `unknown` | PS4 persistence path composition is unvalidated: s12 notes PersistencePaths joins save/... and config/... beneath the default root, yielding /data/DrunkenGoddessReflux/save/save/... and .../save/config/... (save_root_override exists); the saves device marker/harness is not wired in the PS4 ELF. | [`reports/tasks/s12.md`](../reports/tasks/s12.md) |
| `SAVE-05` | `saves_settings` | `unknown` | r04 vs b20 save-schema discrepancies remain follow-ups: r04 lacks native BCS_SearchSaveState LockDrink/bResetGlassLocation, uses SpotID/bFaceDown instead of SpotName/bFound, and stores alcohol fields as JSON double instead of int; native UPROPERTY offsets/runtime defaults remain unresolved. | [`reports/tasks/b20.md`](../reports/tasks/b20.md) |
| `INPUT-01` | `input` | `placeholder` | Replay/regression corpus contains only the built-in placeholder_demo (33 frames, 54 events) and synthetic scheduler; no captured game-input corpus exists. | [`reports/tasks/r24.md`](../reports/tasks/r24.md) |
| `INPUT-02` | `input` | `unknown` | Physical DS4 mapping, deadzone and repeat thresholds (0.20/0.95, stick-as-D-pad 0.50, repeat 12/4) are unverified on hardware; pad marker not wired. | [`docs/ps4/device_testing.md`](../docs/ps4/device_testing.md) |
| `INPUT-03` | `input` | `placeholder` | src/platform/window_ps4.cpp remains an intentional boundary stub and does not feed pad/system events. | [`reports/tasks/s03.md`](../reports/tasks/s03.md) |
| `INPUT-04` | `input` | `limitation` | Vibration, light bar, multi-pad, touchpad gestures, gyro and PS button are outside scope; screen output is scancode-only. | [`docs/input_ps4_hookup.md`](../docs/input_ps4_hookup.md) |
| `REND-01` | `renderer` | `missing` | No 3D mesh/depth/postprocess/material/particle rendering and no compressed texture GPU upload; Vulkan/RADV M3 path is a nullptr hook stub. | [`docs/rendering/features.md`](../docs/rendering/features.md) |
| `REND-02` | `renderer` | `placeholder` | PSBC .sb shader binaries are absent and not generated locally (psbc missing); build-ps4-runtime and build-ps4-full-package scripts default DG_RENDER_PS4_GNM=OFF. | [`scripts/ps4/ci/build-ps4-runtime.sh`](../scripts/ps4/ci/build-ps4-runtime.sh) |
| `REND-03` | `renderer` | `placeholder` | window_ps4.cpp remains a boundary stub (present/pacing/pad TODOs); no on-console frame has been presented. | [`reports/tasks/s03.md`](../reports/tasks/s03.md) |
| `REND-04` | `renderer` | `unknown` | The s06 firstlight ELF was built but never executed; s08 .sb artifacts were produced only by hosted Linux CI, which was not observed locally. | [`reports/tasks/s06.md`](../reports/tasks/s06.md) |
| `PKG-01` | `packaging` | `unknown` | Real ~2.5 GiB reference payload full-mode packaging has never executed; only fixture, dry-run, non-reference full-mode smoke and reference-rejection were tested. | [`reports/tasks/s14.md`](../reports/tasks/s14.md) |
| `PKG-02` | `packaging` | `drift` | bundle_lock drift: x10 lock records 60,170 B / sha256 7feb5f94... (CRLF form of current 58,122 B / 326d39c7...); x11 lock sha256 b1655f48... vs current b00a5094...; budget_report.json still shows resolution=overlay for x01/x04/x05. | [`analysis/bundle/bundle_lock.json`](../analysis/bundle/bundle_lock.json) |
| `PKG-03` | `packaging` | `limitation` | Action video variant is projected at 2,801,656,427 B, over the 2,684,354,560 B budget by 117,301,867 B; only the uniform720 variant fits. | [`analysis/bundle/budget_report.json`](../analysis/bundle/budget_report.json) |
| `PKG-04` | `packaging` | `unknown` | Hosted build-ps4.yml jobs were never observed; s10 video smoke (DGOD00004) was not locally cross-compiled/packaged/run; s15 dg_ps4_probe PS4 ELF was not locally compiled. | [`reports/tasks/s10.md`](../reports/tasks/s10.md) |
| `PKG-05` | `packaging` | `placeholder` | Runtime/full package scripts set DG_RENDER_PS4_GNM=OFF because PSBC .sb shaders are absent; icon0.png is a clean-room procedural goblet mark (custom --icon supported). | [`scripts/ps4/ci/build-ps4-full-package.sh`](../scripts/ps4/ci/build-ps4-full-package.sh) |
| `TELE-01` | `telemetry` | `assumption` | Startup milestone target/hard-cap budgets (400/250/1500/700/3000 ms) and 2496 MiB video-active memory hard cap are [ASSUMED] planning values, not hardware-validated. | [`docs/architecture/telemetry.md`](../docs/architecture/telemetry.md) |
| `TELE-02` | `telemetry` | `unwired` | Device evaluator markers for ui_2d, audio, video, pad, saves, console_commands and cleanup are not wired/emitted by the PS4 ELF; gnm_firstlight also needs PSBC .sb shaders. | [`docs/ps4/release_signoff.md`](../docs/ps4/release_signoff.md) |
| `TELE-03` | `telemetry` | `unknown` | No physical PS4 console is available in the fleet; all 12 release_signoff gates and s15 D1-D5 hardware rows remain PENDING with no console evidence. | [`reports/tasks/s15.md`](../reports/tasks/s15.md) |
| `TELE-04` | `telemetry` | `drift` | device_testing.md sections 2.4 and 5.1 still describe a 3-milestone src/main.cpp skeleton and pending audio/input wiring; the s12 PS4 ELF emits all six milestones and wires audio/input. | [`docs/ps4/device_testing.md`](../docs/ps4/device_testing.md) |
| `TELE-05` | `telemetry` | `unknown` | PS4 save/log path composition and the single-writer telemetry append assumption are unvalidated on hardware; telemetry file flushes but does not fsync. | [`docs/architecture/telemetry.md`](../docs/architecture/telemetry.md) |

## 6. Reference artifacts and known metadata drift

### 6.1 Verified artifact fingerprints

These committed metadata/derived files were hashed during the audit. The same rows are machine-checkable in `analysis/release_gaps.json` (`artifacts[]`).

| Artifact | Bytes | SHA-256 |
| --- | ---: | --- |
| [`analysis/bundle/manifest.json`](../analysis/bundle/manifest.json) | 1,111,625 | `2e4720f653ec92861d2d9f07afed606812882a5b48cb08c47b95482b79afd4c8` |
| [`analysis/bundle/bundle_lock.json`](../analysis/bundle/bundle_lock.json) | 21,241 | `21a572d85ce42754ca03328aee855e018250392806a11a723e7b18469e4a64a5` |
| [`analysis/bundle/sha256_index.json`](../analysis/bundle/sha256_index.json) | 15,061 | `7a8e888e32fcfda8e15de4906a3c4cee6f203943efa65d64083d2d8cb1f64d8a` |
| [`analysis/bundle/SHA256SUMS`](../analysis/bundle/SHA256SUMS) | 8,165 | `25e61b00f802a3c49f21b3b5e66f3f05cde853cdaff8b311952ac5df61a5271e` |
| [`analysis/bundle/budget_report.json`](../analysis/bundle/budget_report.json) | 22,408 | `b520d69ac1b4f4e622a8611daf8829f16a5b446d0407f7e60cc3a0fb17ef5701` |
| [`analysis/video/video_fragment_uniform720.json`](../analysis/video/video_fragment_uniform720.json) | 58,122 | `326d39c7ac0981c70796d58eaac8172d4ac6044018c3a246dbee39a222308972` |
| [`analysis/config/config_fragment.json`](../analysis/config/config_fragment.json) | 2,993 | `b00a5094386e998c961874311018a3cb2f244a5cb4fd3c5a6eaf1d8ae7dd8dd8` |
| [`analysis/fonts/font_atlas_manifest.json`](../analysis/fonts/font_atlas_manifest.json) | 4,096,679 | `85f200d7a74f738e80521fa01b5c737e90313b645600d1e8cbf8f94a0a818a7f` |
| [`analysis/fonts/font_atlas_fragment.json`](../analysis/fonts/font_atlas_fragment.json) | 32,509 | `6790d7488b66bc095031d5c0ebeacb352ae0d770aaae9a91664694d0da7d9aa8` |
| [`data/audio/audio_cue_manifest.json`](../data/audio/audio_cue_manifest.json) | 125,487 | `2d0a4858e23551807c5533aa64a36a3396aaf4e8909f71bda5042e98bafc4fa3` |
| [`data/audio/audio_catalog.json`](../data/audio/audio_catalog.json) | 532,255 | `847cc4799802ce16db272529de4e3683f1c8ba7503a86c3f9d71032f5dbc4a92` |
| [`analysis/audio/audio_fragment.json`](../analysis/audio/audio_fragment.json) | 509,104 | `aa328659d8e1ac15a6a9f4680ef2da583080b86c3c8ad52bcb6b4e8c870b9c85` |
| [`analysis/text/loc_ui_integration_report.json`](../analysis/text/loc_ui_integration_report.json) | 233,367 | `5214ea5c0c2ace28b0381d26abf076066f7b44e043cfde2e00e149f563f43db9` |
| [`analysis/gameplay/fam_runtime_manifest.json`](../analysis/gameplay/fam_runtime_manifest.json) | 159,754 | `6ee56b2c18e2d5f3edf9428ce651373370785d8013b43f420f96dfa3a2ac673d` |
| [`analysis/gameplay/event_command_handlers.json`](../analysis/gameplay/event_command_handlers.json) | 159,818 | `f34dd55818347adc96f115f1d55eded721f9df3bedc1a5704ffb802368851691` |

### 6.2 Known drift that must be reconciled before real packaging

- **`x10` video fragment lock drift:** `bundle_lock.json` records 60,170 B / SHA-256 `7feb5f9410ec2d4902cef6bd00dc90c6f490ec56715912bfe8fc6ad6540f3f32` (CRLF form), while the committed LF `analysis/video/video_fragment_uniform720.json` is 58,122 B / `326d39c7ac0981c70796d58eaac8172d4ac6044018c3a246dbee39a222308972`. Same entries, line-ending mismatch.
- **`x11` config fragment lock drift:** `bundle_lock.json` records SHA-256 `b1655f489a84e6f487a9ac3ec8bd10e785208531e45eeff5046c1542a435d60b` (pre-`b18` form), while the current `analysis/config/config_fragment.json` is 2,993 B / `b00a5094386e998c961874311018a3cb2f244a5cb4fd3c5a6eaf1d8ae7dd8dd8`.
- **`budget_report.json` stale resolution:** it still records `resolution: overlay` for `x01`, `x04` and `x05`, whose branches are now merged into `main`.
- **Action vs uniform720 video variant:** only `uniform720` fits the 2,684,354,560 B budget; `action` is projected at 2,801,656,427 B (over by 117,301,867 B).
- **Audio cue manifest stale counter:** `pending_conversion` still claims 0 converted / 890 pending, stale against `x02` (890/890 converted).
- **Device runbook drift:** `docs/ps4/device_testing.md` sections 2.4/5.1 still describe a 3-milestone `src/main.cpp` skeleton and pending audio/input wiring; the s12 PS4 ELF via `src/ps4_app/runtime_facade.cpp` emits all six milestones and initializes audio/input. Operators should follow `docs/ps4/release_signoff.md` and `docs/ps4/runtime_entry.md` for the six-milestone profile.

## 7. Sign-off rules

The release gate is [`docs/ps4/release_signoff.md`](../docs/ps4/release_signoff.md); all 12 rows are `PENDING`. These rules are binding:

1. A gate is **PASS** only when `device_run.py evaluate` verifies on-console evidence and `evidence_manifest.py --verify --json` exits 0 on the final evidence tree. `PENDING` is not a pass.
2. `device_run.py evaluate <run-dir> --require-manifest --json` must exit 0 with all 10 device subsystems PASS and no failures. `device_run.py signoff <run-dir> --out <run-dir>/signoff.md --strict` must exit 0; it exits 3 on pending and 2 on fail or manifest mismatch.
3. Run the full `--full-startup` profile for release sign-off; the six milestones must appear in order within the documented budgets (section 8, gate 1).
4. Offline selftests and synthetic evaluator runs are tooling checks only and never count as hardware evidence.
5. Raw logs, captures, PKGs and evidence manifests stay outside git. Never commit console serials, credentials, tokens or original game binaries/media.
6. Do not sign off a release while any placeholder/unknown in section 5 remains unresolved unless it is explicitly accepted in the sign-off record with rationale.

## 8. Final hardware acceptance checklist

Every item below is **PENDING**. Execute on a physical PS4 test kit with the required harnesses wired. References: [`docs/ps4/release_signoff.md`](../docs/ps4/release_signoff.md) (gate contract), [`docs/ps4/device_testing.md`](../docs/ps4/device_testing.md) (runbook and marker details), [`docs/ps4/device_run_checklist.md`](../docs/ps4/device_run_checklist.md) (per-run checklist), and [`scripts/ps4/device/README.md`](../scripts/ps4/device/README.md) (helper CLI/exit codes). Archive the run directory and raw evidence outside the repository.

### 8.1 Preconditions (must be completed before gates 1–12)

#### `PRE-01` — Wire the game flow and device harness markers into the PS4 ELF (boot/title/UI/gameplay/search/scoring/Fam/EventScript plus ui_2d, audio, video, pad, saves, console_commands, cleanup markers). — **PENDING**

- **Command / action:** implementation work: docs/ps4/runtime_entry.md section 6; docs/ps4/release_signoff.md rules
- **Pass criteria:** PS4 ELF drives real screens/gameplay rather than only the RuntimePorts black-frame shell, and emits every marker required by device_run.py.

#### `PRE-02` — Build PSBC .sb shaders and PS4 artifacts with GNM and Orbis FFmpeg enabled; stage shaders under /app0/assets/shaders. — **PENDING**

- **Command / action:** bash scripts/ps4/ci/build-ps4-gnm.sh (Linux CI) and DG_RENDER_PS4_GNM=ON; DG_VIDEO_ENABLE_FFMPEG=ON DG_VIDEO_PS4_ORBIS=ON
- **Pass criteria:** 5 validated .sb shaders; dg_ps4_firstlight, dg_ps4_ui2d, drunken_goddess, dg_ps4_video_smoke and dg_ps4_probe build and published artifact SHA-256 matches SHA256SUMS.

#### `PRE-03` — Reconcile bundle lock drift, build the real payload bundle (uniform720) and package it in full mode. — **PENDING**

- **Command / action:** python tools\assets\build_game_bundle.py --video-variant uniform720 --out build\assets\bundle_uniform720 --clean --check-determinism --json; PS4_PACKAGE_MODE=full PS4_BUNDLE_DIR=build\assets\bundle_uniform720 bash scripts/ps4/ci/build-ps4-full-package.sh
- **Pass criteria:** Full-mode package report shows pkg_validate OK, pkg_extract hashes verified, bundle within 2,684,354,560 B and PKG/ELF SHA-256 recorded.

#### `PRE-04` — Confirm the 22 CONFIRM console/environment items with the console owner (model, firmware, exploit entry, GoldHEN build, ports/auth, loader protocol, capture route) and prepare an evidence directory outside git. — **PENDING**

- **Command / action:** python scripts\ps4\device\selftest.py; python scripts\ps4\device\ps4_probe.py <ps4-host> --ports 2121,9090,3232,744 --json
- **Pass criteria:** Offline selftest 90/90 passes; CONFIRM items recorded without secrets; expected ports reachable; evidence directory prepared outside git.

### 8.2 Ordered release gates

The 12 gates match [`docs/ps4/release_signoff.md`](../docs/ps4/release_signoff.md) and are evaluated by [`scripts/ps4/device/device_run.py`](../scripts/ps4/device/device_run.py).

### Gate 1 — `boot` — Boot / startup milestones — **PENDING**

- **Device evaluator subsystem:** `boot`
- **Required evidence:** logs/telemetry.log (or Klog fallback) passes telemetry_check.py --full-startup; the skeleton profile is acceptable only for early bring-up, not release sign-off.
- **Commands / actions:**

```text
python scripts\ps4\device\device_run.py init-run <run-dir> --run-id <run-id> --host <ps4-host> --full-startup
python scripts\ps4\device\telemetry_check.py <run-dir>\logs\telemetry.log --full-startup --json
```

- **Pass criteria:** Milestones process_start, platform_ready, package_ready, title_ready, interactive_ready, startup_complete present in order with consistent seq/delta_ms/t_ms, no FATAL and no over_budget or hard-cap violation (400/250/1500/700/3000 ms).

### Gate 2 — `gnm_firstlight` — GNM first-light — **PENDING**

- **Device evaluator subsystem:** `gnm_firstlight`
- **Required evidence:** logs/firstlight.log with first-light: RESULT PASS + rejected=0; valid captures/gnm_firstlight.png; PSBC shaders staged.
- **Commands / actions:**

```text
launch packaged dg_ps4_firstlight on console with PSBC .sb shaders staged under /app0/assets/shaders
python scripts\ps4\device\ps4_ftp.py pull-latest <ps4-host> --kind photo --dest <run-dir>\captures --anonymous
python scripts\ps4\device\device_run.py evaluate <run-dir> --json
```

- **Pass criteria:** first-light: frame N presented (... rejected=0) lines match --frames, final first-light: RESULT PASS, and the capture is valid PNG/JPG showing dark blue #102040 clear plus RGB triangle.

### Gate 3 — `ui_2d` — 2D UI first render — **PENDING**

- **Device evaluator subsystem:** `ui_2d`
- **Required evidence:** ui_2d: RESULT PASS marker + valid captures/ui_2d.png; device UI harness wired.
- **Commands / actions:**

```text
run the wired UI harness on console and capture logs/ui_2d.log plus captures/ui_2d.png
python scripts\ps4\device\device_run.py evaluate <run-dir> --json
```

- **Pass criteria:** logs contain ui_2d: RESULT PASS and a non-empty valid ui_2d.png capture showing rendered UI/text.

### Gate 4 — `audio` — Audio output — **PENDING**

- **Device evaluator subsystem:** `audio`
- **Required evidence:** open=true running=true sampleRate=48000 channels=2 deviceErrors=0; 9 audio checks in runbook section 5.3.
- **Commands / actions:**

```text
run the 9 audio checks in docs/ps4/device_testing.md section 5.3 on console and archive the log
python scripts\ps4\device\device_run.py evaluate <run-dir> --json
```

- **Pass criteria:** Audio telemetry keys open=true running=true sampleRate=48000 channels=2 deviceErrors=0 are observed and all 9 audio checks in section 5.3 pass.

### Gate 5 — `video` — Video playback — **PENDING**

- **Device evaluator subsystem:** `video`
- **Required evidence:** video: RESULT PASS + valid captures/video*; docs/ps4/video_backend.md section 7 checks complete.
- **Commands / actions:**

```text
run the packaged video smoke (DGOD00004) and movie playback on console; capture logs/video.log and captures/video*
python scripts\ps4\device\device_run.py evaluate <run-dir> --json
```

- **Pass criteria:** logs contain video: RESULT PASS, valid video* captures exist, and section 7 checks (FFmpeg decode, VideoOut, color range, triple buffering, A/V sync, seek/pause/end, fail-closed) pass.

### Gate 6 — `pad` — DualShock 4 input — **PENDING**

- **Device evaluator subsystem:** `pad`
- **Required evidence:** pad: RESULT PASS after physical mapping and deadzone checks.
- **Commands / actions:**

```text
run the physical DS4 mapping/deadzone scripted session on console and capture logs/pad.log
python scripts\ps4\device\device_run.py evaluate <run-dir> --json
```

- **Pass criteria:** logs contain pad: RESULT PASS covering buttons, sticks, triggers, deadzones, hold/repeat and reconnect behavior.

### Gate 7 — `saves` — Saves — **PENDING**

- **Device evaluator subsystem:** `saves`
- **Required evidence:** saves: RESULT PASS after save/load round-trip and corrupt-save recovery on a confirmed PS4 save root.
- **Commands / actions:**

```text
run the save/load round-trip and corrupt-save recovery session on console and capture logs/saves.log
python scripts\ps4\device\device_run.py evaluate <run-dir> --json
```

- **Pass criteria:** logs contain saves: RESULT PASS; save root confirmed on console; round-trip and corruption recovery verified.

### Gate 8 — `telemetry_fatal` — Telemetry and fatal path — **PENDING**

- **Device evaluator subsystem:** `telemetry_fatal`
- **Required evidence:** Clean telemetry (0 FATAL, budgets/memory within caps) + logs/fatal_injection.log containing [FATAL] crash: FATAL message=.
- **Commands / actions:**

```text
run a clean telemetry session and a fatal injection session on console; archive logs/fatal_injection.log
python scripts\ps4\device\telemetry_check.py <run-dir>\logs\telemetry.log --json
python scripts\ps4\device\device_run.py evaluate <run-dir> --json
```

- **Pass criteria:** Telemetry parses with 0 FATAL records, MEMORY_TOTAL peak <= 2496 MiB and category caps, no milestone/frame budget violations, and fatal_injection.log contains [FATAL] crash: FATAL message=.

### Gate 9 — `console_commands` — On-console CLI commands — **PENDING**

- **Device evaluator subsystem:** `console_commands`
- **Required evidence:** console_commands: RESULT PASS in logs/console_commands.log.
- **Commands / actions:**

```text
run drunken_goddess --version --help --self-test --telemetry-file ... --no-telemetry --log-file ... on console and capture logs/console_commands.log
python scripts\ps4\device\device_run.py evaluate <run-dir> --json
```

- **Pass criteria:** logs/console_commands.log records console_commands: RESULT PASS with all expected CLI behaviors observed on device.

### Gate 10 — `cleanup` — Console and workstation cleanup — **PENDING**

- **Device evaluator subsystem:** `cleanup`
- **Required evidence:** cleanup: RESULT PASS in logs/cleanup.log; /data/pkg staging removed; XMB restored.
- **Commands / actions:**

```text
clean /data/pkg staging, restore XMB, and record logs/cleanup.log on the workstation
python scripts\ps4\device\device_run.py evaluate <run-dir> --json
```

- **Pass criteria:** logs/cleanup.log records cleanup: RESULT PASS; /data/pkg staging is removed and the console returns to the XMB.

### Gate 11 — `evidence_manifest` — Evidence manifest — **PENDING**

- **Device evaluator subsystem:** n/a (workflow gate, not a device subsystem)
- **Required evidence:** evidence_manifest.py <run-dir> --verify --json exits 0 on the final evidence tree.
- **Commands / actions:**

```text
python scripts\ps4\device\evidence_manifest.py <run-dir> --run-id <run-id> --note "<run note>"
python scripts\ps4\device\evidence_manifest.py <run-dir> --verify --json
```

- **Pass criteria:** Manifest creation succeeds and --verify exits 0 with no missing, extra or mismatched evidence files; raw evidence stays outside git.

### Gate 12 — `workflow_evaluation` — Workflow evaluation — **PENDING**

- **Device evaluator subsystem:** n/a (workflow gate, not a device subsystem)
- **Required evidence:** device_run.py evaluate <run-dir> --json exits 0 (10/10 subsystems PASS, no failures, manifest OK).
- **Commands / actions:**

```text
python scripts\ps4\device\device_run.py evaluate <run-dir> --require-manifest --json
python scripts\ps4\device\device_run.py signoff <run-dir> --out <run-dir>\signoff.md --strict
```

- **Pass criteria:** evaluate exits 0 with all 10 device subsystems PASS and manifest OK; signoff --strict exits 0 and fills the release sign-off record without pending gates.

### 8.3 Completion record

After all 12 gates pass and preconditions are closed, fill the sign-off record in [`docs/ps4/release_signoff.md`](../docs/ps4/release_signoff.md) with the run ID, UTC date, console model/firmware, GoldHEN build/exploit entry, artifact SHA-256s, evidence manifest SHA-256, startup profile, evaluate/signoff exit codes and accepting operator. Do not commit raw evidence.

## 9. Maintaining and verifying this register

Run the deterministic repository validator from the repo root:

```powershell
python tools\ci\check_release_gaps.py
python -m json.tool analysis\release_gaps.json > $null
git diff --check
```

`tools/ci/check_release_gaps.py` validates the JSON schema marker and key structure, the exact 15 subsystem IDs and statuses, count consistency, placeholder/unknown inventory accounting, artifact byte sizes and SHA-256 hashes, evidence-file existence, the 12 PENDING gates, Markdown links and coverage of every subsystem/placeholder ID, and the required headings/byte gate/no-unchecked-box rule for `reports/tasks/q08.md`. Update both `analysis/release_gaps.json` and this document when a gap closes, and keep statuses honest: only hardware evidence can move a gate to PASS.
