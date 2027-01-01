# fix12 helper agent-10 — independent F1/F2 cross-review + F2 MarkFamWon branch inversion fix

## Summary

Independent helper slice for `fix12`, stacked on agent-25's F1+F2 commit
`0bec5b2aa51aa0202ad132e1fa38d1292bd5f721` (`origin/agent-25/help-fix12`, base owner
`origin/agent-31/fix12` @ `e2019bb3`). Work is on branch `agent-10/help-fix12`.

Concrete outcome: **agent-25's F2 BustBartender script selection is inverted relative to
the original shipping exe and Kismet**. `BCS_PlayerProgressSubsystem::MarkFamWon` returns
TRUE on the first fam win (`BCS_SaveGame.bHasWonAgainstFam +0x1b8` transitions 0->1) and
FALSE when the flag was already set. The original Kismet `SwitchValue` @4546 selects
`CS_EVENT_010_00` on true and `CS_Battle_Win` on false. `0bec5b2a` instead selected
`CS_Battle_Win` on a fresh round (`was_fam_won == false`) and `CS_EVENT_010_00` when
already won. This helper fixes the mapping in `src/gameplay/main_game_session.cpp`,
refreshes all affected pins/goldens/tests/evidence, and records independent exe,
Kismet and decoded-script evidence under `reports/evidence/fix12/agent10/`.

F1 (BustBoth/T27 `CS_Battle_Draw` deferred coin/restart flow) was independently
reviewed and reproduced; it has no defect in this slice. Double-award and live-original
capture remain **BLOCKED**; PS4 console behavior remains **PENDING**. F5/F7 probe
failures are outside the F1/F2 slice and unchanged.

## Findings

### 1. F2 defect: `MarkFamWon` return value was mapped to the wrong script

