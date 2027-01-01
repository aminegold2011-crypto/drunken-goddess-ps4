# fix12a — F1/F2 coin flow & reward wiring (BustBoth T27 CS_Battle_Draw, BustBartender T26 MarkFamWon polarity, HideCoinUI/out_coin_ui, abort/fail routing, script command ordering)

## Summary

OWNER delivery for board task `fix12a` (agent-25), branch `agent-25/fix12a`,
based on the latest integration base `origin/agent-20/fix12` @ `f6a226f7`
(newer than the brief's `c73d1677`; `f6a226f7` already carried the a20/a57/a50
F1/F2 union, `out_coin_ui`, a44 `hide_coin_ui_count` x2, the a14 pin tool and
the retry-save state machine). Integrated and verified on top of it:

- agent-6 `6ac1cd76` (a6 decoded result ordering / HideCoinUI pins),
- agent-56 `a59ed049` (a56 T27 `RestartMainGame` keeps round/level runtime),
- agent-28 `60d3b6b2` (a28 distinct abort/fail no-op handler routing),
- agent-34 `782f954f` (a34 decoded result-script body executes before
  `script_completed`; adapted to the 7-argument `run_script` contract),
- agent-9 `f8db4ee9` + agent-17 `75c2f4aa` saved-progress -> session bridge
  and post-round write-back (ported onto `f6a226f7`),
- agent-30 `733f5737` (`AddCoinBattleWin` `pop_coin_ui("WB_MainGame")` sink and
  `CS_EVENT_110_00` FamOverkill AddCoin gate),
- agent-19 `a0353c17` (decoded `HideCoinUI -> HideOverkillBonus -> HideCoinUI`
  order audit tool + exact-order regression test; a6/a44's plan-based
  before/after interleave kept as the single implementation),
- agent-52 `ee6133ae` (a53 polarity evidence + a52 independent audit tool),
- agent-47 `fd10c118` (integrated verification: fresh traces/golden/pins,
  bridge temp-dir collision fix, reference-flow refresh, a28 audit update,
  original-Kismet probe digest, test tooling).

All 205 host ctest targets pass on `work\build_fix12a` (Ninja, Release,
MinGW g++ 14.2.0, CMake 3.31.6, Python 3.12.10). Fresh pins on this tree:
r15 full round **598 entries / 153 ticks / hash `84d8b725fc947348`** (seed
12345: 598 / `e8295db5d337a882`); p20 host playthrough **770 records / 768 body
/ sha256 `a079ce1b51189c0b977fe4e5133f6faf527a3a66a65227db30c38b8b19928f77`**;
reference flow **818 records, sha256 `e11f4bbe...`, 63/63 oracle checks**.
Original-exe/Kismet evidence is committed from the helper branches/evidence
(a47 probe digest, a53/a52 audits, a30 Kismet dump). Re-probing the original
exe on this RDP is **BLOCKED** (no local `C:\dgps4-cache\original`); console /
live PS4 capture remains **BLOCKED**. No fake passes are claimed.

## Findings

1. **BustBoth / T27 `CS_Battle_Draw` coin flow (confirmed).** Original
   `GA_MainGameState_BustBoth` binds OnFailed @508 / OnAborted @532 /
   OnCompleted @556 / OnStarted @580 to `RunScriptAsync(CS_Battle_Draw)`;
   failure and abort are `K2_EndAbility` no-ops with no script commands, coin,
   UI or restart (a28/a47 probe evidence). Decoded top-level order (48
   commands): `AddCoinBattleWin@26` (PopCoinUI -> Delay(0.5) ->
   CalcVictoryCoinReward -> AddCoin) -> `HideCoinUI@30` ->
   `RestartMainGame@45` -> `StartGamePhase` (T27 keeps the same round/level
   runtime; not `WB_Ending_Kari`/`mark_fam_won`). Port records decoded
   `script_command` rows inside the script body **before** `script_completed`
   and only the completion continuation runs `restart_main_game`/
   `start_game_phase` T27.
