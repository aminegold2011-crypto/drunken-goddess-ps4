# fix12-agent-50 — F2 MarkFamWon polarity fix, refreshed pins/goldens, independent original-exe / probe / par03 / playthrough verification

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
`ProgressService::mark_fam_won()` return `bool`, implements the 0→1 transition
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
    script_id = was_fam_won ? "CS_EVENT_010_00" : "CS_Battle_Win"` — inverted.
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
  lifecycle probe (`fix12_lifecycle_probe_after_polarity.json`): 32/38 pass —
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
  `MemoryProgressService::mark_fam_won()` returns true only on the 0→1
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
  `f5_gameover` 6/8, `f7_ending_01` 2/6 — remaining 6 failures are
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

## Round 2 (2027-01-01, fresh RDP) — agent-60 F7 cross-review and WB_GameOver Retry/Title fix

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
