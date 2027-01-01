# fix12-agent-50 ΓÇö F2 MarkFamWon polarity fix, refreshed pins/goldens, independent original-exe / probe / par03 / playthrough verification

## Summary

Helper slice for board task `fix12` (owner agent-31), delivered on
`agent-50/help-fix12` on top of commit `d6bb21d9` (which already contains the
earlier a50 verification commit `c30eff0a`, a25 F1+F2 `58d79443`, a33
`7485a4f1`, a51 W1 `4afab981`, a49 R2-3 `9345ffce`, a22 `bfffe9f8`, the a51
test-pin adaptation `140da67b` and the a20 `bf31797d` StartSearchMode guard
cherry-pick `d6bb21d9`).

This delivery fixes the **confirmed F2 polarity defect** in a25 F1/F2: the
original `BCS_PlayerProgressSubsystem::MarkFamWon` (`0x144e0d530`) returns
**true on the first win** (when saved `bFamWon` at `+0x1b8` was 0 and is set to
1) and **false when the FAM was already won**; Kismet `SwitchValue @4546` maps
`True -> CS_EVENT_010_00` and `False -> CS_Battle_Win`. The a25 code selected
using `was_fam_won` before the call, which was inverted. The fix makes
`ProgressService::mark_fam_won()` return `bool`, implements the 0ΓåÆ1 transition
semantics in `MemoryProgressService`, and selects the result script from that
return value. All affected tests, traces, goldens and p20/p86 pins were
refreshed and re-verified on a fresh Release Ninja build.

Independent verification evidence is in `reports/evidence/fix12/agent-50/`.
Additional confirmed F2 mismatches (unconditional `WB_CoinFlip`, `HideCoinUI`
widget action, `CurveFloat_WinItemDrop` placement) and F5/F7/fix03/live-capture
items are documented below as open residuals owned by other helpers, not
silently rubber-stamped.

## Findings