2. **BustBartender / T26 order and MarkFamWon polarity (confirmed).**
   `bIsRecoverCoinFlip` defaults false (original BoolProperty constructor
   writes false); the default path takes Bust @6168 -> MarkFamWon @4349 ->
   SwitchValue @4546 (no `WB_CoinFlip_C` @4963). Original exe `MarkFamWon`
   `0x144e0d530` returns true iff `+0x1b8` transitions 0->1; `0x144e106f0`
   clears it. Fresh save -> TRUE -> `CS_EVENT_010_00`; already `fam_won` ->
   FALSE -> `CS_Battle_Win`. Saved-progress bridge seeds the session from
   `GameData.sav` (`bHasWonAgainstFam`, `AchievedEndingIDs`) on Continue and
   resets on New Game, then writes post-round state back (a9/a17).
3. **HideCoinUI / PopCoinUI sinks (confirmed).** Decoded `HideCoinUI` invokes
   `WB_MainGame` widget function `OutCoinUI()` (`out_coin_ui("WB_MainGame")`),
   not a widget hide. `CS_EVENT_010_00` runs **two** `HideCoinUI` occurrences
   (exports 35 @20 and 36 @41) with `HideOverkillBonus` @21 between them; the
   port now records `HideCoinUI -> HideOverkillBonus -> HideCoinUI` (before
   the a6/a44/a19 fix it emitted both HideCoinUI rows back-to-back, or the
   body after `script_completed`). `BP_ChobiCommand_AddCoinBattleWin_C`
   enumerates `WB_MainGame_C`, calls `Pop Coin UI` @310 (WB_MainGame pc60 ->
   WB_Coin.Start) before Delay(0.5)/reward; the new `pop_coin_ui` sink records
   this. `CS_EVENT_110_00` places both `ShowOverkillBonus_0` @39 and
   `AddCoinBattleWin_C_0` @40 on the FamOverkill true branch (If_1 @7 ->
   Jump_0 -> Label_2); false path Jump_1 @22 -> Label_3 @48 skips them, so
   AddCoin there requires `overkill_excess > 0`.
4. **Abort/fail routing (confirmed).** a28 gives `BustBothState`/
   `BustBartenderState` dedicated `on_script_aborted`/`ScriptDone{}` on_failed
   callbacks (Kismet no-ops: store Instance + PopExecutionFlow / K2_EndAbility
   @10) instead of reusing the completion continuation. `run_script` now
   passes `on_executed` as the 7th argument so the decoded body runs inside
   the script before `script_completed` on success and is skipped on abort/
   failure; the completion continuation does not run on abort.
5. **Saved-progress bridge / write-back (confirmed).** `restore_saved_progress`,
   the 4-argument `run_full_round_scenario`, `SearchRuntime::
   reset_saved_fam_won_for_new_game` / `apply_round_progress_to_saved_profile`
   and `RuntimeEngine` seed/write-back status fields are wired. Full-round
   ends with `mark_fam_won=true` then GameOver retry `reset_progress_for_new_game`
   so persisted `has_won_against_fam` is false and persisted ending count is
   refreshed; seeded `{1,2}` dedupes re-achieved ending 1. Bridge test uses a
   unique per-invocation temp dir (a47 fix for concurrent ctest/audit
   collision).
6. **Stale pins / integration conflicts resolved.** Initial ctest after the
   merges had 7/205 failures, all stale pins (expected 597 / `a6ce4727d645f155`,
   bridge test expected 577 / `c98f26a4ad3313af`/`c187ff5fc44a2794`), not
   logic failures. Measured fresh values match a47's independent integrated
   measurements. `main_game_session.cpp` conflict between a30's build and
   a19's loop was resolved to the single plan-based before/after interleave
   with a30's `pop_coin_ui`; the 6th `run_script` argument is spelled
   explicitly `ScriptDone{}` (a28 audit expects it). a19's committed postfix
   evidence was refreshed to the current trace hash `84d8b725fc947348` and its
   test pin updated.

