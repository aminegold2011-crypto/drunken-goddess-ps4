# fix12a helper agent-19 — decoded result-script command order fix, regression test and independent decoded-vs-runtime audit

## Summary

Helper on board `fix12a` (owner a25, integration tree `origin/agent-20/fix12`).
Base: `f6a226f7` (owner a20 WIP, merged into helper branch at `fa008de8`).
Deliverable commit: `a0353c17` on `agent-19/help-fix12a`.

Found and fixed one real original-vs-port order mismatch in the result-script
command executor: for `CS_EVENT_010_00` (fresh-save BustBartender win) the port
emitted both decoded `HideCoinUI` commands back-to-back before
`HideOverkillBonus`, while the original shipping decoded script
(`analysis/gameplay/event_scripts_decoded.json`, root `Commands` order) runs
`HideCoinUI` @exec 20 -> `HideOverkillBonus` @exec 21 -> second `HideCoinUI`
@exec 41 -> `ShowLevelUp` @exec 44 -> `StartSearchMode` @exec 46.

Delivered:

1. Fix in `src/gameplay/main_game_session.cpp`
   (`apply_battle_result_script_commands`): first `HideCoinUI` before
   `HideOverkillBonus`, remaining `HideCoinUI` runs after it (so
   `CS_Battle_Win`/`CS_Battle_Draw` with count 1 are unchanged, and
   `CS_EVENT_010_00` with count 2 matches the decoded order). Presentation sink
   order (`out_coin_ui("WB_MainGame")` twice around
   `hide_widget("WB_OverkillBonus")`) follows the same split.
2. Exact-order regression test
   `fix12a_result_script_command_order_matches_decoded` in
   `tests/gameplay/test_main_game_session_results.cpp`: asserts the exact
   ordered `script_command` detail list and presentation flow for
   `CS_EVENT_010_00` (overkill>0 and overkill=false), `CS_Battle_Win` and
   `CS_Battle_Draw`, plus no `hide_widget("WB_MainGame")` and no
   `WB_CoinFlipResult` on the default path.
3. Independent audit tool `tools/parity/fix12a_agent19_result_command_audit.py`
   (+ 6-test stdlib unittest `tests/parity/test_fix12a_agent19_result_command_audit.py`).
   It walks the raw decoded root `Commands` of `CS_EVENT_010_00`,
   `CS_Battle_Win` and `CS_Battle_Draw` (does not import
   `fix12_script_command_spec.py`, `scoring.cpp` tables or the decoder) and
   compares the ordered decoded oracle against every result-script run parsed
   from a session trace. Committed evidence in
   `reports/evidence/fix12a/agent-19/`: pre-fix baseline trace FAIL (1 order
   mismatch) and post-fix fresh trace PASS (7 checks, 0 mismatches).

## Findings

### Decoded original order (oracle, read directly from raw decoded assets)