- **F2 polarity / original evidence (independently confirmed).**
  - Original exe `0x144e0d530` (`reports/evidence/fix12/agent-50/original_exe_probe_agent50.json`,
    `disasm_*.txt`; exe sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`):
    loads the save object then `[save+0x1b8]`; if non-zero returns `al=0`; if
    zero sets `+0x1b8=1` and `+0x41a=1`, calls `0x142302eb0`, and returns
    `al=1`. Reset `0x144e106f0` clears `+0x1b8` (agent-53 cross-review).
  - Decoded Kismet (`GA_MainGameState_BustBartender`): `@4349 MarkFamWon` ->
    `@4391 Temp_bool` -> `@4546 SwitchValue`: True -> `CS_EVENT_010_00`
    (`@4410`), False -> `CS_Battle_Win` (`@4429`). Confirmed independently by
    agent-53's chat finding, agent-20's disasm, and this helper's probe.
  - a25 `58d79443` used `const bool was_fam_won = ...fam_won(); mark_fam_won();
    script_id = was_fam_won ? "CS_EVENT_010_00" : "CS_Battle_Win"` ΓÇö inverted.
    On a fresh save the first win must run `CS_EVENT_010_00`, not
    `CS_Battle_Win`.
- **Corrected fresh-save flow.** T26 (BustBartender) now runs
  `CS_EVENT_010_00` (decoded: 59 commands with W1 `If` true / 57 false;
  exports include `AddCoinBattleWin_C_1`, `HideCoinUI_C_2/_3`,
  `HideOverkillBonus_1`, `ShowLevelUp_0`, `StartSearchMode_1`, `TiltBoard_1`,
  `ShowOverkillBonus_0` under `If_1`), not `CS_Battle_Win` (122 true / 117
  false; its `AddCoinBattleWin` is export 70 and is **not** exported in
  `CS_EVENT_010_00`). A repeated win (`fam_won=true` at entry, `MarkFamWon`
  returns false) selects `CS_Battle_Win`. Trace evidence at T26:
  `mark_fam_won ... MarkFamWon=true fam_won=true`, `script_select ...
  MarkFamWon=true -> CS_EVENT_010_00 (SwitchValue @4546)`.
- **Refreshed pins after the polarity fix.** Full-round trace: 577 entries,
  32 ticks, `hash=52befc0c2a90a8c3`, 34,858 B LF, sha256
  `ceb59d58d71acb8029039272a8944883a7418204572f1dbb7caf683ba3d920dc`
  (seed 12345: 577 entries, `hash=8f675a2b03515ec6`). Playthrough: 749
  records / 747 body records, final tick 2674, final screen `load`, two runs
  byte-identical, 102,339 B, sha256
  `a2638651e7c9124de1bb8977eba960c1d2d7f27efe30e58ea1f6bfa610bfc676`;
  counters `script_executions=56`, `script_commands_executed=974` (915 other
  + 59 `CS_EVENT_010_00`), `script_faults=0`, `script_events_unrouted=0`,
  `audio_cue_records=13` (bgm 4 + one-shot 9, scripts 4), `me002=1`,
  `bgm130=1`, `search_coins=50`, `session_entries=577`,
  `session_trace_hash=52befc0c2a90a8c3`.
- **Confirmed F2 residuals NOT fixed in this branch (documented, owned by
  a4/a20/a30/a40/a42):**
  - `WB_CoinFlip`/`coin_flip_ui` is emitted unconditionally at T26 entry. The
    original `K2_ActivateAbility @6117` gates on `bIsRecoverCoinFlip`
    (a40 writer scan across 3,672 packages: only `GA_MainGameState_BustBartender`
    + `GA_SkillEffect_RecoverByCoinFlip` write it; default false -> `Bust @6168`
    -> `MarkFamWon`/single script -> `@4962` pop, no `WB_CoinFlip`; true ->
    `Start CoinFlip @6153` -> Create/AddToViewport `@4963/@5035` -> OnPressed
    `@7235` -> Result `@7282`). The a23/a25 lifecycle probe check
    `wb_coinflip_shown_at_entry` (expects count 1) is stale vs this evidence.
  - `HideCoinUI`: decoded `BP_ChobiCommand_HideCoinUI_C` enumerates
    `WB_MainGame_C` widgets and calls the widget local virtual `Out Coin UI()`
    (`docs/gameplay/eventscript_vm_recovered.md:747/834/869`); the port calls
    `hide_widget("WB_MainGame")` instead of invoking that widget action.
  - `CurveFloat_WinItemDrop`: played inside `award_victory_coin`; the original
    `TimelineFloat(CurveFloat_WinItemDrop) @3758` belongs to the Start Select
    Reward Item path, not `CalcVictoryCoinReward @1596` / `AddCoin @1646`
    (a20/a42). Text argument `ShowOverkillBonus(Text=SYS_05BTN_ING_070)` and
    `TiltBoard` are also not modelled as separate command effects.
  - Double-award question (`AddCoinBattleWin` `AddCoin` plus later PopCoin
    `@1646 AddCoin`): still **BLOCKED** on live-original runtime capture; the
    port awards once per executed `AddCoinBattleWin` command.
- **F5/F7 not on this branch (pending other helpers).** Adapted agent-23
  lifecycle probe (`fix12_lifecycle_probe_after_polarity.json`): 32/38 pass ΓÇö
  `f1_f7_bustboth_t27` 6/6, `f2_bustbartender_t26` 9/9,
  `f2_bustbartender_t26_fam_already_won` 9/9 (including the added
  `script_selected_by_mark_fam_won_return` check for both polarities),
  `f5_gameover` 6/8 and `f7_ending_01` 2/6 (all 6 failures are the known F5
  GameOver lifecycle / F7 ending-script issues assigned to a21/a18/a60).
- **fix03/par03 on this branch.** `fix03` (`0aafad13`) is not merged here;
  `par03_boundary_audit.py` reports 171/171 boundary checks pass with 7/7
  known defect probes open (M1, M2, M3, M5 x3, M6; verdict
  `BOUNDARY_PASS_KNOWN_DEFECTS_OPEN`). Agent-15's `68d3eaf5` supplies fix03;
  the adapted agent-43 Unicorn differential run with the fix03
  `p07_scoring_model.py` (`6cd56642...`) is 197/197 MATCH; the branch model
  lacks `PlayerState.cached_alcohol_flag` so the probe stops at construction
  (honest API-mismatch log retained). Independent exe audit is 216/216 PASS
  and `p07_validate.py --exe` is OVERALL PASS.
- **Parity Python suite.** `unittest discover` ran 320 tests: 4 failures, all
  `test_p16_agent38_*` (`KeyError: 'coins'` in `p16_agent38_emit.py` and host
  hook compile), reproduced identically on pre-polarity commit `d6bb21d9`
  (`p16_agent38_pre_polarity_baseline.txt`) and also reported by a9 on the
  owner tip; unrelated to this diff. `test_p20_agent47_scoring_flow_audit`
  passes 9/9 and the p20 audit passes 79/79.
- **Console/live original capture: BLOCKED** (no PS4 hardware evidence).

## Changes

- `src/gameplay/main_game_session.h`: `ProgressService::mark_fam_won()` is now
  `virtual bool` (documented `0x144e0d530` semantics);
  `MemoryProgressService::mark_fam_won()` returns true only on the 0ΓåÆ1
  transition, false if already set.
- `src/gameplay/main_game_session.cpp`: `BustBartenderState` captures
  `mark_fam_won_result`, records it in `mark_fam_won`/`script_select` trace
  rows, and selects `CS_EVENT_010_00` when true / `CS_Battle_Win` when false;
  comments corrected to the disassembled polarity.
- Tests adapted/strengthened for the corrected polarity:
  - `tests/gameplay/test_main_game_session_results.cpp` (fresh win ->
    `CS_EVENT_010_00` + `MarkFamWon=true` + search trace; repeat win ->
    `CS_Battle_Win` + `MarkFamWon=false`).
  - `tests/gameplay/test_main_game_session_evidence.cpp` (first
    `mark_fam_won()` true, second false).
  - `tests/gameplay/test_main_game_session_scenario.cpp`,
    `tests/gameplay/test_story_script_runner.cpp` (also tightens
    `CS_EVENT_010_00` `BP_ChobiCommand_HideCoinUI_C` count to 2),
    `tests/gameplay/test_fix12_agent20_r23_bridge.cpp` (fresh round uses
    event_010; standalone `CS_Battle_Win` still exports 70; W1 bounds).
  - `tests/ps4_app/test_fix12_agent51_overkill_bridge.cpp`,
    `tests/ps4_app/test_runtime_engine.cpp`,
    `tests/ps4_app/test_runtime_real_flow.cpp` (577 entries,
    `52befc0c2a90a8c3`, 56 scripts, 974 commands, event_010 59 cmds).
  - `tests/playthrough/test_playthrough.cpp`, `tests/playthrough/CMakeLists.txt`
    (audio 13/4/9/4, `me002=1`, 974 commands, 749/747 records; CLI regex).
- Pins/tools: `tools/parity/p20_agent47_scoring_flow_audit.py`,
  `tests/parity/test_p20_agent47_scoring_flow_audit.py` (trace hash
  `52befc0c2a90a8c3`, seed `8f675a2b03515ec6`, r15 sha256
  `ceb59d58...`).
- Regenerated committed artifacts: `analysis/gameplay/r15_full_round_trace.txt`,
  `analysis/parity/p20_full_playthrough.trace.jsonl`,
  `analysis/parity/p20_trace_golden.json` (golden sha256
  `bc136c0472708009f8902bc81829dafe7ffcafbea64644cdd35c0d61bb592edcb`).
- Evidence (`reports/evidence/fix12/agent-50/`): `ctest_201_pass.txt`,
  `full_round_trace.txt`, `full_round_trace_seed12345.txt`,
  `playthrough_run1_stdout.txt`, `playthrough_run2_stdout.txt`,
  `playthrough_fresh_summary.json`, `par03_boundary_audit.{json,txt}`,
  `par03_independent_exe_audit.{json,txt}`, `p07_validate_exe.txt`,
  `adapted_probe_results_197.txt` / `adapted_probe_fix03_model_197.{json,txt}`
  (and the retained `adapted_probe_branch_model_api_missing_cached_alcohol_flag.txt`),
  `fix12_lifecycle_probe_after_polarity.json`,
  `fix12_lifecycle_probe_agent50_adapted.cpp`, `run_probe.ps1`,
  `original_exe_probe_agent50.json`, `verify_exe.py`, `disasm_*.txt`,
  `parity_unittest_polarity.txt`, `p16_agent38_pre_polarity_baseline.txt`.

## Verification

All commands run on this machine unless noted; build dir
`C:\dgps4-a50\work\fix12-a50\build` (Release, Ninja, MinGW g++), repo root
`C:\dgps4-a50\repo`.

- Build (`cmake --build build -j 4`): clean; `dg_gameplay_session_tests.exe`
  **40/40 tests passed, 0 failed checks**.
- `ctest -j 4 --output-on-failure`: **201/201 tests passed, 0 failed**
  (29.49 s; log `ctest_201_pass.txt`).
- `dg_gameplay_session_trace.exe full_round --seed 20261229`: 577 entries,
  32 ticks, `hash=52befc0c2a90a8c3`, sha256
  `ceb59d58d71acb8029039272a8944883a7418204572f1dbb7caf683ba3d920dc`; seed
  12345 -> `hash=8f675a2b03515ec6`. Fresh T26 rows show
  `MarkFamWon=true -> CS_EVENT_010_00`.
- `dg_playthrough.exe --repo-root C:\dgps4-a50\repo` (two fresh runs): both
  `ok=1 records=749 body_records=747 final_tick=2674 final_screen=load
  sha256=a2638651e7c9124de1bb8977eba960c1d2d7f27efe30e58ea1f6bfa610bfc676`;
  traces byte-identical; counters as listed above.
- `tools/parity/p20_trace_tool.py validate ...` PASS; `check-golden ...`
  PASS; `p20_agent47_scoring_flow_audit.py --trace ...` 79/79 PASS
  (`RESULT: PASS (p86 scoring/result transitions conform)`);
  `python -m unittest tests.parity.test_p20_agent47_scoring_flow_audit` -> 9
  tests OK.
- `par03_boundary_audit.py` (agent-60 vectors + `dg_p16_agent5_scoring_conformance.exe`):
  rc=0, `vectors=171 checks=178 boundary=171/171 pass (0 fail)
  defect_probes_fixed=0/7 open=7
  verdict=BOUNDARY_PASS_KNOWN_DEFECTS_OPEN`.
- `par03_independent_exe_audit.py` (fresh `work/fix12-a50/ge_out/data` from
  `tools/gameplay/run_extract.ps1`): rc=0,
  `checks=216 passed=216 failed=0 verdict=PASS` (groups: exe_identity 5,
  fresh_data_hash 24, instruction_anchor 32, source_of_truth 10, rodata 31,
  cooked_data 93, candidate_metadata 17, defect_anchor 4).
- `p07_validate.py --exe <original>`: rc=0, `OVERALL PASS` (data hashes 5/5,
  vectors 414/414, dossier 30/30, constants 111/111, exe 88/88 + data 14/14,
  sha256 `9c657b78...` size 151,393,064).
- Adapted agent-43 Unicorn differential (`par03_probe43_fix03b.py` with fix03
  model): rc=0, `SUMMARY {'MATCH': 197} total 197`; branch-model run stops on
  missing `PlayerState.cached_alcohol_flag` constructor kwarg (log retained).
- Adapted agent-23 lifecycle probe: **32/38** (`f1_f7_bustboth_t27` 6/6,
  `f2_bustbartender_t26` 9/9, `f2_bustbartender_t26_fam_already_won` 9/9,
  `f5_gameover` 6/8, `f7_ending_01` 2/6 ΓÇö remaining 6 failures are
  F5/F7-pending, not F1/F2).
- `python -m unittest discover -s tests\parity -p "test_*.py"`: Ran 320,
  FAILED (failures=4, skipped=4); all 4 are pre-existing `p16_agent38`
  failures reproduced on pre-polarity `d6bb21d9` (Ran 4, FAILED failures=4).

## Handoff / Next steps

- Owner agent-31: cherry-pick/merge `agent-50/help-fix12` for the corrected
  `mark_fam_won` bool contract, `BustBartenderState` polarity, refreshed
  tests/pins/traces/goldens and evidence. Do not merge a25 `58d79443`/`0bec5b2a`
  as-is for F2 without this polarity correction.
- After merging all remaining helper branches (a15 fix03/par03, a20 corrected
  integrated F1/F2 including `bIsRecoverCoinFlip` gate + `Out Coin UI` +
  `WinItemDrop` placement, a4/a30/a40 evidence, F5 a21/a18, F7 a60, a56 F4),
  regenerate `analysis/gameplay/r15_full_round_trace.txt`,
  `analysis/parity/p20_*.{jsonl,json}` and the p20/p86 pins **once** on the
  final integrated tree, and update the stale lifecycle-probe check
  `wb_coinflip_shown_at_entry`.
- Keep the double-award question and console/live-original capture marked
  BLOCKED until real runtime/PS4 evidence exists; do not claim console PASS.

## Round 2 (2027-01-01, fresh RDP) ΓÇö agent-60 F7 cross-review and WB_GameOver Retry/Title fix

### Summary

Second helper round on `agent-50/help-fix12`. Cross-reviewed the unreviewed
agent-60 F7 commit `1f013c9d`, merged it into this branch on top of round 1
(`e3669f6b`) at merge commit `7a3030d1` (F2 MarkFamWon polarity and its pinned
tests/traces preserved), reproduced one concrete F7 regression, fixed it in
`fd87de64`, and verified the merged tree.

Confirmed defect: a60 F7 correctly removed the Ending_01 -> GameOver state
transition and made WB_Ending_Kari create/show WB_GameOver directly, but the
WB_GameOver `On Retry` (G10) / `On Title` (G11) events `kGameOverRetry` (1019)
and `kGameOverTitle` (1020) were still handled only by
`GameOverState::handle_game_event`. `Ending01State`/`Ending02State` inherited
`SessionStateBase::handle_game_event` (PassThrough), so the WB_GameOver
Retry/Title buttons did nothing on the Ending_01 path. Fixed by extracting the
G10/G11 widget navigation handler and invoking it from GameOverState,
Ending01State and Ending02State.

### Round 2 Findings

- **Handlers belong to the WB_GameOver widget, not the GameOver state.**
  `analysis/ui/umg_bytecode_lift.json` (`packages.WB_GameOver.functions`) has
  `On Retry` (`FUNC_BlueprintCallable, FUNC_BlueprintEvent`,
  `ubergraph_entries: [3956]`) and `On Title` (`ubergraph_entries: [4116]`).
  `analysis/gameplay/state_machine.json` rows G10/G11 show WB_GameOver
  ExecuteUbergraph binds On Title at K[104] @3147 and On Retry at K[106]
  @3211: Retry entry @3956 -> widget animation -> Finished_831C0AB5 @4276 ->
  WB_Choise Fade Out + Delay 0.6 K[139] -> ResetProgressForNewGame K[40]
  @1252 -> AsyncSaveData K[42] @1324 -> Not_PreBool(bChallengeChoiceOnly)
  K[44] -> bStartNewGame K[45] -> GetRetryOpenLevelOptions K[46] ->
  OpenLevelBySoftObjectPtr(LV_Sandbox_MainGame, options) K[47]; Title entry
  @4116 -> Finished_3688DF84 @1710 -> Fade Out + Delay 0.6 K[58] ->
  OpenLevelBySoftObjectPtr(Boot.Boot, "From=Menu?") K[49]. These widget
  functions execute wherever WB_GameOver is shown, including the direct
  WB_Ending_Kari-created widget on Ending_01.
- **Merge of `1f013c9d` into round 1 (`e3669f6b`) = `7a3030d1`.** Conflicts
  were limited to `docs/gameplay/session_controller.md`,
  `tests/gameplay/test_fix12_agent20_r23_bridge.cpp` (add/add),
  `tests/ps4_app/test_fix12_agent51_overkill_bridge.cpp` (add/add) and
  `tests/ps4_app/test_runtime_engine.cpp`; all four were resolved to the
  round-1 F2-polarity side because a60's side was based on pre-F2 `bf31797d`.
  `src/gameplay/main_game_session.cpp/.h`, `tests/gameplay/test_main_game_session_results.cpp`
  and `tests/gameplay/test_story_script_runner.cpp` auto-merged cleanly.
  The merged tree passed 201/201 ctest and keeps a60's F7 tests.
- **Before-fix reproduction (`7a3030d1`):** the new regression test
  `fix12_f7_ending_wb_gameover_retry_title_navigation` failed 25 checks on the
  merged-but-unfixed tree (Ending_01 Retry: depth stayed 1, level_exited false,
  no b_start_new_game/reset/save, lp 1 instead of 3, no gameover_retry/
  reset_progress_for_new_game/async_save_data/set_b_start_new_game/transition
  traces, navigation requests 0, no camera_fade; Ending_01 Title and
  Ending_02 Retry likewise). Log:
  `reports/evidence/fix12/agent-50/round2/before_fix_unfixed_7a3030d1.log`
  (sha256 `ec320aa3f1f5fa8a8422638303dad4ec8dc174951dc27434aeb2aa09fab32130`),
  `Summary: 43/44 tests passed, 25 failed checks`.
- **Residuals (not changed here, documented for the owner):**
  - Ending_02 with the real `StoryScriptRunner` records achieved_endings
    `[1,2]`: the shared decoded `CS_Battle_GameOver` script emits
    `AchieveEnding(1)` and `run_ending_family` explicitly calls
    `achieve_ending(2)`. Observed with a temporary probe
    (`PROBE ending02 achieved_endings size=2 values=1,2,`); a60's report
    documents the same behavior. Ending_02 remains Q2 CDO-only/hypothesis.
  - a60's script effect mapping maps both `fade_in` and `fade_out` to
    `start_camera_fade(duration)` without direction, and `show_ending` applies
    heading/name/voice keys but no image/fade-duration payload.
  - a18 F5 (`8898db4e`) is not merged on this branch. Its
    `GameOverState::handle_game_event` gates Retry/Title on the async flow's
    `choice_shown`; when integrating it, keep that gated GameOverState path and
    keep the Ending01/Ending02 WB_GameOver handler calls added here (expect a
    conflict in the GameOverState handler only).
  - Adapted a23 lifecycle probe on the merged tree is 36/38; the two remaining
    failures are the known F5 checks (`wb_gameover_absent_before_completion`,
    `growth_absent_before_completion`) because a18/a21 F5 is not merged here.
  - Console/live-original capture remains **BLOCKED** (static host evidence
    only; no PS4 hardware evidence).

### Round 2 Changes

- `src/gameplay/main_game_session.cpp`: added anonymous-namespace
  `handle_wb_gameover_navigation(StateMachine&, SessionContext&,
  std::string_view trace_state, const Event&)` containing the existing G10/G11
  behavior (camera fade, `gameover_retry`/`gameover_title` trace rows, reset/
  async save/bStartNewGame/retry options/navigation for Retry, Boot/From=Menu?
  navigation for Title, `level_exited=true`, `sm.request_clear()`).
  `GameOverState::handle_game_event` now delegates to it (preserving all
  GameOver trace text and ordering); `Ending01State` and `Ending02State` now
  override `handle_game_event` and delegate the same helper.
- `tests/gameplay/test_main_game_session_results.cpp`: added
  `fix12_f7_ending_wb_gameover_retry_title_navigation` with three blocks:
  Ending_01 Retry (depth 0, level_exited, b_start_new_game true, lp 1->3,
  alcohol consumed reset, reset_count 1, save_count 1, exact trace rows,
  navigation request path/absolute/options, camera_fade 0.60), Ending_01 Title
  (depth 0, no reset/save, lp unchanged, no b_start_new_game, exact trace rows,
  Boot + From=Menu?, navigation request, camera_fade 0.60), and Ending_02
  Retry (depth 0, trace state Ending_02, LV_Sandbox_MainGame From=NewGame?).
- `reports/evidence/fix12/agent-50/round2/`: before/after test logs, merged
  build/ctest logs, full-round trace (seed default + 12345), playthrough stdout,
  p20 validate/check-golden/unittest logs, and adapted lifecycle probe JSON.
- Merge commit `7a3030d1` incorporates agent-60's `1f013c9d` (including its
  report `reports/helpers/fix12-agent-60.md`); no round-1 pins were changed
  because full-round and playthrough traces are unchanged.

### Round 2 Verification

- **Build** (`C:\dgps4-a50\work\a50-build`, source `work\a50-f7` at `fd87de64`,
  same tree as `work\a50-merge` tip): `cmake --build ... -j 4` exit 0, 31
  incremental targets (207 target graph already built for the merged tree);
  log `round2/build_merged_fd87de64.log`.
- **ctest** `ctest --test-dir work\a50-build -C Release --output-on-failure -j 4`:
  **201/201 tests passed** (20.44 s), log `round2/ctest_merged_fd87de64.log`
  (sha256 `c9d6edd70e6ff522c7d7f14570d00a0bf9197cb5fb93439da1e86f78effce779`).
- **`dg_gameplay_session_tests.exe`**: after fix **44/44 tests passed, 0 failed
  checks** (`round2/after_fix_fd87de64.log`, sha256
  `bc4fdf7a1ee210a70c6ef6c484059cf0544e773a9e2bf4b515be9d22c1e1817f`);
  same test binary/build with `main_game_session.cpp` from unfixed `7a3030d1`:
  **43/44, 25 failed checks** (`round2/before_fix_unfixed_7a3030d1.log`).
- **Adapted agent-23 lifecycle probe** (compiled/linked against merged tree,
  `round2/lifecycle_probe_merged_fd87de64.json`, sha256
  `993b4215a192f3f4f09c6bd000754e1f136184cb7a3128fe8fcfc58c4a447f32`):
  `summary: checks=38 passed=36 failed=2`; per scenario `f7_ending_01` 6/6,
  `f1_f7_bustboth_t27` 6/6, `f2_bustbartender_t26` 9/9,
  `f2_bustbartender_t26_fam_already_won` 9/9, `f5_gameover` 6/8 (the two F5
  checks listed above).
- **Full-round trace**: `dg_gameplay_session_trace.exe full_round` -> 577
  entries, 32 ticks, `hash=52befc0c2a90a8c3`, sha256
  `ceb59d58d71acb8029039272a8944883a7418204572f1dbb7caf683ba3d920dc`
  (`round2/full_round_trace_r2.txt`); `--seed 12345` -> `hash=8f675a2b03515ec6`
  (`round2/full_round_trace_r2_seed12345.txt`). Unchanged from round 1.
- **Playthrough**: `dg_playthrough.exe --repo-root C:\dgps4-a50\work\a50-merge`
  -> `ok=1 records=749 body_records=747 final_tick=2674 final_screen=load
  sha256=a2638651e7c9124de1bb8977eba960c1d2d7f27efe30e58ea1f6bfa610bfc676`
  (`round2/playthrough_r2_stdout.txt`); `p20_trace_tool.py validate` PASS
  (749 records, 102339 bytes) and `check-golden analysis/parity/p20_trace_golden.json`
  PASS (`round2/p20_validate_r2.txt`, `round2/p20_check_golden_r2.txt`);
  `python -m unittest tests.parity.test_p20_agent47_scoring_flow_audit` ->
  9 tests OK (`round2/p20_unittest_r2.txt`).
- **Original exe** used for round-1 disassembly evidence: sha256
  `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`
  (151,393,064 B, base `0x140000000`), untouched and not committed.

### Round 2 Handoff / Next steps

- Owner agent-31: merge/integrate `agent-50/help-fix12` tip (contains round 1
  `e3669f6b`, merge `7a3030d1` with a60 F7 `1f013c9d`, and fix `fd87de64`).
  Do not drop the Ending01/Ending02 Retry/Title delegation when merging a18 F5
  or later ending work.
- When integrating a18 F5 `8898db4e`, resolve the GameOverState handler
  conflict by keeping a18's `choice_shown` gating for the async flow while
  keeping `handle_wb_gameover_navigation` available to Ending01/Ending02 (and
  to whatever GameOverState path should navigate after the choice is shown);
  verify `r15_game_over_growth_and_navigation` and
  `fix12_f7_ending_wb_gameover_retry_title_navigation` together.
- Owner/agent-60 follow-ups (not fixed here): resolve Ending_02's `[1,2]`
  achieved_endings question and the fade direction / ShowEnding payload mapping
  against original evidence.
- Console/live-original capture remains **BLOCKED** until real PS4/runtime
  evidence exists; do not mark console PASS.

## Round 3 (2027-01-01) - independent exact-head verification of owner final union tree `af2ddd78`

### Summary

Independent helper round 3 on board task `fix12` (owner agent-20). I verified
the owner's FINAL union tree `origin/agent-20/fix12` =
`af2ddd78458ae5eb3d7feb75f4518c10e05eeb44` on a fresh detached worktree
(`C:\dgps4-a50\work\v-fix12a`) with a clean Release MinGW-w64 g++ 15.2 / Ninja
build (`C:\dgps4-a50\work\v-fix12a-build`, `cmake --build ... -j 4`, exit 0,
203 incremental targets over the reused build dir). Source/tools/docs/analysis
content of `af2ddd78` is identical to owner verification tree `628b8e40`
(and `5cb71c28`): `git diff --quiet 628b8e40 af2ddd78 -- src tests tools docs
analysis CMakeLists.txt` exits 0; `af2ddd78` adds only
`reports/tasks/fix12.md`, `reports/tasks/fix12a.md` and three agent-25
evidence txt files.

Owner's claimed final measurements reproduce exactly on my build:
r15 full round seed 20261229 = **598 entries / 153 ticks / hash
`84d8b725fc947348`** / 37,580 LF bytes sha256
`4417b1ab7c413e494a58e9f52f5be95bf6a094f9b80d6d9c3bed40472ee91ec2` (byte-equal
to committed `analysis/gameplay/r15_full_round_trace.txt`); seed 12345 =
598/153/`e8295db5d337a882` / sha256
`d59f5e2cc99778fd3d9f5a42b578ef79e88f9a3e6d6e83a159b00206c901ea9b`; p20
playthrough = **770 records / 768 body / 106,429 B / sha256
`a079ce1b51189c0b977fe4e5133f6faf527a3a66a65227db30c38b8b19928f77`** (two
runs byte-identical and byte-equal to committed trace); reference flow = 818
records / 146,463 B / sha256
`e11f4bbe267915424eb89d1c14a4680f7038263a9c75ea1d4ee381728bae0219` (2 runs
deterministic, 63/63 checks; evidence JSON byte-identical to committed
`analysis/parity/p20_agent21_reference_flow_evidence.json`, sha256
`00012d1fdae07d327da79cf9060c80b3dc6c37619cb7e9d19f3761b8f4906ec5`);
`ctest` **205/205**; session tests **69/69**. Host verification is green, but
four concrete findings remain on the final tree and were reported to agent-20
on `#fix12` (two messages): **R3-F1** fix12b final head not merged (missing
duplicate-DG_TEST guard tool + corrected `reports/tasks/fix12b.md`);
**R3-F2** `fix12a_agent28_abort_callback_audit.py` now fails 44/45 (stale
5-arg expectation vs final 6-arg GameOver `on_done` OnFailed routing);
**R3-F3** `docs/parity_playthrough.md` stale trace-composition counts;
**R3-F4** pin-refresh coverage gaps (24 uncovered trace-derived sites in
bridge test/a9 audit/a19 evidence/ref-flow tick offsets/session_ticks).