## Changes

Branch `agent-25/fix12a` commits (base `origin/agent-20/fix12` @ `f6a226f7`):

- `bfbcd4bd` — cherry-pick a6 `6ac1cd76` decoded result ordering/pins.
- `9e353b6f` — cherry-pick a56 `a59ed049` T27 restart keeps round/level.
- `5c187a6d` — cherry-pick a28 `60d3b6b2` dedicated abort/fail handlers.
- `6ed3fe0f` — cherry-pick a34 `782f954f` decoded body before
  `script_completed` (conflicts resolved to keep a28 abort handlers and the
  7-arg `run_script` contract).
- `5226584c` — port a9 `f8db4ee9` saved-progress bridge and a17 `75c2f4aa`
  write-back onto `f6a226f7` (`src/gameplay/saved_progress_bridge.h`,
  `main_game_session.*`, `search_runtime.*`, `runtime_engine.*`, bridge test
  + CMake target `dg_fix12_agent9_saved_progress_bridge_tests`, audit tool
  `tools/parity/fix12_agent9_save_load_f2_f7_audit.py` + parity test).
- `4f5ce753` — cherry-pick a30 `733f5737` `pop_coin_ui` sink +
  `CS_EVENT_110_00` FamOverkill AddCoin gate (`scoring.h/.cpp`,
  `main_game_session.h/.cpp`, tests/evidence).
- `5c1af8f9` — cherry-pick a19 `a0353c17` exact command-order regression test
  + `tools/parity/fix12a_agent19_result_command_audit.py` + evidence.
- `1b0fe5d8` — cherry-pick a52 `ee6133ae` a53 polarity evidence, a52
  independent audit tool, a9 audit bridge pin adaptation (superseded by a47
  pins below).
- `c3eaa84a` — cherry-pick a47 `fd10c118` integrated verification: refreshed
  r15 trace/p20 trace+golden pins on the integrated tree, a28 audit 7-arg
  update, reference-flow runner/oracle 598, p20 audit pins, pinned test
  updates, original-Kismet probe digest + evidence, report.
- Final owner integration commit — explicit `ScriptDone{}` on the two result
  script calls, docs refreshed (`docs/gameplay/session_controller.md`,
  `docs/parity_playthrough.md`), a19 postfix evidence/test pin refreshed,
  p20/reference-flow/a9/a31 host evidence regenerated, agent-25 evidence
  bundle (`reports/evidence/fix12a/agent-25/*`) and this report.

Behaviour delivered for the brief's acceptance items: real async
`CS_Battle_Draw` PopCoinUI -> Delay(0.5) -> CalcVictoryCoinReward -> AddCoin ->
HideCoinUI -> RestartMainGame flow; T26 order/polarity/gate with opt-in
recover path only; `HideCoinUI` decoded `out_coin_ui(WB_MainGame)` (x2
interleaved on `CS_EVENT_010_00`, x1 on Win/Draw); abort/fail handlers distinct
from completion; decoded commands before `script_completed`; saved-progress
bridge + write-back; all with tests and committed evidence.

## Verification

Environment: Windows RDP `C:\dgps4-a25`, MinGW g++ 14.2.0, CMake 3.31.6,
Ninja, Python 3.12.10. Build dir `C:\dgps4-a25\work\build_fix12a`:

```powershell
cmake -S repo -B work\build_fix12a -G Ninja -DCMAKE_BUILD_TYPE=Release `
  -DCMAKE_C_COMPILER=C:/mingw64/bin/gcc.exe -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe
cmake --build work\build_fix12a -j 8          # exit 0
ctest --test-dir work\build_fix12a --output-on-failure -j 6   # 205/205 passed
work\build_fix12a\bin\dg_gameplay_session_tests.exe           # 62/62 tests passed
work\build_fix12a\bin\dg_scoring_tests.exe                    # 17/17 tests passed
work\build_fix12a\bin\dg_fix12_agent9_saved_progress_bridge_tests.exe  # all passed
work\build_fix12a\bin\dg_fix12_agent51_overkill_bridge_tests.exe       # PASS
work\build_fix12a\bin\dg_gameplay_session_trace.exe full_round --seed 20261229
  # 598 entries, ticks=153, hash=84d8b725fc947348
work\build_fix12a\bin\dg_gameplay_session_trace.exe full_round --seed 12345
  # 598 entries, ticks=153, hash=e8295db5d337a882
work\build_fix12a\bin\dg_playthrough.exe --repo-root repo --out work\pt_fix12a
  # ok=1 records=770 body_records=768 final_tick=2795 final_screen=load
  # sha256=a079ce1b51189c0b977fe4e5133f6faf527a3a66a65227db30c38b8b19928f77
python tools\parity\p20_trace_tool.py check-golden --trace work\pt_fix12a\trace.jsonl `
  --golden analysis\parity\p20_trace_golden.json    # PASS a079ce1b... 770 records
python tools\parity\fix12_pin_consistency_audit.py --repo-root . --build-dir work\build_fix12a `
  --json-out reports\evidence\fix12a\agent-25\pin_consistency.json
  # verdict=PASS, 40 checked, 0 stale/missing; r15 598/153/84d8b725fc947348,
  # p20 770/768 sha a079ce1b..., golden OK
python tools\parity\fix12_agent9_save_load_f2_f7_audit.py --repo-root . `
  --build-dir work\build_fix12a --out reports\evidence\fix12a\agent-25\a9_save_load_audit.json
  # pass=1 checks=26/26 skipped=0
python tools\parity\fix12a_agent19_result_command_audit.py --repo . `
  --json-out reports\evidence\fix12a\agent-25\a19_result_command_audit.json
  # PASS: 1 run, 7 checks, 0 mismatches (trace hash 84d8b725fc947348);
  # order ShowOverkillBonus, AddCoinBattleWin, HideCoinUI, HideOverkillBonus,
  # HideCoinUI, ShowLevelUp, StartSearchMode; commands_before_script_completed=True
python tools\gameplay\fix12a_agent28_abort_callback_audit.py --json reports\evidence\fix12a\agent-25\a28_abort_audit.json
  # 45/45 checks ok (7-arg calls, ScriptDone{} on_failed, execute_script_body)
python tools\parity\fix12_agent53_f2_markfamwon_polarity_audit.py --repo . --skip-exe --quiet `
  --json-out reports\evidence\fix12a\agent-25\a53_polarity_skip_exe.json
  # checked=16 passed=16 failed=0 skipped=19 -> PASS
python tools\parity\fix12_agent6_coin_flow_order_audit.py --repo . --quiet `
  --json reports\evidence\fix12a\agent-25\a6_coin_flow_order.json
  # PASS: 93/93 checks
python tools\parity\p20_agent47_scoring_flow_audit.py --trace work\pt_fix12a\trace.jsonl `
  --json-out reports\evidence\fix12a\agent-25\p20_scoring_flow_audit.json
  # checks passed: 79/79, RESULT: PASS
python tools\parity\fix12_agent57_overkill_branch_audit.py --json-out reports\evidence\fix12a\agent-25\a57_overkill_branch.json
  # verdict PASS 17/17 checks failed []
python tools\parity\fix12_script_command_spec.py --repo . --skip-exe --quiet
  # PASS: 81 script checks, 0 exe checks (exe skipped)
python tools\parity\fix12_condition_default_probe.py --repo . --skip-exe
  # PASS: 11/11 offline checks, 0/0 exe checks
python tools\gameplay\fix12a_agent56_restart_audit.py --repo . --json
  # 5/6 passed; only failure = missing original exe (offline checks 5/5 PASS)
python tools\parity\p20_agent21_reference_flow\run_reference_flow.py --repo-root . `
  --build-dir work\build_fix12a --work-dir work\ref_flow_fix12a --runs 2 `
  --output work\ref_flow_trace.jsonl --evidence work\ref_flow_evidence.json
  # records=818 bytes=146463 sha256=e11f4bbe267915424eb89d1c14a4680f7038263a9c75ea1d4ee381728bae0219
  # runs=2 deterministic=true checks=63 passed; evidence refreshed in analysis/parity/
python -X utf8 -m unittest discover -s tests/parity -p "test_*.py"
  # Ran 407 tests ... OK (skipped=8)
```