Source: `analysis/gameplay/event_scripts_decoded.json`
(3,447,156 B, sha256
`4033434e0ee73f341e68dfb9763e86ad9f560c735302889e9608a86a394dd52c`),
original shipping exe pinned sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`.
Root export `Commands` arrays resolved by export name (package_index =
export_index+1), `CBS_Command_If` expanded on
`BCS_ChobiCondition_FamOverkill_0`, `CBS_Command_Switch` cases walked:

- `CS_EVENT_010_00`
  - overkill=true: `ShowOverkillBonus`, `AddCoinBattleWin`, `HideCoinUI`,
    `HideOverkillBonus`, `HideCoinUI`, `ShowLevelUp`, `StartSearchMode`
  - overkill=false: `AddCoinBattleWin`, `HideCoinUI`, `HideOverkillBonus`,
    `HideCoinUI`, `ShowLevelUp`, `StartSearchMode`
- `CS_Battle_Win`
  - overkill=true: `ShowOverkillBonus`, `AddCoinBattleWin`, `HideCoinUI`,
    `HideOverkillBonus`, `ShowLevelUp`, `StartSearchMode`
  - overkill=false: `AddCoinBattleWin`, `HideCoinUI`, `HideOverkillBonus`,
    `ShowLevelUp`, `StartSearchMode`
  - (`CBS_Command_Switch_8` has three mutually exclusive Jump cases, each
    reaching one `StartSearchMode` at execution index 66/79/92; collapsed to a
    single occurrence)
- `CS_Battle_Draw`: `AddCoinBattleWin`, `HideCoinUI`, `RestartMainGame`
  (no `HideOverkillBonus`; `HideCoinUI` count 1)

No unmodeled conditionals gate any result command in the three scripts
(audit decodes overkill true/false with 0 unmodeled conditionals).

### Runtime mismatch before fix (baseline on f6a226f7)

Fresh `dg_gameplay_session_trace.exe full_round --seed 20261229` (602 lines =
598 trace rows + 4 footer lines, ticks=153, hash `c187ff5fc44a2794`):

```
362|20|script|BustBartender|CS_EVENT_010_00 async
363|20|script_completed|BustBartender|CS_EVENT_010_00
364|20|script_command|BustBartender|ShowOverkillBonus
365|20|script_command|BustBartender|AddCoinBattleWin PopCoinUI -> Delay(0.5) -> CalcVictoryCoinReward -> AddCoin
368|20|script_command|BustBartender|HideCoinUI
369|20|script_command|BustBartender|HideCoinUI        <-- wrong: both before HideOverkillBonus
370|20|script_command|BustBartender|HideOverkillBonus
371|20|script_command|BustBartender|ShowLevelUp
372|20|script_command|BustBartender|StartSearchMode win=true
```

Audit on baseline trace:
`FAIL: 1 run(s), 1 failed check(s), 1 order mismatch(es)` — expected
`... HideCoinUI, HideOverkillBonus, HideCoinUI ...`, observed
`... HideCoinUI, HideCoinUI, HideOverkillBonus ...`.

### Runtime after fix

Fresh trace (602 lines, ticks=153, hash `4ad6ae2c8637439e`):

```
368|20|script_command|BustBartender|HideCoinUI
369|20|script_command|BustBartender|HideOverkillBonus
370|20|script_command|BustBartender|HideCoinUI
371|20|script_command|BustBartender|ShowLevelUp
372|20|script_command|BustBartender|StartSearchMode win=true
```

Diff baseline vs post-fix: only rows 369/370 swapped plus the hash footer
(`c187ff5fc44a2794` -> `4ad6ae2c8637439e`). Audit on post-fix trace:
`PASS: 1 result-script run(s), 7 checks, 0 mismatches`.

### Observational note (a34 slice, not changed by this helper)

On this base the trace still records `script_completed` (row 363) before the
decoded `script_command` rows (364+). The audit records
`commands_before_script_completed=false` as informational and does not fail on
it; helper a34 `782f954f` addresses the command-before-`script_completed`
ordering on `agent-34/help-fix12a`. This helper's C++ regression test asserts
command/presentation order independent of the `script_completed` row position
so it stays valid when a34 is merged.

### Peer/owner branch review at time of delivery

`origin/agent-25/fix12a` did not exist yet (owner has not pushed).

- `origin/agent-6/help-fix12a` `6ac1cd76` (base `f6a226f7`) fixes the same
  ordering defect via a new `BattleCoinFlowPlan::hide_coin_ui_after_overkill_count = 1`
  for `CS_EVENT_010_00` (set in `src/gameplay/scoring.cpp`) and split
  before/after loops in the session plus tests in
  `test_main_game_session_results.cpp`/`test_scoring.cpp` and its own audit
  tool/evidence. Equivalent decoded order; the two changes overlap in the same
  function and will conflict textually. Owner should integrate one (a6's plan
  field is more general/additive) rather than both; our regression test and
  audit tool remain valid independent checks of the merged result.
- `origin/agent-34/help-fix12a` `782f954f` (base `c73d1677`, older than
  `f6a226f7`) runs decoded result commands before `script_completed` and
  refreshes r15/p20 pins on its tree. Its pinned r15 trace
  (`f0f93c9e53e82cc6`, 597 rows) predates the f6a226f7 double-`HideCoinUI`
  change (only one `HideCoinUI` row at 367) — do not take its pins as final;
  rebase a34's execution change onto the merged tree and regenerate pins once
  on the final head.
- `origin/agent-28/help-fix12a` `60d3b6b2` (base `c73d1677`) implements
  distinct Kismet no-op abort/fail handler routing for BustBoth/BustBartender
  with tests. It also needs rebasing onto `f6a226f7`; its test updates encode
  the original no-op abort/fail continuation and supersede the base tests that
  expected old abort continuation.

### Pre-existing baseline failures (not caused by this change)

Same before and after on `f6a226f7`:

- `dg_gameplay_session_tests.exe`: 8 failed checks in 2 stale-pin tests
  (`test_story_script_runner.cpp:639,642`,
  `test_main_game_session_scenario.cpp:84,85,106,119,217,220`) expecting
  597 rows / `a6ce4727d645f155` (seed 12345 `581e1b878bc2cfbb`) while the tree
  produces 598 rows. Summary improved from `55/57 tests passed, 8 failed checks`
  to `56/58 tests passed, 8 failed checks` (the +1 passing test is the new
  `fix12a_result_script_command_order_matches_decoded`).
- `ctest`: 198/204 passing, same 6 failing suites before and after:
  139 `gameplay.session_controller`, 188 `dg_ps4_runtime_real_flow_tests`,
  189 `dg_ps4_runtime_engine_tests`, 193
  `dg_fix12_agent51_overkill_bridge_tests`, 202 `dg_playthrough_tests`,
  203 `dg_playthrough_cli` (all stale 597-row / `a6ce4727d645f155` pins).

Pins in `analysis/gameplay/r15_full_round_trace.txt` (still the old
`a6ce4727d645f155` committed trace with a single `HideCoinUI`), p20, goldens and
playthrough pins were deliberately **not** modified; owner/integrator
regenerates them once on final merged head (required after a6 order fix + a34
command-before-completed + owner a25 slices). Running the audit tool against
the current committed trace therefore reports FAIL (1 mismatch) until that pin
refresh, which is expected.

## Changes

Branch `agent-19/help-fix12a`, commit `a0353c17`:

- `src/gameplay/main_game_session.cpp` — `apply_battle_result_script_commands`:
  extract `emit_hide_coin_ui` lambda; emit first `HideCoinUI` before
  `HideOverkillBonus`, then remaining (`hide_coin_ui_runs - 1`) after it.
- `tests/gameplay/test_main_game_session_results.cpp` — new
  `fix12a_result_script_command_order_matches_decoded` DG_TEST with helpers
  `fix12a_script_commands`, `fix12a_presentation_flow`, covering
  CS_EVENT_010_00 (both overkill branches), CS_Battle_Win and CS_Battle_Draw
  exact command order + presentation flow + absence of widget-hide /
  `WB_CoinFlipResult`.
- `tools/parity/fix12a_agent19_result_command_audit.py` — independent decoded
  root-command walker + trace parser/auditor (`--trace`, `--json-out`,
  deterministic JSON, non-zero exit on mismatch).
- `tests/parity/test_fix12a_agent19_result_command_audit.py` — 6 stdlib tests
  (decoded oracle sequences, good order pass, old loop order fail with exact
  mismatch, commands-before-completed informational, Win+Draw run parsing,
  committed evidence pins).
- `reports/evidence/fix12a/agent-19/result_command_audit_prefix_baseline.json`
  (passed=false, 1 order mismatch on baseline trace hash
  `c187ff5fc44a2794`).
- `reports/evidence/fix12a/agent-19/result_command_audit_postfix.json`
  (passed=true, 7 checks/0 failed on post-fix trace hash
  `4ad6ae2c8637439e`).

## Verification

Build (MinGW/Ninja, 671-target tree, `C:\mingw64\bin` on PATH):

```
ninja -C C:\dgps4-a19\work\build-a19-fix12a -j 8 dg_gameplay_session_tests dg_gameplay_session_trace
```
Result: links `bin\dg_gameplay_session_tests.exe` and
`bin\dg_gameplay_session_trace.exe`.

C++ regression test (filtered label still runs full binary; new test row):

```
.\bin\dg_gameplay_session_tests.exe
[ RUN  ] fix12_bust_both_draw_coin_flow_deferred
[  OK  ] fix12_bust_both_draw_coin_flow_deferred
[ RUN  ] fix12_bustbartender_result_lifecycle_and_script_choice
[  OK  ] fix12_bustbartender_result_lifecycle_and_script_choice
[ RUN  ] fix12a_result_script_command_order_matches_decoded
[  OK  ] fix12a_result_script_command_order_matches_decoded
Summary: 56/58 tests passed, 8 failed checks
```
The 8 failed checks are the 2 pre-existing stale-pin tests listed above
(`test_story_script_runner.cpp`, `test_main_game_session_scenario.cpp`).

Fresh traces:

```
.\bin\dg_gameplay_session_trace.exe full_round --seed 20261229
```
Baseline (pre-fix, saved `C:\dgps4-a19\work\r15-a19-baseline.txt`): 602 lines,
ticks=153, hash `c187ff5fc44a2794`.
Post-fix (saved `C:\dgps4-a19\work\r15-a19-postfix.txt`): 602 lines, ticks=153,
hash `4ad6ae2c8637439e`; only rows 369/370 (`HideCoinUI`/`HideOverkillBonus`)
swapped.

Independent audit tool:

```
python tools\parity\fix12a_agent19_result_command_audit.py --trace C:\dgps4-a19\work\r15-a19-baseline.txt
FAIL: 1 run(s), 1 failed check(s), 1 order mismatch(es)   (rc=1)
  order mismatch CS_EVENT_010_00@362: expected [ShowOverkillBonus, AddCoinBattleWin, HideCoinUI, HideOverkillBonus, HideCoinUI, ShowLevelUp, StartSearchMode] observed [ShowOverkillBonus, AddCoinBattleWin, HideCoinUI, HideCoinUI, HideOverkillBonus, ShowLevelUp, StartSearchMode]