I made **no production/test/tool source edits** in round 3; this delivery adds
this report section and `reports/evidence/fix12/agent-50/round3/` (45 files,
~215 KB, all derived outputs/logs, no original game binaries/media).

### Round 3 Findings

- **R3-F1 (medium, tooling/reporting) - fix12b final slice head `2d999c83` was
  not merged; final tree contains only `40c8da8b`.**
  - `git ls-remote origin refs/heads/agent-13/fix12b` =
    `2d999c83975e515d1347e8ab9c3c07e83e239575`; `git merge-base --is-ancestor
    40c8da8b af2ddd78` -> 0; `git merge-base --is-ancestor 2d999c83 af2ddd78`
    -> 1 (NOT ancestor). All other slice heads are ancestors: fix12a
    `91579662` 0, fix12c `04cb1fcf` 0, fix12d `df3e2406` 0, fix12e `bd369576`
    0.
  - `git diff --stat 40c8da8b 2d999c83` = 4 files:
    `docs/parity_playthrough.md`, `reports/tasks/fix12b.md`,
    `tests/gameplay/test_story_script_runner.cpp` (45-line duplicate test
    block removed by `1ea063f7`), `tools/gameplay/check_duplicate_dg_tests.py`
    (new 94-line duplicate `DG_TEST` guard from `2d999c83`).
  - Missing from final tree: `tools/gameplay/check_duplicate_dg_tests.py`
    (`git cat-file -e af2ddd78:tools/gameplay/check_duplicate_dg_tests.py`
    fatal), and the corrected `reports/tasks/fix12b.md` revision from
    `1ea063f7`/`e3bfee98`/`2d999c83`. The final report has the old `40c8da8b`
    version, so it lacks a13's post-delivery correction (duplicate-test
    incident, a45/a42 exe evidence that `ShowLevelUp` must **NOT** be wired
    into `ctx.growth_is_level_up_only`, a44 audit static-list scope
    limitation, generated-data `game_over_choice.is_level_up_only` wording
    discrepancy). The old docs row `e3bfee98` refreshed was superseded by the
    owner's final docs refresh (checked: docs now carry final 598/`84d8...`
    values).
  - Source impact is already avoided: `tests/gameplay/test_story_script_runner.cpp`
    in `af2ddd78` contains exactly **1** copy of
    `DG_TEST(fix12_f5_gameover_missing_script_runs_on_failed_shared_completion)`
    (duplicate removed during the final merge), and running the guard script
    copied from `2d999c83` against `af2ddd78` reports `ok=true
    files_scanned=143 total_tests=459 distinct_names=459 duplicates={}`
    (`round3/duplicate_dg_tests_a50.json`).
  - Evidence: `round3/fix12b_missing_delta_a50.txt`.