- **Original exe** (`PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`, sha256
  `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, 151,393,064 B):
  - `FName -> exec` table at `0x147919960` has entry `MarkFamWon` (name string VA
    `0x1478e2c00`) pointing at exec thunk `0x144d248f0`.
  - Thunk `0x144d248f0` calls `0x144e0d530` (`call` at `0x144d2490e`) and stores the
    returned AL into `[r8]` (Blueprint `ReturnValue`).
  - Implementation `0x144e0d530`: loads `rbx = [rcx+0x3d8]` (`BCS_SaveGame*`, confirmed by
    `analysis/gameplay/bar_state_machine_recovered.json` and reflection dump),
    then `0x144e0d5d2: cmp byte ptr [rbx+0x1b8], 0` / `je 0x144e0d5e8`.
    - If nonzero (`0x144e0d5db`): `xor al, al; ret` -> **FALSE** (already won).
    - If zero (`0x144e0d5e8`): `mov byte ptr [rbx+0x1b8], 1`, optional first-win
      delegate `0x142302eb0(rdi+0xb0, true)` when `[rdi+0x41a]==0`, then
      `mov al, 1; ret` -> **TRUE** (first win).
  - `bHasWonAgainstFam` is `BCS_SaveGame` `BoolProperty` offset `0x1b8` size 1
    (`analysis/rev/snapshots/bar_round.jsonl` line 2 reflection entry).
  - Disassembly committed at `reports/evidence/fix12/agent10/markfamwon_exe_disasm.txt`.

- **Original Kismet** (`GA_MainGameState_BustBartender`, extracted statements
  committed at `reports/evidence/fix12/agent10/bustbartender_markfamwon_kismet.json`):
  - `@4319` GetGameInstanceSubsystem(`BCS_PlayerProgressSubsystem`)
  - `@4349` `MarkFamWon()` -> `@4391 Temp_bool_Variable = CallFunc_MarkFamWon_ReturnValue`
  - `@4410` `CS_EVENT_010_00` asset constant; `@4429` `CS_Battle_Win` asset constant
  - `@4448` empty `CBS_ScriptArgs`
  - `@4546` `RunScriptAsync(EX_SwitchValue(Temp_bool_Variable, false -> CS_Battle_Win,
    true -> CS_EVENT_010_00))` — exactly one script.

- **Defect in `0bec5b2a`** (`BustBartenderState::on_enter`):
  ```cpp
  const bool was_fam_won = ctx.progress->fam_won();
  ctx.progress->mark_fam_won();
  const std::string script_id = was_fam_won ? "CS_EVENT_010_00" : "CS_Battle_Win";
  ```
  On a fresh save (`was_fam_won == false`) the original `MarkFamWon` returns true and
  runs `CS_EVENT_010_00`; the port ran `CS_Battle_Win`. On a repeat win (flag already
  true) the original returns false and runs `CS_Battle_Win`; the port ran
  `CS_EVENT_010_00`. Both branches were wrong, and the `script_select` trace label
  (`MarkFamWon=false/true`) mirrored the inversion.

- **Fix**: keep `mark_fam_won` trace record (state after marking, `fam_won=true`) and
  `ctx.progress->mark_fam_won()`, compute `const bool mark_fam_won_result = !was_fam_won;`
  (matches exe `0x144e0d530` for the in-memory `ProgressSnapshot.fam_won` flag), select
  `mark_fam_won_result ? "CS_EVENT_010_00" : "CS_Battle_Win"`, and record
  `MarkFamWon=<result> -> <script> (SwitchValue @4546)`.

### 2. Decoded result scripts (independent `fix12_script_command_spec.py` oracle)

`python tools\parity\fix12_script_command_spec.py --repo .` -> **81/81 script checks +
7/7 exe checks PASS**, 0 resolution errors, 0 unreferenced exports. Summary committed at
`reports/evidence/fix12/agent10/fix12_script_spec_f2fix_summary.json`.

- `CS_EVENT_010_00` (`/Game/Bacchus/EventScript/Event/EVENT_010`, root export 60):
  61 exports, 57 exec order = 59 commands. `If` export 55 (exec[7]) with condition
  `BCS_ChobiCondition_FamOverkill` (export 33), then-children export 27
  `BCS_ChobiCommand_ShowOverkillBonus` and export 32 `TiltBoard_0`. Root commands:
  `AddCoinBattleWin` export 34 (exec[8]), Wait 0.2 (exec[9]), `HideCoinUI` exports 35
  (exec[20]) and 36 (exec[41]) — twice, `HideOverkillBonus` export 14 (exec[21]), Wait
  0.5 (exec[29]), Wait 1.0 (exec[38]) / (exec[49]), `ShowLevelUp` export 26 (exec[44]),
  `StartSearchMode` export 28 (exec[46]).
- `CS_Battle_Win` (`/Game/Bacchus/EventScript/Battle`, root export 324): 325 exports,
  103 exec order. Complex branching (Switch/Random/If incl. `DemoBuild`, `GameLevel`,
  `KeyItemSpitOnWin`, `FamTableLevel`, `FamInRoom`); `ShowOverkillBonus` export 66
  under nested `If` export 235 (`FamOverkill`), `AddCoinBattleWin` export 125,
  `HideCoinUI` export 126, `HideOverkillBonus` export 43, `ShowLevelUp` export 65,
  `StartSearchMode` exports 70/71/72 (3 commands), 11 Waits.
- Both scripts therefore contain `AddCoinBattleWin`, `HideCoinUI`, `HideOverkillBonus`,
  `ShowLevelUp`, `StartSearchMode`, so the existing `plan_battle_coin_flow` host-effect
  flags apply to either selected script; only the trace script name, decoded command
  count and script audio cues change.

### 3. Observable effect of the fix

- Session trace `full_round --seed 20261229` (577 entries before and after): only six
  lines change (trace diff committed at
  `reports/evidence/fix12/agent10/trace_diff_0bec5b2a_to_f2fix.txt`):
  - line 361 `script_select`: `MarkFamWon=false -> CS_Battle_Win` becomes
    `MarkFamWon=true -> CS_EVENT_010_00`
  - line 363 `script`: `CS_Battle_Win async` -> `CS_EVENT_010_00 async`
  - line 364 `script_completed`: `CS_Battle_Win` -> `CS_EVENT_010_00`
  - line 373 `search_mode_start`: `<- CS_Battle_Win StartSearchMode` ->
    `<- CS_EVENT_010_00 StartSearchMode`
  - line 377 `transition`: `after CS_Battle_Win completion` -> `after CS_EVENT_010_00 completion`
  - line 581 `hash=9f4a407c8322093e` -> `hash=c98f26a4ad3313af`
  - Seed 12345: 577 entries, `hash=38aade8232eb8e72` (was `c8e8f9c22cebcee7`).
  - `analysis/gameplay/r15_full_round_trace.txt` regenerated from stdout (LF, 34,842 B,
    sha256 `69b209166346b02bb15daace9fa68bb714375d3db8e0bc25d606e10ef528bc10`).
- Playthrough `dg_playthrough` (two identical deterministic runs, 101,989 B,
  sha256 `f7aeaf1024094203ef2d94d707a2c5a7ff4cbb8514c03643758869f4385d1ff8`):
  - records 748 -> **749**, body_records 746 -> **747**, final_tick 2674,
    final_screen `load` (was 101,876 B, sha256 `96f5f5e8...`).
  - audio cues 12 -> **13**: bgm 4, one_shot 9, scripts 4, `me/me002` = 1 (now played by
    `CS_EVENT_010_00`), `bgm/bgm130` = 1 unchanged.
  - `script_commands_executed` 1032 -> **972** (`CS_EVENT_010_00` has fewer decoded
    commands than `CS_Battle_Win`), script_dispatches/executions 56, faults 0, session
    entries 577, ticks 32; result_bound 37, status_rows 4, save_profile 4623 B unchanged.
  - `analysis/parity/p20_full_playthrough.trace.jsonl` and
    `analysis/parity/p20_trace_golden.json` regenerated by `p20_trace_tool.py`;
    `validate` PASS, `check-golden` PASS, `p20_agent47_scoring_flow_audit.py` **79/79
    checks PASS**.

### 4. Layering / residual approximations (cross-review notes, not changed in scope)

- Host effects are applied once: `StoryScriptRunner`/ScriptVm executes the selected
  script into its own `ScriptExecution` events, while `apply_battle_result_script_commands`
  is the single session-level effect layer at completion. Tests assert exactly one
  `search_mode_start` (`SearchModeService::start(true, false)` called once), one
  `add_coin`, one `victory_coin`.
- `apply_battle_result_script_commands` gates `HideOverkillBonus` on
  `plan.runs_show_overkill_bonus`. Both result scripts do have an unconditional
  `HideOverkillBonus`, so current behavior is correct, but the coupling is fragile;
  recommend a dedicated `runs_hide_overkill_bonus` flag in a follow-up cleanup.
- `plan_battle_coin_flow` remains a flat-flag approximation: it does not model
  `CS_Battle_Win`'s Switch/Random/If branches (3 `StartSearchMode` commands, waits,
  dialogue/growth branches) nor `CS_EVENT_010_00`'s `TiltBoard_0` under `If
  FamOverkill`. This predates the fix (agent-25 slice) and is tracked as residual, not
  an F2 regression.
- F1 (`BustBothState`): single async `CS_Battle_Draw`, deferred `AddCoinBattleWin ->
  HideCoinUI -> RestartMainGame -> Start`; `WB_Ending_Kari`/`mark_fam_won` untouched;
  matches Kismet/probe `f1_f7_bustboth_t27` (all checks pass). No change made.

### 5. Peer artifacts that still carry the old inverted pins (not edited by helper)

- `reports/helpers/fix12-agent-25.md` and `reports/evidence/fix12/agent25/*` still state
  the old mapping/pins (`9f4a407c8322093e`, `c8e8f9c22cebcee7`, `96f5f5e8...`, 1032
  commands). Per fleet rules this helper did not edit another agent's report/evidence;
  agent-25/owner must adopt the corrected values on merge.
- Agent-23's unmodified lifecycle probe (`work/a23_probe`) records
  `script_calls` per F2 scenario. Before fix: fresh `CS_Battle_Win:async`, already-won
  `CS_EVENT_010_00:async`; after fix: fresh `CS_EVENT_010_00:async`, already-won
  `CS_Battle_Win:async`. Its 8 checks per F2 scenario are script-identity-agnostic
  (single call / not both / async / ordering), so the score stays 30/36 both before and
  after (6 failures are F5 GameOver 2 and F7 Ending_01 4, outside this slice). Agent-23
  should add identity assertions so the semantics are locked.

## Changes

Branch `agent-10/help-fix12` (stacked on `0bec5b2a`, commit parent = `0bec5b2a`):

- `src/gameplay/main_game_session.cpp`: `BustBartenderState` computes
  `mark_fam_won_result = !was_fam_won`, uses it for script selection and
  `script_select` trace label; comments cite exe `0x144d248f0`/`0x144e0d530`,
  `+0x1b8` and Kismet `@4349`/`@4546`.
- `tests/gameplay/test_story_script_runner.cpp`: trace hash `c98f26a4ad3313af`,
  `win_calls == 0` / `event_010_calls == 1`, executed commands pinned 972, CS_EVENT_010_00
  decoded command assertions (AddCoinBattleWin, 2x HideCoinUI, HideOverkillBonus,
  ShowLevelUp, StartSearchMode), plus separate CS_Battle_Win decode check.
- `tests/gameplay/test_main_game_session_scenario.cpp`: hash pins/comments
  `c98f26a4ad3313af` and `38aade8232eb8e72`; first-round assertions include
  `mark_fam_won`, `script_select MarkFamWon=true -> CS_EVENT_010_00`, `script
  CS_EVENT_010_00 async`.
- `tests/gameplay/test_main_game_session_results.cpp`: fresh-first-win and abort cases
  expect `CS_EVENT_010_00`/`MarkFamWon=true`; pre-marked `fam_won` case expects
  `CS_Battle_Win`/`MarkFamWon=false`; search-mode trace source updated; lifecycle
  ordering/coin assertions unchanged.
- `tests/ps4_app/test_runtime_engine.cpp`: trace hash `c98f26a4ad3313af`,
  `gameplay_script_commands == 972`.
- `tests/ps4_app/test_runtime_real_flow.cpp`: comment updated (hash/semantics).
- `tests/playthrough/test_playthrough.cpp`: audio counters 13/4/9/4, `me/me002 == 1`.
- `tests/playthrough/CMakeLists.txt`: CLI regex `records=749 body_records=747`.
- `tools/parity/p20_agent47_scoring_flow_audit.py` + `tests/parity/test_p20_agent47_scoring_flow_audit.py`:
  `P86_SESSION_TRACE_HASH`/`P86_SEED12345_HASH` and r15 byte/sha comments updated.
- Regenerated: `analysis/gameplay/r15_full_round_trace.txt`,
  `analysis/parity/p20_full_playthrough.trace.jsonl`,
  `analysis/parity/p20_trace_golden.json`.
- New independent evidence: `reports/evidence/fix12/agent10/`
  (`markfamwon_exe_disasm.txt`, `bustbartender_markfamwon_kismet.json`,
  `fix12_script_spec_f2fix_summary.json`, `lifecycle_probe_before_0bec5b2a.json`,
  `lifecycle_probe_after_f2fix.json`, `trace_diff_0bec5b2a_to_f2fix.txt`,
  `f2_fix_verification.json`, `ctest_198_of_198_tail.txt`).

## Verification

Toolchain: MinGW `C:/mingw64/bin/g++.exe` + Ninja
(`C:/ProgramData/chocolatey/bin/ninja.exe`), Release, worktree
`C:/dgps4-a10/work/wt_a10_f1f2`, build dir `C:/dgps4-a10/work/build_a10_f1f2`.

| Check | Command | Result |
|---|---|---|
| Build | `cmake --build C:\dgps4-a10\work\build_a10_f1f2 -j 8` | success, all targets |
| Full ctest | `ctest --test-dir work\build_a10_f1f2 --output-on-failure -j 8` | **198/198 passed** (16.67 s) |
| Gameplay session tests | `work\build_a10_f1f2\bin\dg_gameplay_session_tests.exe` | **40/40 tests passed, 0 failed checks** |
| Runtime engine tests | `work\build_a10_f1f2\bin\dg_ps4_runtime_engine_tests.exe` | PASS (`c98f26a4ad3313af`, commands 972) |
| Playthrough tests | `dg_playthrough_tests.exe` | 2/2 passed |
| Playthrough CLI x2 | `dg_playthrough.exe --repo-root ... --out pt_fix_out1/out2` | identical runs: `ok=1 records=749 body_records=747 final_tick=2674 final_screen=load sha256=f7aeaf1024094203ef2d94d707a2c5a7ff4cbb8514c03643758869f4385d1ff8` (101,989 B) |
| Trace seed 20261229 | `dg_gameplay_session_trace.exe full_round --seed 20261229` | 577 entries, `hash=c98f26a4ad3313af`; stdout == committed `r15_full_round_trace.txt` |
| Trace seed 12345 | `dg_gameplay_session_trace.exe full_round --seed 12345` | 577 entries, `hash=38aade8232eb8e72` |
| Trace tool | `p20_trace_tool.py validate` / `check-golden` | PASS / PASS (749 records, sha `f7aeaf10...`) |
| Agent-47 audit | `p20_agent47_scoring_flow_audit.py --trace ...` | PASS, **79/79 checks** |
| Script command spec | `fix12_script_command_spec.py --repo .` | **81/81 script + 7/7 exe checks** |
| p20/fix12 parity unittests | `python -m unittest tests.parity.test_p20_* test_fix12_*` | 145 tests OK (skipped=2) |
| Full parity unittests | `python -m unittest discover -s tests/parity` | 316/320; 4 pre-existing unrelated `p16_agent38` failures (`p16_agent38_emit.py` KeyError `coins` / host hook compile) |
| Agent-23 probe | `work\a23_probe\run_probe.ps1 -BuildDir build_a10_f1f2 -CandidateRoot wt_a10_f1f2` | 30/36 (unchanged count); F2 `script_calls` flipped to `CS_EVENT_010_00` fresh / `CS_Battle_Win` already-won |

Baseline on `0bec5b2a` before the fix reproduced: ctest 198/198, gameplay 40/40,
trace `9f4a407c8322093e` / seed12345 `c8e8f9c22cebcee7`, playthrough 748/746 records
(101,876 B, sha `96f5f5e8...`), script spec 81/81 + 7/7, probe 30/36.

## Handoff / Next steps

- **Integrate this stacked branch** (`agent-10/help-fix12`, parent `0bec5b2a`) into the
  `fix12` integration branch; it is a 1-file production fix + test/pin/evidence
  refresh. If agent-25 or the owner has since changed `BustBartenderState`, keep the
  `mark_fam_won_result = !was_fam_won` mapping and the `MarkFamWon=<result> -> <script>`
  trace label.
- **Agent-25 / agent-31 / agent-46:** adopt corrected F2 semantics and refresh
  report/evidence pins from this branch (`c98f26a4ad3313af`, `38aade8232eb8e72`,
  749/747 records, `f7aeaf10...`, 972 commands, audio 13/4/9/4). Old values
  `9f4a407c8322093e` / `c8e8f9c22cebcee7` / `96f5f5e8...` / 1032 are superseded.
- **Agent-23:** add script-identity assertions to the lifecycle probe (fresh win ->
  `CS_EVENT_010_00`, already-won -> `CS_Battle_Win`); the probe's recorded
  `script_calls` now match the original exe/Kismet mapping.
- **Out of scope / unchanged:** F5 `f5_gameover` (6/8) and F7 `f7_ending_01` (2/6)
  probe failures belong to their owners (agent-18/21, agent-60); the flat
  `plan_battle_coin_flow` approximation and the `HideOverkillBonus` flag coupling are
  residual items for the owner.
- **BLOCKED:** double-award timing (`AddCoinBattleWin` script command vs later PopCoin
  `@1646 AddCoin`) still needs a live-original runtime capture; port awards once and
  documents it. No live-original capture is available in this environment.
- **PENDING:** PS4 console hardware verification of the result flow/goldens.