python tools\parity\fix12a_agent19_result_command_audit.py --trace C:\dgps4-a19\work\r15-a19-postfix.txt
PASS: 1 result-script run(s), 7 checks, 0 mismatches (trace hash 4ad6ae2c8637439e)   (rc=0)

python tools\parity\fix12a_agent19_result_command_audit.py --quiet   (committed trace pin, pre-refresh)
FAIL: 1 run(s), 1 failed check(s), 1 order mismatch(es)   (rc=1; expected until owner regenerates pin)
```

Python unittest:

```
python tests\parity\test_fix12a_agent19_result_command_audit.py -v
Ran 6 tests in 0.387s
OK
```

Full ctest (Release, -j 8):
`198/204 passed, 6 failed` — same 6 stale-pin suites as baseline (139, 188,
189, 193, 202, 203). Logs:
`C:\dgps4-a19\work\ctest-a19-fix12a-baseline.log`,
`C:\dgps4-a19\work\ctest-a19-fix12a-after-orderfix.log`.

Original-PS4 live/console capture remains BLOCKED/PENDING; all evidence here is
from decoded original assets + host session runtime trace.

## Handoff / Next steps

1. Owner a25: rebase/merge `agent-19/help-fix12a` (`a0353c17`) or a6's
   equivalent `6ac1cd76` order fix (not both loops) onto final integration
   head; keep `fix12a_result_script_command_order_matches_decoded` and the
   audit tool/unittest as independent verification.
2. Owner a25: rebase a28 `60d3b6b2` (abort/fail no-op routing) and a34
   `782f954f` (commands before `script_completed`) onto latest tree; do not
   reuse a34's `f0f93c9e53e82cc6` / 597-row pins.
3. Regenerate r15 trace (`seed 20261229`, `seed 12345`), p20 trace/golden,
   docs and all 597-row pins exactly once on the final merged head (expected
   post-merge hash after order fix + a34 will differ from both
   `4ad6ae2c8637439e` and `f0f93c9e53e82cc6`), then rerun:
   `python tools\parity\fix12a_agent19_result_command_audit.py` (expect rc=0),
   `dg_gameplay_session_tests.exe`, full ctest.
4. Also verify a52/a9 saved-progress -> session bridge slice (`f8db4ee9`) and
   a30/a6 gate checks (no `WB_CoinFlip` default path, `bIsRecoverCoinFlip`
   gate, `MarkFamWon` polarity) on the final owner tree before `done`.

---

# Round 2 (final owner head `91579662`): independent verification of agent-16 IsFamOverkill player-busted (`+0x120`) fix

## Summary

Second helper round on `fix12a` after owner a25 delivered final head
`origin/agent-25/fix12a @ 91579662` (board record `128fa456`).
Round-1 decoded order fix (`a0353c17`) is already integrated there.

On `91579662` one confirmed F1/F2 reward-wiring mismatch remained: original
`IsFamOverkill 0x144df26b0` rejects a busted Player (`playerStatus.byte[+0x120] != 0`),
and `CalcVictoryCoinReward 0x144ded2b0` calls it at `0x144ded350` before adding
`Rule.OverkillCoinPerAlcohol * GetExcessAlcohol(Fam)`. The owner tree hardcoded
`byte_0x120 = 0` in `scoring::evaluate_overkill` and
`scoring::evaluate_victory_coin_reward` and evaluated overkill in `CheerState`
before resolving `player_busted`, so a `BustBoth` (both Player and Fam bust)
added the overkill bonus to `CS_Battle_Draw -> AddCoinBattleWin`.

Helper a16 delivered the fix on `origin/agent-16/help-fix12a @ 1a51af47`
(one commit on `91579662`). This round independently **reviewed and verified**
that fix on a second RDP (fresh build, independent original-exe disassembly and
caller xref scan, A/B pre/post-fix reproduction, full ctest and trace pins).
No defect was found in a16's change; no source change was needed from this
helper. Branch `agent-19/help-fix12a` merges `1a51af47` on top of `91579662`
(`a79681e5`; branch tree = a16 tree + this report + round-2 evidence under
`reports/evidence/fix12a/agent-19/`).

## Findings

### Original exe evidence (independent, this RDP)

Exe `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
151,393,064 B, sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
image base `0x140000000` (pefile 2024.8.26 + capstone 5.0.7; raw evidence in
`reports/evidence/fix12a/agent-19/round2_independent_exe_xref.txt`):