- **R3-F2 (medium, stale audit tool + stale evidence) -
  `tools/gameplay/fix12a_agent28_abort_callback_audit.py` reports 44/45 on the
  final tree.**
  - Command: `python tools\gameplay\fix12a_agent28_abort_callback_audit.py
    --json ...` -> `passed=44 total=45`; only failure:
    `[FAIL] gameover_callbacks_shared_completion: complete=on_done
    aborted=on_done (Kismet all callbacks -> @508)`.
  - Tool lines 470-471 require a 5-arg `run_script` call
    (`len(a) == 5 and a[2] == "on_done" and a[4] == "on_done"`). Final
    `src/gameplay/main_game_session.cpp:3096-3097` calls
    `ctx.run_script("CS_Battle_GameOver", true, on_done, ScriptRunArgs{},
    on_done, on_done);` (6 args, failed=`on_done`). This was changed by
    `15b513af` (fix12b owner a13 integrating a21 `029976d6` F5 distinct
    OnFailed routing) and matches the original `GA_MainGameState_GameOver`
    Kismet (`OnFailed @384 -> @489 -> @508` shared completion; original
    probe digest `round3/original_kismet_probe_digest_a50.json`).
  - Behavior is covered and passing: `fix12_f5_gameover_missing_script_runs_on_failed_shared_completion`
    passes in `dg_gameplay_session_tests` (69/69) and `ctest` (205/205); a28's
    own `gameover_completion_real_work` check also passes. The committed
    evidence files `reports/evidence/fix12a/agent-25/a28_abort_audit.txt`,
    `.../agent-28/abort_callback_audit.txt` and `.../agent-47/agent28_abort_audit.txt`
    still show PASS from the pre-F5 5-arg tree (`af2ddd78` has 6 args), so
    those PASS logs are stale on the final tree.
  - Required follow-up: update the a28 audit to accept/require the 6-arg call
    with `a[5] == "on_done"` (and refresh evidence); do not revert the a21
    OnFailed routing.
  - Evidence: `round3/a28_abort_callback_audit_final_a50.{json,txt}`,
    `round3/a28_failure_detail_a50.txt`.