Evidence bundle: `reports/evidence/fix12a/agent-25/` (ctest log, build tail,
pin/a9/a19/a28/a53/a6/a56/a57/p20 scoring/condition/spec outputs, reference
flow evidence, direct test outputs, parity unittest log). Additional committed
helper evidence referenced: `reports/evidence/fix12a/agent-47/` (fresh traces,
golden, original-Kismet probe digest 22/22, a28/a53/a9/a47 audits, pin audit),
`reports/evidence/fix12a/agent-52/`, `reports/evidence/fix12a/agent-30/`,
`reports/evidence/fix12a/agent-19/`, `reports/evidence/fix12/agent-53/`.

Failures / limits observed honestly on this RDP:

- Initial ctest run had 7/205 failures from stale pins left by earlier helper
  branches on the pre-a34/a47 tree (597/`a6ce4727d645f155` vs measured
  598/`84d8b725fc947348`; bridge expected 577/`c98f26a4ad3313af` or
  `c187ff5fc44a2794`); resolved by integrating a47's refresh + regenerating
  evidence; final ctest is 205/205.
- `fix12a_agent52_polarity_bridge_audit.py --repo-root .` FAILs locally with
  `exe.present: missing original exe` because `C:\dgps4-cache\original` is not
  present on this RDP; its original-exe evidence was produced on the helper
  RDP (`reports/evidence/fix12a/agent-52/fix12a_agent52_polarity_bridge_audit.json`,
  42/42).
- `fix12_agent53_f2_markfamwon_polarity_audit.py` exe checks (19) skipped
  locally for the same reason; offline 16/16 pass. `fix12_script_command_spec`
  offline 81/81; `fix12_condition_default_probe` offline 11/11;
  `fix12a_agent56_restart_audit` exe check skipped/failed with missing exe
  (offline 5/5 pass). `fix12a_agent47_original_kismet_probe.py` was not
  re-run (needs the original probe JSON); a47's committed digest (22/22) and
  Kismet excerpts are the evidence.
- Console / live PS4 runtime capture is **BLOCKED** (no PS4 hardware in this
  task; host-only verification claimed).

## Handoff / Next steps

- Integrator (a20): merge/cherry-pick `agent-25/fix12a` (final commit at tip)
  onto `agent-20/fix12`; all helper slices listed above are included. If main
  integrates other slices later (a21 F5 OnFailed 6th-arg, a44 scoring, a41/a11
  F7), run `python tools\parity\fix12_pin_consistency_audit.py --repo-root .
  --build-dir <build> --refresh` once on the final merged tree and regenerate
  p20/reference-flow evidence, then re-run ctest 205/205.
- Original-exe / Kismet re-probe on a machine with `C:\dgps4-cache\original`:
  `fix12a_agent52_polarity_bridge_audit.py --original-root ...` (expect 42/42),
  `fix12_agent53_f2_markfamwon_polarity_audit.py --exe ...` (expect 16+19
  checks pass), `fix12_script_command_spec.py --exe ...` (exe checks 7/7),
  `fix12_condition_default_probe.py --exe ...` (exe checks 7/7),
  `fix12a_agent56_restart_audit.py --exe ...` (6/6),
  `fix12a_agent47_original_kismet_probe.py --probe-json <state_probe json>`.
- Console verification: run the PS4 build and capture the T26/T27 coin flow
  on hardware; not performed in this host task (BLOCKED).
