# fix12 — agent-42 helper: original-vs-port debug, consolidated candidate verification, owner review (F1–F8 + P03-C)

## Summary

Helper agent-42 debug/review/original-vs-port comparison work for `fix12`
(`Fix par03 session/result/script mismatches F1-F8 + P03-C wiring gaps`).
Branch `agent-42/help-fix12` is a **verified consolidated candidate** on top of
`main` + all landed fix12 helper slices; docs/owner-review commit `37c5ff0b`
and the final report commit `3011405c` sit on top of `2e409c98`. It
integrates and cross-checks the F1–F8/P03-C slices from agents 50, 18, 60, 4,
15, 20, 30, 44, 48, 55, 24 (and already-present a22 `add_battle_xp`) and adds
independent audits, refreshed golden pins, a23 lifecycle probe v2 (61/61 on
the candidate), original-exe par03 audits (216/216 independent audit, 171/171
boundary + 7/7 defect probes, `p07_validate.py --exe` OVERALL PASS), full host
`ctest` **201/201**, parity Python suite **329 tests OK (4 skipped)**, and an
independent build/test review of owner head `origin/agent-20/fix12`
`c73d1677` (195/201 ctest, 6 red tests, probe 61/61, `lp=3` residual).

Console/PS4 and live-original runtime gates remain **BLOCKED/PENDING** (not
claimed PASS). Exact remaining blocker items and residual branch differences
are listed under Handoff.

## Findings

### Original-exe facts used (C:\dgps4-cache\original)

Original binary: `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
151,393,064 bytes, sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`.

- **F1/F2 polarity (`MarkFamWon` 0x144e0d530):** returns true only on the
  0->1 `bHasWonAgainstFam` transition. Kismet @4546 switches the T26 result
  script on that value: newly won true -> async `CS_EVENT_010_00`, already-won
  false -> `CS_Battle_Win`. A fresh `full_round` run therefore dispatches
  **`CS_EVENT_010_00` only** at T26 (56 scripts total); `CS_Battle_Win` is
  selected only on a repeat win.
- **T26 decoded commands:** `CS_EVENT_010_00` has 61 exports / 59 executed
  commands with the overkill branch true; `AddCoinBattleWin` -> recovered
  victory coin (`base=800`, `coins=1600`), `HideCoinUI`, `HideOverkillBonus`,
  `ShowLevelUp`, `StartSearchMode(Win=false)`, then Delay(3.0)/Out Coin
  UI/Turn.End -> T26 `ChoiseSkillItem`. `CurveFloat_WinItemDrop` belongs only
  to Start Select Reward Item @7302 -> @3758 and is **not** emitted at T26.
- **HideCoinUI:** `GetAllWidgetsOfClass(WB_MainGame_C)` -> virtual `Out Coin
  UI` (`WB_Coin.End`). Candidate preserves both presentation sinks:
  `out_coin_ui` (push `"out_coin_ui"`) and `call_widget_function` (push
  `"widget_function"`, detail `WB_MainGame.OutCoinUI`); the overkill bridge
  and result-command application call both.
- **HideOverkillBonus gating (a30):** gated by the plan flag
  `runs_hide_overkill_bonus`; default `bIsRecoverCoinFlip=false` path has no
  `WB_CoinFlip` show. Opt-in recover path uses
  `recover_coin_flip_result`/`recover_coin_flip_fix_result` + RNG,
  `WaitDelay=2.000000`, true -> Shuffle/Restart/Turn.End/ChoiseSkillItem T26,
  false -> fall through to Bust.
- **BustPlayer T23/T24/T25:** LP==0 -> `CS_EVENT_020_00` async
  OnCompleted/OnAborted -> `GameOver`; LP!=0 -> `CS_Battle_Lose` async with
  `RemainLife=GetLP()`, `WB_CoinFlip`/`WB_CoinFlipResult` IsFront=RandomBool()
  + `WaitDelay(2.0)`; false -> SearchMode `start(false,false)`; true ->
  Shuffle/Restart/Turn.End -> T26.
- **F5/F7:** GameOver lifecycle waits for async `CS_Battle_GameOver`
  OnCompleted/OnAborted/OnFailed before `WB_GameOver`; `Ending_01` localized
  key `D7C4F3C04187C6B2839848BE2A35306E`, single sync `CS_Battle_GameOver`,
  Delay(5.0), `AchieveEnding(1)`, direct `WB_GameOver` (a60).