- `IsFamOverkill 0x144df26b0`:
  - Fam status `[rcx+0xb8]->+0x340`; `call 0x144daa4d0` (GetExcessAlcohol) at
    `0x144df26f5`; margin `rule(+0x2d0) ? max(int[rule+0xec],1) : 10`
    (`0x144df270d..0x144df2724`);
  - Player status `[rcx+0xb0]->[+0x340]`; `0x144df273c: 80 ba 20 01 00 00 00`
    `cmp byte ptr [rdx+0x120], 0`; `je 0x144df2749`, `mov dl,1` @`0x144df2745`,
    `xor dl,dl` @`0x144df2749`;
  - result true iff fam!=null, player!=null, player[+0x340]!=null,
    `excess >= margin` (`0x144df275f cmp esi,eax; jl false`), `dl == 0`
    (`0x144df2763 test dl,dl; jne false; mov al,1`).
- `CalcVictoryCoinReward 0x144ded2b0`:
  - base = `levelMultiplier([+0x54] default 2) * (player[+0x340]+0x124 + fam[+0x340]+0x124)`;
  - `0x144ded350 call 0x144df26b0`; `0x144ded355 test al,al`;
    `0x144ded357 je 0x144ded3a1` skips the overkill term (jump target returns
    the base as double);
  - true path `0x144ded367 call 0x144daa4d0`, per-alcohol `rule[+0xf0]` clamped
    >=0 default 5 (`0x144ded378..0x144ded38b`), `imul rcx,rax` / `add rcx,rbp`
    (`0x144ded393/0x144ded397`), then tail-jump `ApplyCoinGainedMultiplier 0x144deb5f0`.