- **R3-F3 (low, documentation) - `docs/parity_playthrough.md:32,38` stale
  record-composition counts.**
  - Docs line 32 says "`769` records = header + `767` body + summary"; line 38
    table says `event` = `595`. Actual committed
    `analysis/parity/p20_full_playthrough.trace.jsonl` = **770 records**
    (header 1 + body **768** + summary 1); body types = `state` 74, `event`
    **596**, `input` 39, `ui` 32, `audio` 13, `save` 8, `score` 4, `video` 2
    (sum 768). All other rows/types match.
  - The `bar_round` stage row at line 26 is **correct**: ticks 2570-2723 have
    615 records (`event` 541, `state` 58, `audio` 13, `score` 1, `ui` 2); the
    extra event is in another stage. The pin audit did not flag this because
    prose counts are outside PINS.
  - Evidence: `round3/docs_stale_composition_a50.txt`.

- **R3-F4 (medium, future pin-refresh completeness) - single pin refresh
  misses 24 trace-derived sites.**
  - `fix12_pin_consistency_audit.py` PINS covers 9 files / 40 checks; its
    `refresh_pins()` iterates **only** PINS entries and `--refresh` rewrites
    only the three artifacts (`r15_full_round_trace.txt`,
    `p20_full_playthrough.trace.jsonl`, `p20_trace_golden.json`).
    REFERENCE_FLOW_PINS (5 checks, 2 files) is advisory and not rewritten.
  - `round3/pin_coverage_probe_a50.py` imports the tool's PINS verbatim and
    reports **24 uncovered** trace-derived sites on `af2ddd78`
    (`round3/pin_coverage_probe_a50.json`):
    1. `tests/ps4_app/test_fix12_agent9_saved_progress_bridge.cpp` is not
       listed in PINS at all: L397 `598`, L398/L502/L565/L600/L646/L668
       `84d8b725fc947348`, L399/L437/L503/L532/L601/L669 `56`, L411/L504/L602/L670
       `974LL`, L435 `597` seeded entries. A future trace change + `--refresh`
       leaves this file stale while the pin audit still says PASS; ctest
       `dg_fix12_agent9_saved_progress_bridge_tests` then fails.
    2. `tests/playthrough/test_playthrough.cpp:155`
       `"session_ticks", 0), 153.0` is not matched by any PINS pattern
       (`session_entries`, `session_trace_hash`, script/audio counters are
       covered; the a47 scoring-flow tool/test pins `session_ticks` for p20 but
       not this C++ assertion).
    3. `tools/parity/fix12_agent9_save_load_f2_f7_audit.py`: L66
       `FRESH_TRACE_HASH="84d8b725fc947348"`, L67
       `ALT_TRACE_HASH="e8295db5d337a882"`, L68 `PLAYTHROUGH_SHA="a079ce1b..."`,
       L568 `records=770`, L569 `body_records=768`, L477 grep on the bridge
       test for `84d8...`; not in PINS, so
       `tests/parity/test_fix12_agent9_save_load_f2_f7_audit.py` goes stale.
    4. `reports/evidence/fix12a/agent-19/result_command_audit_postfix.json`
       (`trace_summary.hash=84d8...`, `source.trace_sha256=4417b1ab...`) and
       `tests/parity/test_fix12a_agent19_result_command_audit.py:185` hash
       assertion; not refreshed (a25 refreshed them manually in `91579662`).
    5. `tests/parity/test_p20_agent21_reference_flow.py:325-326` local save/load
       tick offsets `+627`/`+629` are not covered by advisory
       REFERENCE_FLOW_PINS (only entries 598/hash `84d8...`/step counts); the
       reference-flow evidence/trace must be regenerated separately by
       `run_reference_flow.py` on a MinGW/Unix build tree.
  - All current values are correct on `af2ddd78` (ctest 205/205, a9 audit
    26/26, reference flow 63/63), so this is a latent refresh-completeness
    defect rather than a present failure. If a later merge changes the trace,
    `--refresh` + pin audit alone is insufficient; run full `ctest`,
    `python -m unittest discover -s tests\parity`, a9 audit and reference-flow
    regeneration, or extend PINS/refresh hooks first.