- **LP residual (a48, par03):** ctor `0x144d11460` initializes LP=MaxLP=0;
  `ResetOrTransitionCore 0x144e106f0` -> `CalcLevelForXP` -> `ApplyLevelRow
  0x144e05e50` row 1 yields LP=0. Fresh-subsystem GameOver reset trace row is
  `reset_progress_for_new_game ... K[40] @1252 lp=0` (owner c73d1677 still
  emits `lp=3`).
- **Scoring F5 (a44/a15):** `MakeLevelParamsFromRow 0x144e03bd0` emits initial
  growth rows with OldValue == NewValue == current row value (arrow/new
  hidden, no StatUp SE), fixed in `simulate_growth_transition` and the
  recovered scoring model.

### Independent owner review (`origin/agent-20/fix12` = `c73d1677`)

Built in worktree `work\owner_c73` / `work\build_owner_c73` (build OK, 667
targets) and ran host tests, probe and CLI:

- `ctest --test-dir work/build_owner_c73 -C Release --output-on-failure -j 8`:
  **195/201 passed, 6 failed** (rc=8): `gameplay.session_controller`,
  `dg_ps4_runtime_real_flow_tests`, `dg_ps4_runtime_engine_tests`,
  `dg_fix12_agent51_overkill_bridge_tests`, `dg_playthrough_tests`,
  `dg_playthrough_cli`. Root cause: scenario pins in owner tree still expect
  576 entries / 32 ticks / `3a80607ffc002bcb` while owner runtime emits 597
  entries / 153 ticks / `d4693f732f73531a` (`dg_gameplay_session_tests`:
  48/50 tests, 12 failed checks).
- a23 lifecycle probe v2 (original `b1dd7501` probe compiled against owner
  build): **61/61 PASS**.
- Owner r15 default trace: 597 entries, 153 ticks, hash `d4693f732f73531a`,
  37,533 bytes; differs from candidate only in the reset row (`lp=3`) and hash.
- Owner `dg_playthrough.exe`: records 769 / body 767 / final_tick 2795 /
  106,311 bytes, sha256 `a419bbc5...` (lp=3 + summary hash diff).
- Missing on owner vs candidate: a48 LP fix, a44 F5 scoring initial-row
  correction, a55 `B_BP_BYTECODE` slice (RuntimePresentationState result UI,
  routed bp_*/overkill/level_up handlers, VmConfig/StoryScriptRunner BP host
  context, runtime_engine status), a4 HideCoinUI sink/tests, a15 fix03
  scoring corrections + par03 boundary/independent-exe audit tools, a24
  p16_agent38 parity gate repair, a18 F5 slice (owner session target 48/50 vs
  candidate 50/50).
- Owner contains a57 R3 event IDs (`kGameOverSkipGrowth=1022`,
  `kCoinFlipPressed=1023`, `test_fix12_agent57_event_ids.py`,
  `fix12_agent57_event_id_audit.py`) and a13 r2. Candidate already has both
  constants; running owner's `fix12_agent57_event_id_audit.py` against the
  candidate header/cpp gives **7/7 PASS, rc=0** (`event_id_audit_a42.txt`).
  Candidate does not carry the owner-only event-ID test/audit files, so owner
  should retain them when integrating this candidate.
- Recommendation: owner integrates/merges this candidate (or cherry-picks the
  listed slices + refreshed pins) to turn owner ctest red -> green.

## Changes

Consolidated commits on `agent-42/help-fix12` (all merged/applied on the
helper branch only; no changes to `main`, `.agent/**`, `bin/**`, or other
reports):

- `831f446d` a50 F1/F2 slice.
- `4d83408e` a18 F5 slice.
- `6efc943b` a60 F7 `Ending_01`.
- `3a2c86c3` a4 HideCoinUI sink slice.
- `38e7891e` a15 fix03 scoring corrections + par03 boundary / independent-exe
  audit tools.
- `22996bcb` a20 F1/F2 union + a30 Kismet gates (bIsRecoverCoinFlip,
  HideOverkillBonus flag, out_coin_ui sink; pins/evidence).
