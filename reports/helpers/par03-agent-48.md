# par03 — P03-B: result/session state machine parity audit (agent-48 helper)

## Summary

Independent P03-B review of the candidate main-game result/session controller
(`src/gameplay/main_game_session.cpp` / `.h`, pinned at
`origin/agent-2/p95` @ `2c594d427ecd8ce812937b0572227aa940326d69`) against the
recovered original-game evidence:

- `analysis/gameplay/bar_state_machine_recovered.json` (22 states, 42 transitions)
- `analysis/gameplay/event_scripts_decoded.json` (decoded ChobiScript exports/exec order)
- `analysis/gameplay/scoring.json` (legacy p07 blueprint logic for GA_MainGameState_* / WB_GameOver / WB_Ending_Kari)
- `analysis/gameplay/scoring_recovered.json` (p07 dossier U08/U12/U13/U14/U16)
- `src/gameplay/scoring_recovered_data.inc` (`kResultFlowJson`)
- original exe `PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
  (151,393,064 B, sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, image base `0x140000000`)

**Verdict: PARTIAL / MISMATCH.** The transition table is a faithful 42/42 copy
(IDs, endpoints, confidence/status all match), the coin formula / p07 dossier
and target build/tests pass, and the normal/challenge GameOver retry+title
navigation paths match the recovered original order. However the candidate
session host has **confirmed static mismatches** in the result flow itself:
script commands are recorded but never executed or parameterized
(`MemoryScriptRunner` only stores `{script, async}`), BustBoth/T27 never awards
or hides coin UI (original `CS_Battle_Draw` runs `AddCoinBattleWin` +
`HideCoinUI` before restart), BustBartender/T26 records its coin/state actions
after the result scripts and skips the original Delay 3s / WinItemDrop timeline /
Overkill/LevelUp UI / StartSearchMode commands, BustPlayer/T23 transitions to
GameOver before async `CS_EVENT_020_00` completion, T24/T25 omit script args
(`RemainLife=GetLP()`), coin-flip UI/RNG/2.0s delay, and CS_Battle_Lose
handling, and GameOver shows `WB_GameOver` immediately instead of in the
`RunScriptAsync(CS_Battle_GameOver)` OnFailed handler with the WB_GameOver
gauge/save/choice lifecycle. Runtime resolution of the script-command semantics
(e.g. whether original BustBartender double-awards via state `AddCoin` +
script `AddCoinBattleWin`) remains blocked on `B_RUNTIME_CAPTURE`,
`B_BP_BYTECODE`, `B_BUST_BRANCH`, `B_RETRY_OPTION_BYTES`.

## Findings

All evidence is machine-checked by
`reports/evidence/par03/agent-48/p03b_compare.py` against the probe output
`p03b_session_probe_output.txt`; full detail is in
`reports/evidence/par03/agent-48/p03b_evidence_summary.json`.

### Passed / matching items

- **42/42 transition table match** (`PASS`): `transition_specs()` exposes 42
  transitions T01–T29/G01–G13; IDs, `from`/`to` endpoints and confidence/status
  match `bar_state_machine_recovered.json` exactly. Status counts: 39
  `confirmed`, 1 `confirmed_call_partial_guard` (T12), 1 `confirmed_dev_path`
  (G13), 1 `blocked_reclassified` (T29). T24 label/destination, T27 terminal
  `CS_Battle_Draw`, T28 `WB_GameOver (UI)` and T29 `Ending_01 / Ending_02 /
  blocked_reclassified` are all present as recovered.
- **Deterministic full-round trace** (`PASS`):
  `dg_gameplay_session_trace.exe full_round` (exit 0) produced 33,305 B / 564
  lines, ticks=32, hash `be9a6e1aeb039f74`, sha256
  `67354120b0b0a0e008dce64db2f0f6f3255f35c8c21044056040e29b3da3f2`, byte-identical
  to committed `analysis/gameplay/r15_full_round_trace.txt`.
- **Scoring formula/dossier** (`PASS`): `p07_validate.py --exe <original exe>`
  exit 0 — hashes 5/5, vectors 414/414 (30 units), dossier 30/30 (18 resolved,
  12 partial, 0 blocked), constants 111/111, exe checks 88/88 + data_checks
  14/14, OVERALL PASS. p16 agent-5 conformance harness 414/414 + 72/72 extra
  vectors PASS, 486 records, 0 parse errors. Probe BustBartender host formula:
  base=100, rule1, miser → coins=400, coin 5→405 (`last_coin_delta=400`).
- **GameOver retry/title navigation (traced paths)** (`PASS`, partial for
  untraced branches): retry order matches `gameover_retry →
  reset_progress_for_new_game (lp=3) → async_save_data → set_b_start_new_game
  (true) → transition G10` with navigation to
  `/Game/Bacchus/Maps/Sandbox/MainGame/LV_Sandbox_MainGame` options
  `From=NewGame?`; `challenge_choice_only` starts `set_b_start_new_game=false`
  and `options=<empty>`; title order is `gameover_title → transition G11 →
  /Game/Bacchus/Maps/Boot.Boot From=Menu?`, `level_exited=true`, `depth=0`.
  These match `scoring.json` WB_GameOver On Retry/On Title pins (@1252, @1324,
  @1396-1425, @1466, @1494, @1594) and p07 U16.
- **GameOver choice dialog text/policy** (`PASS` with one doc conflict noted):
  probe emits `choice_dialog(left=SYS_05BTN_END_000,
  right=SYS_05BTN_TTL_000, use_money=false,
  retry_text_resolved=true)`; this matches p07 U16 `ResolveRetryButtonText
  @0x144e65ec0` and `kResultFlowJson.game_over_choice` (UseMoney=false) and
  **disagrees** with the legacy `scoring.json` WB_GameOver prose (`UseMoney=true`)
  — the legacy line is flagged as a doc conflict, and the candidate implements
  the recovered native `UseMoney=false`.
- **Build/tests** (`PASS`): Release build exit 0; `ctest` 198/198 passed
  (27.78 s); `dg_gameplay_session_tests` 29/29, `dg_scoring_tests` 17/17,
  `dg_scoring_recovered_tests` 414/414 + 19/19 NaN/SSE,
  `dg_scoring_ui_tests` 11/11.

### Confirmed mismatches / gaps (`p03b_evidence_summary.json` findings)

1. **P03B-F1 — BustBoth / T27 `CS_Battle_Draw` missing coin grant + HideCoinUI**
   (`MISMATCH`, confirmed static; runtime semantics blocked).
   Original decoded `CS_Battle_Draw`: root-level top commands
   `BP_ChobiCommand_AddCoinBattleWin_C_1` at exec 26 and
   `BP_ChobiCommand_HideCoinUI_C_1` at exec 30, both referenced by no wrapper,
   before `RestartMainGame_1` at exec 45; `Switch_1` cases 0/1 only run
   `SpawnEffect_0` (case 1 unconditional). `kResultFlowJson` bytecode for
   `AddCoinBattleWin` is `PopCoinUI → Delay(0.5) → CalcVictoryCoinReward →
   AddCoin(reward)`; U14 records `CS_Battle_Draw [AddCoinBattleWin, HideCoinUI]
   then restart`. Original `GA_MainGameState_BustBoth` runs
   `RunScriptAsync(CS_Battle_Draw)` and has no direct coin/score calls.
   Candidate probe `bust_both` (intox 8/8, drinks 40/40, coin 5): top
   `PlayDrinkToBoard` depth 1, scripts `CS_Battle_Cheers (sync)`,
   `CS_Battle_Judge_Start (sync)`, `CS_Battle_Draw (async)`,
   `CS_Battle_Start (sync)`, `CS_Battle_Bottle_Wait_Select (sync)`;
   `BUST_BOTH_COUNTS
   victory_coin=0 add_coin=0 draw_script=1 hide_coin_ui=0`, coin stays 5,
   `last_coin_delta=0`, `fam_won=false`. Port never runs
   `CalcVictoryCoinReward`/`AddCoin`/`HideCoinUI` and then restarts. Residual
   blockers: `B_RUNTIME_CAPTURE`, `B_BP_BYTECODE`, `B_BUST_BRANCH`.

2. **P03B-F2 — BustBartender / T26 order and unexecuted script commands**
   (`MISMATCH` in recorded order / effects; coin multiplicity `BLOCKED`).
   Original `GA_MainGameState_BustBartender` blueprint: direct
   `CalcVictoryCoinReward @1596 → AddCoin(reward) @1646 → Delay 3s @1687 →
   TimelineFloat(CurveFloat_WinItemDrop) @3758-3955 → MarkFamWon @4349 →
   RunScript(CS_Battle_Win) @4429`, `ChoiseSkillItem` activation @1088; also a
   `RunScriptAsync` at K[155]@4546 (script identity not pinned in evidence).
   Decoded `CS_Battle_Win` has root-level result commands at exec 26
   `AddCoinBattleWin`, 53 `HideCoinUI`, 54 `HideOverkillBonus`, 60 `ShowLevelUp`
   (plus `StartSearchMode` at 66/79/92); decoded `CS_EVENT_010_00` has exec 8
   `AddCoinBattleWin`, 20 `HideCoinUI`, 21 `HideOverkillBonus`, 41
   `HideCoinUI`, 44 `ShowLevelUp`, 46 `StartSearchMode`; `If_9` (FamOverkill)
   only gates `TiltBoard` + `ShowOverkillBonus` (does not gate AddCoin).
   Candidate probe `bust_bartender` (coin 5, alcohol 20, base=100, rule1/miser):
   top `ChoiseSkillItem` depth 1; script call order indices:
   enter/transition_in=13, `CS_EVENT_010_00` async=18, `CS_Battle_Win` sync=20,
   `victory_coin`(base=100 coins=400 resolved=true)=22,
   `add_coin`(amount=400 coin=5→405)=23, `mark_fam_won`=24, `Turn.End`=25,
   transition_out T26=26. So the candidate invokes both result scripts **before**
   victory_coin/add_coin/mark_fam_won (original state order is coin → delay →
   timeline → mark → RunScript(CS_Battle_Win)); it never executes
   AddCoinBattleWin/HideCoinUI/HideOverkillBonus/ShowLevelUp/StartSearchMode
   effects, skips the Delay 3s, WinItemDrop timeline and Overkill/LevelUp UI.
   Presentation is only `WB_MainGame_DrinkResult`, camera `Near`,
   `coin_display old=5 new=405`, sequence `CurveFloat_WinItemDrop`,
   `WB_MainGame_SelectSkillItem` (data fields, not driven through the script
   VM). Whether the original awards coin once (state direct + script command
   exclusive) or twice (direct AddCoin @1646 plus CS_Battle_Win exec 26
   AddCoinBattleWin) is unresolved: `B_BP_BYTECODE`, `B_BUST_BRANCH`,
   `B_RUNTIME_CAPTURE`. `last_coin_delta=400` is host formula only.

3. **P03B-F3 — BustPlayer / T23 transitions before `CS_EVENT_020_00` completes**
   (`MISMATCH`, confirmed with deferred-script probe).
   Original T23 guard (`bar_state_machine_recovered.json`):
   `EqualEqual_IntInt(GetLP,0)==true: RunScriptAsync(CS_EVENT_020_00) @1089 →
   OnCompleted/OnAborted → GiveAbilityAndActivateOnce(GameOver_C) @100` (Bust
   entry K[36]@633); `CS_EVENT_020_00` is a 63-exec script (HideBoard,
   CameraShake, FadeOut, StartComic, RunScript vomic scripts, dialogues,
   PlayFamAnim, BGM, etc.). Candidate `BustPlayerState::on_enter`
   (`main_game_session.cpp:1759-1816`) calls `run_script("CS_EVENT_020_00", true)`
   without completion gating and replaces with `GameOver` in the same tick.
   Probe `bust_player_lp0_deferred_scripts` (MemoryScriptRunner with
   `complete_async=false`): after enter `top=GameOver depth=1
   pending_scripts=2 last_bust_transition=T23 transition_seen=true
   script_completed_seen=false`; after pump pending_scripts=0 but the
   BustPlayer trace still has no `script_completed` row. Normal probe
   `bust_player_lp0` trace: enter → FAM_LOSE → tag → camera → `lp_check GetLP=0
   true` → script `CS_EVENT_020_00 async` → script_completed → transition T23 →
   GameOver enter → `CS_Battle_GameOver async` → script_completed → growth /
   add_battle_xp / choice_dialog / growth_layout / async_save_data K[32]. Port
   never executes any `CS_EVENT_020_00` effect. Blockers: `B_RUNTIME_CAPTURE`,
   `B_BP_BYTECODE`.

4. **P03B-F4 — BustPlayer / T24/T25 `CS_Battle_Lose` + coin-flip omissions**
   (`MISMATCH / PARTIAL`; T24 stack behaviour host-boundary).
   Original `GA_MainGameState_BustPlayer`: `RunScriptAsync(CS_Battle_Lose)
   @1615` with CBS_ScriptArgs map `RemainLife=GetLP()`; `WB_CoinFlip_C`
   @447/@519, `RandomBool()` → `CoinFlipResult` @3285/@3305, `WB_CoinFlipResult_C`
   `SetBoolPropertyByName('IsFront', CoinFlipResult)` @3378, `WaitDelay(2.0)`
   @3466; branch true → `Shuffle(false) @3965` + glass restart @2504 + Turn.End
   @2857 + `ChoiseSkillItem_C` @3070 (T25); false → SearchModeSubsystem
   `Start(false,false) @3867` + `K2_EndAbility @1988` (T24). Decoded
   `CS_Battle_Lose` (19 exec): only result-ish command is top-level
   `StartSearchMode_1` at exec 18 (`Win=false`); `Switch_1` on
   `BCS_ChobiCondition_RemainLife` only picks dialogue variants; no coin
   commands. Candidate:
   - `SessionContext::run_script` / `MemoryScriptRunner` have no args parameter
     (`main_game_session.h:251-277`, `.cpp:325-336,555-575`), so
     `RemainLife=GetLP()` cannot be passed; `CS_Battle_Lose` is a recorded no-op.
   - `bust_player_lp2_flip_true` (lp=2, injected `ctx.bust_coin_flip_result=true`):
     top `ChoiseSkillItem` depth 1, script `CS_Battle_Lose async`, T25; trace
     `CoinFlipResult=true → shuffle Shuffle(false)@3965 → restart_glasses
     RestartGlassLoop@2504 → Turn.End → T25`; presentation only camera `Near` +
     `WB_MainGame_SelectSkillItem` — **no `WB_CoinFlip` / `WB_CoinFlipResult`
     presentation and no `WaitDelay(2.0)` / `RandomBool` anywhere** in the
     probe output.
   - `bust_player_lp1_flip_false` (direct enter at depth 1): T24, end_ability;
     `top=` empty, depth 0, `search_mode (false,false)`; entering over
     `PlayDrinkToBoard` pops back to `PlayDrinkToBoard` depth 1. Original
     starts the SearchMode subsystem sub-loop and ends the ability; whether
     `sm.request_pop()` matches the original SearchMode runtime is unverified.
   Blockers: `B_RUNTIME_CAPTURE`, `B_BUST_BRANCH`.

5. **P03B-F5 — GameOver enter / WB_GameOver lifecycle order and OnFailed
   gating** (`MISMATCH`; gauge semantics runtime-unresolved).
   Original `GA_MainGameState_GameOver`: `Activate → RunScriptAsync(
   CS_Battle_GameOver) @108`; `create WB_GameOver_C @508` +
   `SetupChallengeGameOver @561` + `bPlayFadeIn=true @603` +
   `AddToPlayerScreen(0) @636` occur only in the `OnFailed` handler @489 (other
   script callbacks are empty stubs). `WB_GameOver` post-construct:
   `AddBattleXP(GetRunAlcoholConsumed()) @710/@760/@819` → Gauge `Start Update`
   @846 → bind OnFinishUpdate @905 / OnLevelUp @969 → `AsyncSaveData @1040` →
   gauge ticks (0.05s timer; XP increments; level-up) → `OnFinishUpdate @4367`
   → `Show Choise UI @2771` (WB_Choise, left SYS_05BTN_END_000, right
   ResolveRetryButtonText(SYS_05BTN_TTL_000)); SkipButton reset/setavailable;
   fade-out delay 0.6 @4312; `On Retry @1222-1593`; `On Title @1594`;
   `IsLevelUpOnly → NotifyGrowthFinished @1650-1684`. Candidate GameOver
   `on_enter` (`main_game_session.cpp:1913-2033`) calls
   `CS_Battle_GameOver` and immediately `show_widget("WB_GameOver")` even with
   deferred scripts/without OnFailed gating; trace order on enter:
   `enter → script CS_Battle_GameOver async → script_completed →
   growth_transition xp_granted=12 total_xp=0→12 level=1→1 ticks=13
   finished=true → add_battle_xp → choice_dialog → growth_layout → async_save_data
   K[32]` — i.e. **choice_dialog (seq <8) is emitted before async_save_data**
   (original saves before gauge/OnFinishUpdate/Show Choise UI). Probe also
   records growth xp=0/level 1→1 when run_alcohol=0 (`bust_player_lp0`), and
   `choice_dialog(left=SYS_05BTN_END_000, right=SYS_05BTN_TTL_000,
   use_money=false, retry_text_resolved=true)`,
   `growth_layout(fade_out_delay=0.600000)`. Candidate has no WB_GameOver_Gauge
   or level-up UI/status-up state, skips the fade-in/out animations and the
   2.0/0.6 delays. Script command execution is blocked (`B_BP_BYTECODE`,
   `B_RUNTIME_CAPTURE`); `UseMoney=true` in legacy `scoring.json` conflicts with
   U16/`kResultFlowJson` native `UseMoney=false` (candidate implements `false`).

6. **P03B-F6 — G10 `GetRetryOpenLevelOptions` untraced branches**
   (`MATCH` for traced normal/challenge/title paths; `PARTIAL/BLOCKED` for the
   extra native bytes). p07 U16 `GetRetryOpenLevelOptions 0x144e65a70`:
   no GI/subsystem → `'From=NewGame?'`; `ChallengeCheck` (subsystem byte +0x3f0)
   → `''`; byte +0x1b7 → `'From=Continue?'`; byte +0x1d4 or +0x1b5 → `''`;
   else `'From=NewGame?'`. Candidate host policy only models
   `challenge_choice_only ? "" : "From=NewGame?"`; the +0x1b7/+0x1d4/+0x1b5
   paths are not implemented (blocker `B_RETRY_OPTION_BYTES`). Traced retry
   order and G11 title match as listed above.

7. **P03B-F7 — Endings / T29 / `CS_Battle_GameOver`** (`MISMATCH/LEGACY`).
   Recovered T29 is `blocked_reclassified`: 0 external references to
   `GA_MainGameState_Ending_01_C`/`Ending_02_C` across 3672 packages; shipped
   endings are event-script `AchieveEnding(1..11)` + `ShowEnding`/`HideEnding`.
   Decoded `CS_Battle_GameOver` (19 exec): exec 5 `AchieveEnding_0` EndingID=1,
   exec 7 `ShowEnding_0` (T_ENDING_000, END_HEADING_BAD, END_000_VOICE,
   END_000, FadeSeconds=0.3), exec 8 FadeIn, exec 18 `HideEnding_0`.
   `WB_Ending_Kari` legacy pseudocode: create WB_GameOver + AddToPlayerScreen
   @98 + `RunScript(CS_Battle_GameOver) @244` + format text + Delay 5s @744 +
   `AchieveEnding @829` + RemoveFromParent @15. Candidate `enter_ending` test
   hook (lines 2039-2118) is not wired to scripts; probe `ending_enter_hook_1`:
   enter `Ending_01` → `CS_Battle_GameOver sync` → message/ending_presentation
   (`WB_Ending_Kari`, `set_text WB_Ending_Kari.Message=Ending ID 1`) →
   `achieve_ending` → T28 → `GameOver enter` → `CS_Battle_GameOver async`
   **again** → growth/choice/save; presentation includes `WB_Ending_Kari`,
   `WB_GameOver` **twice**, `choice_dialog`; no WB_Ending ShowEnding/HideEnding
   commands and no localized ending text. The port's debug hook duplicates the
   script+GameOver flow relative to the shipped single `WB_Ending_Kari →
   CS_Battle_GameOver` path. Blocker:
   `B-T29-BLUEPRINT-ENDING-TRIGGER`.

8. **P03B-F8 — Script command execution missing across all result scripts**
   (`GAP/DESIGN`). In the candidate tree the session's only `ScriptRunner` is
   `MemoryScriptRunner` (`main_game_session.cpp:325-352`): `run_script` records
   `{script, async}` and optionally invokes the completion callback immediately
   or on `pump()`; it executes no event-script command and accepts no args.
   `dg_gameplay_session_trace` and `runtime_engine` `launch_gameplay` use this
   memory runner, so none of the decoded `AddCoinBattleWin`, `HideCoinUI`,
   `HideOverkillBonus`, `ShowOverkillBonus`, `ShowLevelUp`, `StartSearchMode`,
   `RestartMainGame`, `ShowGrowthScreen`, `AchieveEnding`, `ShowEnding`,
   `HideEnding` commands run on the session path. This is the shared root cause
   of F1–F5/F7. Blockers: `B_RUNTIME_CAPTURE`, `B_BP_BYTECODE`.

### Blocked (not verifiable in this environment)

- No live original-game runtime capture was available to resolve script command
  side effects, especially (a) whether original BustBartender double-awards
  via state `AddCoin` @1646 + `CS_Battle_Win` exec 26 `AddCoinBattleWin`,
  (b) whether `GA_MainGameState_GameOver` creates `WB_GameOver` only on
  `CS_Battle_GameOver` OnFailed, and (c) `B_RETRY_OPTION_BYTES` for
  `GetRetryOpenLevelOptions`. Next probes: run an original x64 debugger/WARP
  capture on BustBartender/BustBoth/GameOver (breakpoints at
  `CalcVictoryCoinReward` 0x144ded2b0 / `AddCoin` / `GetRetryOpenLevelOptions`
  0x144e65a70 and BC command execute), or dump `BP_ChobiCommand_AddCoinBattleWin_C`
  bytecode fully (only the kResultFlow native-call chain is currently recovered).

## Changes

Branch `agent-48/help-par03` (based on `origin/main` `b2ebf335`), files added
under `reports/evidence/par03/agent-48/` plus this report:

- `p03b_session_probe.cpp` — host probe linked out-of-tree against the candidate
  pin's `libdg_gameplay_session.a` and deps; runs 12 result/session scenarios
  (transition specs, BustBartender, BustBoth, BustPlayer LP=0/2/1 + deferred
  scripts, GameOver retry/title/challenge, Ending_01 hook).
- `p03b_session_probe_output.txt` — raw probe output (18,354 B, 297 lines,
  sha256 `6f81bbf0c25c32f815bfda2417b3f866fb04acbf817546b279625b58fe958923`).
- `p03b_compare.py` — stdlib deterministic comparison script; asserts 42/42
  transition table match, decoded event-script result commands/exec indices,
  kResultFlowJson bytecode/game_over_choice, scoring.json blueprint pins, p07
  U14/U16 text, and probe observations; emits findings + input sha256s.
- `p03b_evidence_summary.json` — generated summary (124,139 B, sha256
  `0ed5c6e652c303bafe98e1bccf1aed8befed5283697fcfa50bd2b5372cac0833`),
  including all 8 findings above and source input hashes
  (`bar_state_machine_recovered.json` `1608043810dbb0e3f57109af3b8605732d6ca0bdf855444eea49287619e34649`,
  `event_scripts_decoded.json` `4033434e0ee73f341e68dfb9763e86ad9f560c735302889e9608a86a394dd52c`,
  `main_game_session.cpp` `86fca4147274bab1a113fc7e9d02a585eeebf7a0b3038aa4680af6bc2e053d8f`,
  `main_game_session.h` `cbeb9294fbc7f218f194d611f24d91345a84b40ea853983a22a8fc801d31c024`,
  `scoring.json` `8a051d660d34635203c14cdddace7a36aba369858b7c108bbdb25a8a25b1515c`,
  `scoring_recovered.json` `4dd09a445f1672f57a3f031dd1e77973bb3fcfad483d22ec765eb89af6aa8341`,
  `scoring_recovered_data.inc` `0d4a4b27d60802e9272001d485b19eb97d1f7efe33b2d35fc44861616e91f20c`).
- `p03b_verification_log.txt` — exact commands/outputs/exit codes for build,
  ctest, direct tests, trace, p07, p16, p20, probe and comparison.

No candidate source files were modified (helper audit only). No original game
binaries/media are committed; evidence contains only derived text.

## Verification

Run on Windows RDP `agent-48` against original cache re-fetched with
`python bin\ps4-fetch.py ensure` (CORE READY, original exe sha256 verified
`9c657b...082`):

- `cmake --build work\build_par03_a48 -j 8` → exit 0 (658 targets).
- `ctest --test-dir work\build_par03_a48 -C Release --output-on-failure -j 8`
  → exit 0, **198/198 tests passed** (27.78 s).
- Direct binaries: `dg_gameplay_session_tests` 29/29; `dg_scoring_tests` 17/17;
  `dg_scoring_recovered_tests` 414/414 + 19/19; `dg_scoring_ui_tests` 11/11.
- `dg_gameplay_session_trace.exe full_round` → exit 0, hash
  `be9a6e1aeb039f74`, sha256 matches committed r15 golden trace exactly.
- `python tools\gameplay\p07_validate.py --exe <orig exe>` → exit 0,
  OVERALL PASS (data 5/5, vectors 414/414, dossier 30/30, constants 111/111,
  exe 88/88 + 14/14).
- `python tools\gameplay\p16_agent5_scoring_conformance.py --harness
  ...\dg_p16_agent5_scoring_conformance.exe --extra-vectors
  analysis\gameplay\p16_agent5_extra_vectors.json` → exit 0, PASS 414/414 +
  72/72 (486 records, 0 parse errors).
- `python tools\gameplay\p16_agent57_cleanroom_audit.py --diff` → exit 0,
  `new unclassified generic markers: 0`, `drift items: 219` (line-move drift in
  changed files; log in work dir and summarized in verification log).
- `python tools\parity\p20_agent47_scoring_flow_audit.py --trace
  analysis\parity\p20_full_playthrough.trace.jsonl --session-trace-hash
  be9a6e1aeb039f74` → exit 1, **78/79 checks passed**; single failure:
  `session.trace_hash: expected 'be9a6e1aeb039f74', got 'f142f4eacaa64e57'` —
  the committed p20 playthrough trace carries the older session hash
  (`f142f4eacaa64e57`); this is a stale trace artifact, not a session-logic
  check failure. `python tests\parity\test_p20_agent47_scoring_flow_audit.py`
  → exit 0, Ran 9 tests OK (`pytest` is not installed in this Python; used
  stdlib unittest).
- Probe and compare:
  `p03b_session_probe.exe` → exit 0, 297 lines;
  `python p03b_compare.py --candidate-tree ... --probe-output
  p03b_session_probe_output.txt --json-out p03b_evidence_summary.json` →
  exit 0, `transitions=42/42 match; scripts=6; findings=8`.

## Handoff / Next steps

- **Owner / integrator:** use P03B-F1..F8 as the concrete mismatch checklist
  for `p95`/final-gate fixes. Highest-impact fix is wiring a real
  event-script command executor (or implementing the specific recovered result
  command effects) into the session `ScriptRunner`, with script args support
  (`RemainLife=GetLP()`), instead of `MemoryScriptRunner` no-ops. After that:
  (1) T23 completion gating on `CS_EVENT_020_00` OnCompleted/OnAborted before
  GameOver; (2) BustBoth draw coin + HideCoinUI; (3) BustBartender state-order
  coin/delay/timeline/mark/RunScript and command effects; (4) BustPlayer
  WB_CoinFlip/RandomBool/WaitDelay 2.0 + Lose RemainLife switch; (5) GameOver
  WB_GameOver lifecycle/order (save vs choice dialog, gauge/ShowLevelUp,
  OnFailed gating); (6) ending flow via CS_Battle_GameOver once
  `WB_Ending_Kari`/`ShowEnding`/`HideEnding` are executed.
- **Blocked runtime probes:** capture original execution (debugger / WARP) for
  `CalcVictoryCoinReward` 0x144ded2b0 / `AddCoin` and the BP_ChobiCommand
  execute path to decide double-award vs exclusive award; dump
  `BP_ChobiCommand_AddCoinBattleWin_C` full bytecode; resolve
  `GetRetryOpenLevelOptions` bytes +0x1b7/+0x1d4/+0x1b5
  (`B_RETRY_OPTION_BYTES`). Feed results into `scoring_recovered.json` and this
  evidence summary.
- **Artifact hygiene:** refresh `analysis/parity/p20_full_playthrough.trace.jsonl`
  and/or the audit's default session hash constant so p20 is 79/79 on this pin
  (or pass `--session-trace-hash f142f4eacaa64e57` only when auditing that
  historical trace). `p16_agent57 --diff` drift is line-move only; no new
  unclassified markers.