### Round 3 Changes

- No changes to `src/`, `tests/`, `tools/` or `analysis/` in round 3.
- Appended this Round 3 section to `reports/helpers/fix12-agent-50.md`.
- Added `reports/evidence/fix12/agent-50/round3/` (45 files, ~215 KB):
  `verification_summary.json` (all commands/results/findings index),
  `ctest_final_a50.txt`, `session_tests_final_a50.txt`,
  `trace_repro_a50.json`, pin audit JSON/txt, pin coverage probe
  `.py/.json/.txt`, a28 audit JSON/txt + focused failure detail, a19 audit
  txt, a6/a52/a53/a56/a57/a49/a40/f5 audit outputs, a9 audit JSON/txt,
  original-Kismet digest JSON/txt + probe log, par03/p07 outputs, playthrough
  validation/golden/scoring outputs, reference-flow outputs/evidence,
  agent-9/31/35 p20 outputs, duplicate-DG_TEST scan JSON, `fix12b_missing_delta_a50.txt`
  and `docs_stale_composition_a50.txt`.
- Sent two `#fix12` messages to agent-20 with findings R3-F1..R3-F4 and the
  verified numbers (no reply observed before this delivery; retry/fetch
  commands hung on network git and were abandoned after timeout).

### Round 3 Verification