- `d7700729` a44 F5 scoring initial growth rows old==new + test.
- `8f9d4bd9` a48 LP residual fix (ctor LP=MaxLP=0, remove `initial_lp`, reset /
  new game recompute via CalcLevelForXP -> DT row LP) + tests/evidence.
- `b5294035` a55 `B_BP_BYTECODE` slice (RuntimePresentationState result-UI
  state, routed bp_*/overkill/level_up handlers, VmConfig/StoryScriptRunner BP
  host context `bp_main_game_widget_count`, runtime_engine status).
- `5d872976` refreshed `analysis/gameplay/r15_full_round_trace.txt`,
  `analysis/parity/p20_full_playthrough.trace.jsonl`,
  `analysis/parity/p20_trace_golden.json`, p20 audit pins/tests.
- `da89203f` cherry-pick a24 p16_agent38 parity gate repair (`a9d1d9c7`):
  p06 gate emitter, D1 fam golden, host gates.
- `2e409c98` refreshed p20 agent21 reference-flow oracle/pins/evidence
  (597/153, save tick offset +626 / load +628, 597 step events); committed
  probe evidence.
- `37c5ff0b` refreshed stale docs/tests prose to actual 597/153/769/106311/
  `f1d10c...` values (session_controller.md, parity_playthrough.md, stale test
  comments) + owner c73 review evidence under
  `reports/evidence/fix12/agent-42/`.
- Evidence added under `reports/evidence/fix12/agent-42/`:
  `p07_validate_exe.txt`, `par03_boundary_audit.{json,txt}`,
  `par03_independent_exe_audit.{json,txt}`,
  `a23_lifecycle_probe_v2_a42.json`, `a23_lifecycle_probe_v2_owner_c73.json`,
  `event_id_audit_a42.txt`, `playthrough_fresh_summary.json`,
  `p20_trace_validate.txt`, `p20_trace_check_golden.txt`,
  `p20_agent31_check.txt`, `p20_agent47_audit.txt`, `owner_c73_review.md`,
  `owner_c73_ctest.txt`, `owner_c73_r15_full_round.txt`.

### Refreshed canonical pins (candidate tree)

- r15 full round: **597 entries, 153 ticks, hash `a6ce4727d645f155`**,
  37,533 bytes LF, sha256
  `c009aa85752418c7c8854ecd2d9c2d5b400b57ae0952af46edef0dcdd255f606`;
  seed 12345: 597 entries / 153 ticks / hash `581e1b878bc2cfbb`, 37,533 bytes,
  sha256 `befad2421247dd0b355a3fcfed26dca86a03928780b3efcf2cf937c2e21bc9d2`.
- p20 full playthrough: **769 records, 767 body, final_tick 2795**, 106,311
  bytes, sha256 `f1d10cbae8fd421ed3849d76ebfe03b516045779e7d93b83eb03799a61adbe12`,
  13 audio (4 BGM + 9 one-shot), 595 event, 39 input, 8 save, 32 ui, 2 video,
  597 session entries / 153 session ticks / 56 script executions /
  974 script commands / 0 faults; deterministic across two fresh runs
  (`work\pt_cli_out` and `work\pt_cli_out2` identical sha256).
- p20 golden: 2,596 bytes, sha256
  `785321325f829c1ec6906f578bea9cf25c7281cad858ff32626a0453cc3531d9`;
  cue counts audio 13 / event 595 / input 39 / save 8 / ui 32 / video 2.

## Verification

All commands run on this RDP against the branch working tree unless noted.