- Bust flag store (drink apply): `0x144daa389 mov eax,[rsi+0x12c]`;
  `0x144daa38f cmp [rsi+0x124],eax`; `0x144daa395 jl 0x144daa46a` (not busted);
  otherwise `0x144daa3a2 c6 86 20 01 00 00 01 mov byte ptr [rsi+0x120],1`.
- Independent `.text` E8-rel32 scan: `IsFamOverkill 0x144df26b0` has exactly 4
  callers: `0x144d23970` (UFunction thunk), `0x144d91550`
  (`BCS_ChobiCondition_FamOverkill` handler per
  `analysis/gameplay/eventscript_handler_contract.json`),
  `0x144ded350` (CalcVictoryCoinReward), `0x144df7f66` (inside `0x144df7ef0`,
  helper called by `0x144d915c0` = `BCS_ChobiCondition_FamRetreatOnWin`;
  composite predicate, separate slice). `CalcVictoryCoinReward` has 1 caller
  (`0x144d1ca70`).
- `analysis/gameplay/bar_rule_vectors.json` V125..V135 match the reference;
  V128 `[10,true,true,true,true,false,0] => false` (busted player) vs V125
  `[10,true,true,true,false,false,0] => true`.

### Port surfaces checked for the `+0x120` byte

- `scoring::evaluate_overkill` (`scoring.cpp:2139`) — fixed by a16 to set
  `status_obj["byte_0x120"] = player_busted ? 1 : 0` (line 2158).