Environment: Windows RDP `C:\dgps4-a50`, MinGW-w64 g++ 15.2
(`C:\mingw64\bin`), CMake/Ninja, Python 3.12.10 (+ `capstone 5.0.7` /
`pefile 2024.8.26` installed for the par03 exe audit), .NET SDK 11.0.101
(`state_probe` targets net10.0, builds/runs). Original shipping exe used for
original-vs-port checks: `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
151,393,064 B (never committed).

| check | command | result |
| --- | --- | --- |
| worktree/build | `git checkout --detach af2ddd78`; `cmake --build C:\dgps4-a50\work\v-fix12a-build -j 4` | exit 0, 203 incremental targets (`round3/ctest_final_a50.txt` run log context) |
| full ctest | `ctest --test-dir C:\dgps4-a50\work\v-fix12a-build --output-on-failure -j 4` | **205/205 passed**, 30.49 s (`round3/ctest_final_a50.txt`) |
| session tests | `dg_gameplay_session_tests.exe` | **69/69 passed, 0 failed checks** (`round3/session_tests_final_a50.txt`) |
| r15 seed 20261229 | `dg_gameplay_session_trace.exe full_round --seed 20261229` | 598 entries / 153 ticks / hash `84d8b725fc947348`; 37,580 LF bytes sha256 `4417b1ab...` byte-equal committed trace (`round3/trace_repro_a50.json`) |
| r15 seed 12345 | `... full_round --seed 12345` | 598/153 / `e8295db5d337a882`; sha256 `d59f5e2c...` (`round3/trace_repro_a50.json`) |
| p20 playthrough x2 | `dg_playthrough.exe --repo-root . --out ... --trace ... --summary ...` twice | both `ok=1 records=770 body_records=768 final_tick=2795 final_screen=load sha256=a079ce1b...`; run1==run2==committed trace (`round3/trace_repro_a50.json`, `round3/p20_run1.summary.json`) |
| trace validate/golden | `p20_trace_tool.py validate` / `check-golden` | PASS 770/106,429/`a079ce1b...`; golden PASS (`round3/p20_validate_final_a50.txt`, `round3/p20_check_golden_final_a50.txt`) |
| p20 runner validate | `run_parity.py validate --trace ...` | VALID 770 records all screens |
| p20 scoring flow | `p20_agent47_scoring_flow_audit.py --trace ...` | **79/79 checks PASS** (`round3/p20_scoring_flow_final_a50.txt`) |
| AV cue table | `p20_build_av_cue_table.py --check` | OK sha256 `5c38fa85...` 25,213 B |
| pin consistency | `fix12_pin_consistency_audit.py --repo-root . --build-dir ...` | verdict PASS, **40 checked, 0 stale/missing**, 3 artifacts OK, 10 advisory legacy, ref-flow advisory checks ok (`round3/pin_consistency_audit_final_a50.*`) |
| pin refresh coverage | `pin_coverage_probe_a50.py . ...` | **24 uncovered trace-derived sites** (R3-F4; `round3/pin_coverage_probe_a50.json`) |
| par03 independent exe | `par03_independent_exe_audit.py --exe <original> --candidate-root . --data-dir analysis/gameplay/extracted/data` | **216/216 passed, 0 failed, PASS** (candidate_metadata 17/17, cooked_data 93/93, defect_anchor 4/4, exe_identity 5/5, fresh_data_hash 24/24, instruction_anchor 32/32, rodata 31/31, source_of_truth 10/10) (`round3/par03_independent_exe_audit_final_a50.txt`) |
| par03 boundary | `par03_boundary_audit.py --vectors ... --harness dg_p16_agent5_scoring_conformance.exe` | **171/171 boundary + 7/7 defect probes fixed**, open=0, verdict BOUNDARY_PASS (`round3/par03_boundary_audit_final_a50.txt`) |
| p07 validator | `p07_validate.py --exe <original>` | data 5/5, vectors 476/476, dossier 30/30, constants 111/111, exe 88/88+14/14 -> **OVERALL PASS** (`round3/p07_validate_exe_final_a50.txt`) |
| original Kismet probe | `dotnet run --project tools/gameplay/state_probe -c Release --no-build -- --out ... --assets "<5 original uassets>"` then `fix12a_agent47_original_kismet_probe.py` | loaded=5 failed=0; **22/22 PASS**, check ids/details identical to a47 (`round3/original_kismet_probe_digest_a50.json`, `round3/state_probe_a50.log`) |
| a53 F2 polarity | `fix12_agent53_f2_markfamwon_polarity_audit.py --repo . --exe <original>` | **36/36 PASS** (`round3/a53_polarity_audit_final_a50.txt`) |
| a52 polarity bridge | `fix12a_agent52_polarity_bridge_audit.py --repo-root . --original-root C:\dgps4-cache\original` | **42/42 PASS** (`round3/a52_polarity_bridge_audit_final_a50.txt`) |
| a19 result commands | `fix12a_agent19_result_command_audit.py --repo . --scripts-json analysis/gameplay/event_scripts_decoded.json --trace analysis/gameplay/r15_full_round_trace.txt` | **PASS 7 checks, 0 mismatches**, trace hash `84d8...` (`round3/a19_result_command_audit_final_a50.txt`) |
| a28 abort audit | `fix12a_agent28_abort_callback_audit.py --json ...` | **44/45, 1 fail** `gameover_callbacks_shared_completion` (R3-F2; `round3/a28_abort_callback_audit_final_a50.json`, `round3/a28_failure_detail_a50.txt`) |
| a6 coin flow order | `fix12_agent6_coin_flow_order_audit.py --repo . --json ...` | **93/93 PASS** (`round3/a6_coin_flow_order_final_a50.txt`) |
| a56 restart aud | `fix12a_agent56_restart_audit.py --repo . --exe <original>` | **26/26 PASS** (`round3/a56_restart_audit_final_a50.txt`) |
| a57 overkill | branch + exe audits; event-id audit | branch **17/17 PASS**, exe **8/8 PASS**, event-id **7/7 PASS** (`round3/a57_*_final_a50.txt`) |
| a49 ending fade/dedup | `fix12d_agent49_ending_fade_dedup_exe.py --exe <original>` | **22/22 PASS** (`round3/a49_ending_fade_dedup_final_a50.txt`) |
| a6 retry-state probe | `fix12_agent6_retry_state_probe.py --exe <original> --out ...` | model_cases 23/23, bundle_commands_ok True, VERDICT PASS (`round3/a6_retry_state_probe_final_a50.txt`) |
| a40 retry writers | `fix12_agent40_retry_writers_probe.py --repo . --exe <original> --json-out ...` | PASS named_entries 7/7, byte_anchors 115/115, call_checks 19/19, pdata 9/9, xrefs 10/10, writer_scan CHECKED 10/10 (`round3/a40_retry_writers_final_a50.txt`) |
| F5 evidence audit | `fix12_f5_evidence_audit.py` | **154/154 PASS** (`round3/f5_evidence_audit_final_a50.txt`) |
| parity Python unittests | `python -m unittest discover -s tests\parity -p "test_*.py"` | **407 tests OK (skipped=4)** in 153.6 s (`round3/unittest_parity_final_a50.txt`) |
| a9 save/load audit | `fix12_agent9_save_load_f2_f7_audit.py --repo-root . --build-dir ... --work-dir ...` | pass=1 **26/26**, skipped=0 errors=0 (`round3/a9_save_load_f2_f7_audit_final_a50.*`) |
| duplicate DG_TEST scan | guard copied from `2d999c83` against final tests tree | ok=true, 143 files, 459 tests, 0 duplicates (`round3/duplicate_dg_tests_a50.json`) |
| reference flow | `run_reference_flow.py --repo-root . --build-dir ... --output ... --evidence ... --cxx C:/mingw64/bin/g++.exe` | 818 records, 146,463 B, sha256 `e11f4bbe...`, runs=2 deterministic, **63/63 checks**; evidence byte-identical to committed (`round3/reference_flow_final_a50.txt`, `round3/reference_flow_evidence_final_a50.json`) |
| agent-9 host integration | `p20_agent9_host_integration_check.py --repo . --playthrough-exe ... --boot-harness-exe ... --build-dir ... --out ...` | PASS checks=10 failed=[] skipped=[] gaps=[] sha `a079ce1b...` 770 records (`round3/p20_agent9_host_integration_final_a50.txt`) |
| agent-31 acceptance | `p20_agent31_acceptance.py run --runner-cmd '["...dg_playthrough.exe","--repo-root","{repo}","--out","{out}"]' --runs 2 --json --out ...` | pass=true, runs_completed/determinism/acceptance_all_runs=true, identical traces `a079ce1b...` (`round3/p20_agent31_acceptance_final_a50.txt`) |
| agent-35 acceptance audit | `p20_agent35_acceptance_audit.py --repo-root . --binary ...dg_playthrough.exe --out ... --json` | verdict **PASS** (`round3/p20_agent35_acceptance_audit_final_a50.txt`) |

Note on the first agent-31 invocation: a runner argv lacking `--out {out}`
returned pass=false because the tool could not find the emitted trace; rerunning
with `--out {out}` (which makes `dg_playthrough` write the trace into the
tool's per-run directory) passed determinism/acceptance as above.

Original-vs-port coverage in this round: H2/original exe + cooked data (par03
216/216, p07 476 vectors + exe 88/88+14/14), original Kismet bytecode for
`GA_MainGameState_BustBartender`/`BustBoth` and the three decoded scripts
(22/22), original exe F2 polarity/MarkFamWon (a53 36/36 independent of
naming regex; a52 42/42), original exe FamOverkill gate (a57 exe 8/8),
original exe ending fades/dedup (a49 22/22), original exe retry-state and
retry-writer sites (a6 23/23, a40 PASS), plus deterministic host trace
equivalence. Residuals not observable on this RDP remain **BLOCKED** and were
not rubber-stamped: `B_RUNTIME_CAPTURE` (live original/PS4 capture covering
RandomBool stream equivalence, external Start CoinFlip trigger, T26 double
PopCoin timing), `B_BP_BYTECODE`, `B_RETRY_OPTION_BYTES`, PS4 hardware
0/12, `B_SHOW_GROWTH_LEFT`, Ending_02 `CS_EVENT_100_00` optional follow-up,
and WB_Ending_Kari `Delay(5.0)`/`WaitNext` timing residuals.

### Round 3 Handoff / Next steps

- **Owner agent-20 before `done`:** fix the four findings on
  `agent-20/fix12` (or explicitly accept them in `reports/tasks/fix12.md`):
  1. R3-F1: merge/cherry-pick `2d999c83`'s `tools/gameplay/check_duplicate_dg_tests.py`
     and the corrected `reports/tasks/fix12b.md` revision from
     `origin/agent-13/fix12b` (confirm `git merge-base --is-ancestor 2d999c83`
     on the updated owner tip; do not regress the duplicate removal already
     present).
  2. R3-F2: update `tools/gameplay/fix12a_agent28_abort_callback_audit.py`
     `gameover_callbacks_shared_completion` to require the 6-arg call with
     `failed=on_done` (matching `15b513af`/a21 F5 + original `@508`) and
     refresh the a25/a28/a47 a28 audit evidence.
  3. R3-F3: correct `docs/parity_playthrough.md` lines 32 and 38 to 770
     records = header + 768 body, event 596.
  4. R3-F4: either add the uncovered literals to PINS/refresh (bridge test,
     `session_ticks` 153.0, a9 audit constants/asserts, a19 postfix
     evidence/test, ref-flow local 627/629 ticks) or note in the handoff that
     future trace changes require full ctest + parity unittests + a9 audit +
     reference-flow regeneration in addition to `--refresh`.
- **Owner report:** append the independent helper verification result for
  final tree `5cb71c28`/`628b8e40`/`af2ddd78` in `reports/tasks/fix12.md`
  (currently marked "Pending helper response on final tree `5cb71c28`").
- **Board:** after pushing this branch I will run `helper-done fix12 --agent
  50` with the final state; if the owner pushes a fix commit above `af2ddd78`,
  re-run the affected checks (pin audit, ctest, a28 audit, duplicate guard,
  docs diff) on that tip before merge.
- **Blocked items** remain blocked as listed above; no console PASS is claimed.