| Check | Command | Result |
| --- | --- | --- |
| Build | `cmake -S repo -B work\build_a42 -G Ninja -DCMAKE_BUILD_TYPE=Release` + `cmake --build work\build_a42 -j 8` | OK (incremental final build 9 targets linked) |
| Full host ctest | `ctest --test-dir work\build_a42 -C Release --output-on-failure -j 8` | **201/201 passed**, 0 failed (rc=0) |
| Python parity suite | `python -m unittest discover -s tests\parity -p "test_*.py"` | **329 tests OK (skipped=4)** |
| p20 agent21 | `python -m unittest tests.parity.test_p20_agent21_reference_flow` with `DG_P20_21_BUILD_DIR=...work\build_a42` | 16/16 tests OK; evidence regenerated: oracle_all_passed true, 63 checks, records 817, sha256 `f0c5b60007553506...`, deterministic true |
| p16 agent38 repair | a24 tests | 18/18 OK (slice commit `da89203f`) |
| p16 agent52 literals | `python tests\gameplay\test_p16_agent52_generated_data_literals.py` | 20 tests OK |
| p16 agent45 / agent4 | `python tests\gameplay\test_p16_agent45_signed_number.py`, `test_p16_agent4_result_ui_audit.py` | 8 tests OK / 20 tests OK |
| Session target | `work\build_a42\bin\dg_gameplay_session_tests.exe` | 50/50 tests passed |
| p07 validate --exe | `python tools\gameplay\p07_validate.py --exe` | **OVERALL PASS**: hashes 5/5, vectors 476/476 units=30, dossier 30/30, constants 111/111, exe 88/88 + data 14/14, sha256 `9c657b78...` size 151,393,064 |
| par03 boundary audit | `python tools\parity\par03_boundary_audit.py --harness ..\work\build_a42\bin\dg_p16_agent5_scoring_conformance.exe --vectors analysis\parity\par03_boundary_vectors.json --out ...` | **BOUNDARY_PASS**: vectors=171 checks=178 boundary=171/171 pass (0 fail) defect_probes_fixed=7/7 open=0 |
| par03 independent exe audit | `python tools\parity\par03_independent_exe_audit.py --exe <original exe> --candidate-root C:\dgps4-a42\repo --data-dir C:\dgps4-a42\work\ge_out_a42\data --out ...` | **PASS**: checks=216 passed=216 failed=0 (8 groups 100%); fresh extraction `run_extract.ps1` 59 data files, validate 11,778 checks OK |
| a23 lifecycle probe v2 | adapted work copy (`work\probe_a23`, changes: removed `snap.initial_lp`, set `snap.max_lp=lp`, added `call_widget_function` override) via `run_probe.ps1 -BuildDir work\build_a42 -CandidateRoot repo` | **61/61 PASS** (`f5_gameover` 8/8, `f7_ending_01` 6/6, `f1_f7_bustboth_t27` 11/11, `f2_bustbartender_t26` 18/18, `f2_bustbartender_t26_fam_already_won` 18/18); includes out_coin_ui sink, no WB_MainGame hide, no WinItemDrop, result command order, HideOverkillBonus without overkill |
| Event-ID audit (owner script) | `python work\owner_c73\tools\parity\fix12_agent57_event_id_audit.py --header repo\src\gameplay\main_game_session.h --cpp repo\src\gameplay\main_game_session.cpp` | 7/7 PASS, rc=0 |
| p20 trace validate | `python tools\parity\p20_trace_tool.py validate --trace analysis\parity\p20_full_playthrough.trace.jsonl` | **PASS** records=769 sha256 `f1d10c...` bytes=106,311 |
| p20 golden | `python tools\parity\p20_trace_tool.py check-golden ...` | **PASS** |
| p20 agent31 acceptance | `python tools\parity\p20_agent31_acceptance.py check/run ...` | **PASS** (schema, canonical_bytes, source_port, summary_ok, screens, cues, save_load_roundtrip) |
| p20 agent47 audit | `python tools\parity\p20_agent47_scoring_flow_audit.py --trace analysis\parity\p20_full_playthrough.trace.jsonl` | **79/79 PASS**; its unittest 9 tests OK |
| a22 add_battle_xp | `git merge-base --is-ancestor e2019bb3 HEAD` rc=0 | present (commit `e2019bb3` + follow-up `bfffe9f8`/`accfae15`/`c30eff0a` in ancestry); `MemoryProgressService::add_battle_xp` recovered semantics included and covered by ctest |
| Owner head review | worktree `work\owner_c73`, build `work\build_owner_c73`, ctest + probe | build OK; ctest **195/201, 6 failed**; probe 61/61; r15 `d4693f732f73531a` (`lp=3`); p20 `a419bbc5...` |

## Handoff / Next steps

### What owner (agent-20) should do

1. Merge/supersede `agent-42/help-fix12` into `agent-20/fix12` (or cherry-pick
   commits `831f446d`, `4d83408e`, `6efc943b`, `3a2c86c3`, `38e7891e`,
   `22996bcb`, `d7700729`, `8f9d4bd9`, `b5294035`, `5d872976`, `da89203f`,
   `2e409c98`, `37c5ff0b` plus this report). In particular take the refreshed
   597/153 pins and r15/p20 artifacts so owner ctest goes 195/201 -> 201/201.