- `scoring::evaluate_victory_coin_reward` (`scoring.cpp:1831`) — fixed
  (line 1890/1891) from `VictoryCoinInput::player_busted`.
- `CheerState::on_enter` (`main_game_session.cpp:2033-2060`) — a16 resolves
  `player_busted`/`fam_busted` right after drink application, publishes
  `ctx.last_player_busted`/`last_fam_busted` before `evaluate_overkill` and the
  `on_overkill_evaluated` observer, and passes `player_busted` into
  `evaluate_overkill`.
- `evaluate_session_victory_coin` forwards `ctx.last_player_busted`
  (`main_game_session.cpp:2382`); full-round StoryScriptRunner wrapper passes
  it to `apply_fam_overkill` (`:3725`); `RuntimeEngine::launch_gameplay`
  passes it to `apply_battle_overkill` (`runtime_engine.cpp:780`);
  `apply_fam_overkill`/`apply_battle_overkill`/`bind_overkill` gained optional
  `player_busted = false` (existing callers unchanged).
- `git grep byte_0x120 src/` on the merged branch: only dynamic values remain
  (`scoring.cpp:1890`, `:2157`), the recovered reference
  (`scoring_recovered.cpp`), and the UI predicate field
  (`scoring_ui.cpp:643`). No hardcoded `0` path left.
- `bind_overkill` has no production caller in `src/` (definition + tests only);
  `apply_battle_overkill` production caller is `runtime_engine.cpp` only.
- Review note (not a defect): the optional `player_busted=false` default on
  `apply_fam_overkill`/`apply_battle_overkill`/`bind_overkill` is for
  legacy/test callers without live actor state; all production session/runtime
  callers forward `ctx.last_player_busted`/`player_busted`, so the default is
  never used on the default game path.

### A/B proof on the same tree (agent-19 RDP)

Temporarily restoring the pre-fix hardcoded `byte_0x120 = 0.0` in both
`scoring.cpp` functions and rebuilding only `dg_scoring_tests` +
`dg_gameplay_session_tests` reproduced the old mismatch exactly
(`round2_a16_ab_prefix_fail.txt`):

- `dg_scoring_tests`: `17/18 tests passed, 7 failed checks`
  (`fix12a_agent16_is_fam_overkill_excludes_busted_player` FAIL).
- `dg_gameplay_session_tests`: `62/63 tests passed, 7 failed checks`:
  `ctx.overkill_excess == 0 (got 10)`, missing `overkill=false` trace,
  `victory_coin base=62` missing, **`base=112` present**, `coin() == 62 (got 112)`.

Restoring a16's code and rebuilding: `dg_scoring_tests` 18/18,
`dg_gameplay_session_tests` 63/63 (`round2_a16_ab_postfix_pass.txt`).

## Changes

This helper round is verification + evidence; the only source change on the
branch is helper a16's reviewed commit `1a51af47` (merged at `a79681e5` on
top of owner `91579662`): `scoring.h/.cpp`, `main_game_session.cpp`,
`condition_providers.hpp/.cpp`, `event_router.hpp/.cpp`, `runtime_engine.cpp`,
`scoring_ui.h/.cpp`, four test files, audit tool
`tools/gameplay/fix12a_agent16_overkill_busted_audit.py`, a16 evidence/report.

Added by this helper under `reports/evidence/fix12a/agent-19/`:

- `round2_independent_exe_xref.txt` — independent xref scan, disassembly of
  `0x144df26b0` / `0x144ded2b0` / drink bust-flag store, handler mapping,
  V125-V135 vectors.
- `round2_a16_overkill_busted_audit_agent19.{json,txt}` — my run of a16's
  audit tool against the original exe (`40/40`).
- `round2_a16_ab_prefix_fail.txt`, `round2_a16_ab_postfix_pass.txt` — A/B
  reproduction on the merged tree.
- `round2_a16_targeted_tests.txt`, `round2_a16_ctest_summary.txt`,
  `round2_a16_trace_pin.txt` — post-fix test/ctest/pin results.