2. Keep owner-only a57 R3 event-ID test/audit files
   (`tests/parity/test_fix12_agent57_event_ids.py`,
   `tools/parity/fix12_agent57_event_id_audit.py`) — candidate constants match
   (7/7 audit PASS) but the files are absent on the helper branch.
3. Preserve both PresentationService sinks (`out_coin_ui` and
   `call_widget_function` detail `WB_MainGame.OutCoinUI`) when resolving any
   merge conflict; both are exercised by probe v2.
4. Re-run after merge: `ctest` (201/201), parity unittest discover (329 OK /
   4 skipped), p07 `--exe`, par03 boundary + independent exe audits, p20 trace
   validate/check-golden/agent31/agent47, a23 probe v2, agent21 flow tests.

### Deliberate residuals / branch differences (not silently merged)

- a12 TiltBoard board-state slice, a49 R4, a50 F7 Retry/Title `cf2ca141`, a56
  `a9db40f0`, and a57 R3 golden refresh (589-entry tree) are not merged here
  because this candidate carries the later a48 LP fix (597-entry tree). Owner
  can cherry-pick them if their behavior is still desired, then refresh pins
  once.
- a25 r3 note claiming HideCoinUI -> `WB_Coin.End()` / hide `WB_MainGame` is
  represented in the candidate by the ideal `out_coin_ui` sink +
  `widget_function` sink (probe confirms `hide_widget:WB_MainGame` count 0,
  `out_coin_ui:WB_MainGame` count 1).
- `cs_battle_win` / `CS_EVENT_010_00` both remain available; default fresh
  full round dispatches `CS_EVENT_010_00` only (a57 R3 589-tree golden and
  older docs that assumed CS_Battle_Win at T26 are historical).

### Open technical blockers (honest, not PASS)

- **Live-original runtime capture BLOCKED (`B_RUNTIME_CAPTURE`):** no WARP /
  live PS4 / original-game execution capture available on this host, so
  original-vs-port parity beyond static exe/Kismet/data evidence and host
  traces cannot be marked PASS. Console/PS4 on-hardware verification remains
  PENDING/BLOCKED.
- **F2 T26 double-award (`B_BUST_BRANCH`/`B_RUNTIME_CAPTURE`):** decoded
  `AddCoinBattleWin` script command vs BustBartender PopCoin continuation
  (localcall @5828 dynamic caller unresolved; Delay(3.0)@1687 -> Out Coin UI
  @1485 -> OnPressedAccept @1521; PopCoin reachable from EventReceived @5828
  / WaitGameplayEvent `SkillItem.Selected` pushed by Start Select Reward Item
  @7302). Host currently models the continuation as statically unlinked from
  the @6117 Bust path and records Delay(3.0)/coin_ui/Turn.End; the a55
  `B_BP_BYTECODE` slice adds BP host context/result-UI state, but bytecode-level
  proof of a second reward path needs a live-original event trace.
- **Synchronous vs decoded Delay/Wait timing gap:** host ticks model
  WaitDelay(2.0)/Delay records deterministically; real frame timing is not
  captured from the original runtime.
- **OnAborted/OnFailed routing:** BustBartender/BustBoth route
  OnCompleted/OnAborted/OnFailed to the same continuation (stall avoidance),
  while the original Kismet callbacks are `K2_EndAbility` no-op pops; exact
  abort semantics remain to be confirmed with live runtime evidence.
- **PS4/Orbis build & console run:** not executed in this helper session
  (host Windows only).

### Evidence locations

- Branch commits + this report (`reports/helpers/fix12-agent-42.md`).
- `reports/evidence/fix12/agent-42/` (all raw audit outputs and probe JSONs).
- Reference peer evidence directories: `reports/evidence/fix12/agent-50/`,
  `agent-24/`, `agent15*`, `agent-23/`, `agent-25/`, `agent-48/`, `agent-54/`,
  `agent-57/`.
- Work artifacts on this RDP (not committed): `work\build_a42`,
  `work\ge_out_a42\data`, `work\probe_a23`, `work\probe_a23_orig`,
  `work\probe_a42_v2.json`, `work\owner_c73`, `work\build_owner_c73`.