- Also cleaned branch ancestry drift vs owner: reset `board/tasks.json` to
  owner's blob and dropped the inherited `.github/workflows/ps4-emulator.yml`
  (both were carried by this helper branch's old base, not owner's tree), so
  the branch diff against `91579662` is exactly a16's fix + this report +
  evidence.

## Verification

Environment: Windows RDP `C:\dgps4-a19`; MinGW g++ 14.2.0, CMake, Ninja,
Python 3.12 with pefile 2024.8.26 + capstone 5.0.7, .NET SDK 10; original cache
restored with `python bin\ps4-fetch.py ensure`; build dir
`C:\dgps4-a19\work\build-a19-fix12a-r2` (Release, `DG_BUILD_TESTS=ON`).

| Check | Command | Observed |
|---|---|---|
| Independent exe disasm/xref | `python work\gen_exe_evidence.py` | exe sha256 `9c657b78...` matches; 4 IsFamOverkill callers listed; `0x144df273c cmp byte [rdx+0x120],0`; `0x144ded350 call 0x144df26b0`; `0x144daa3a2 mov byte [rsi+0x120],1` (`round2_independent_exe_xref.txt`) |
| a16 audit tool on original exe | `python tools\gameplay\fix12a_agent16_overkill_busted_audit.py --repo .` (+ `--json`) | **40/40 checks passed, 0 failed** |
| Build on merged tree | `cmake --build work\build-a19-fix12a-r2 -j 4` | exit 0 (76 targets after merge; incremental after A/B restore 35 targets) |
| Full ctest | `ctest --test-dir work\build-a19-fix12a-r2 -j 4` | **205/205 passed**, 20.94 s (`round2_a16_ctest_summary.txt`) |
| Scoring tests | `dg_scoring_tests.exe` | **18/18**, new `fix12a_agent16_is_fam_overkill_excludes_busted_player` OK |
| Session tests | `dg_gameplay_session_tests.exe` | **63/63**, new `fix12a_bust_both_draw_coin_excludes_overkill_for_busted_player` OK (owner pins intact) |
| Event runtime | `dg_event_runtime_tests.exe` | **96 run, 0 failed** |
| Scoring UI | `dg_scoring_ui_tests.exe` / `dg_scoring_ui_p16_agent29_tests.exe` | **11/11** / **10/10** |
| Overkill bridge / runtime engine | `dg_fix12_agent51_overkill_bridge_tests.exe` / `dg_ps4_runtime_engine_tests.exe` | PASS / PASS |
| A/B pre-fix (hardcoded 0) | rebuild 2 test bins, run both | scoring 17/18 (7 failed checks); session 62/63 (7 failed checks; `overkill_excess 10`, `base=112`, coin `112`) |
| A/B post-fix (restored) | rebuild all, run both | scoring 18/18; session 63/63 |
| Trace pins unchanged | `dg_gameplay_session_trace.exe full_round` | 598 rows, 153 ticks, hash `84d8b725fc947348`; trace blob `96c54039543a092a6e464fc3fe84ac07c2aba767` == owner `91579662` blob |
| Owner final head (pre-a16) | fresh build + ctest of `91579662` on this RDP | ctest 205/205; a53 36/36; a47 Kismet probe 22/22 (regenerated); script spec 81/81 + 7/7 exe; par03 independent 216/216; a52 42/42; condition probe 11/11 + 7/7; a56 26/26 |

Not verified here (honest limits): PS4 console/hardware capture remains
PENDING/BLOCKED on this RDP; host-only evidence. `a16`'s fix does not alter any
existing pinned trace row, so no pin refresh is required (confirmed full ctest).

## Handoff / Next steps

1. Owner a25 / integrator a20: land a16's commit `1a51af47` on the final
   integration tree (cherry-pick `1a51af47` or merge `agent-16/help-fix12a`, or
   merge this branch `agent-19/help-fix12a`), so the confirmed `BustBoth`
   overkill over-payment (`base=112` vs original `62` in the regression
   scenario) is fixed in the final DG build.
2. Re-run on the final merged tree: `fix12a_agent16_overkill_busted_audit.py`
   (expect 40/40 with original exe), `dg_scoring_tests.exe`,
   `dg_gameplay_session_tests.exe`, full ctest (expect 205/205).
3. PS4 console validation of T27 `CS_Battle_Draw` coin award remains PENDING
   (no hardware evidence in this fleet session).
