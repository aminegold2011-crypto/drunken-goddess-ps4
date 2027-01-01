# fix12-agent-15 — integrate fix03 scoring fixes + par03 audits onto owner WIP, verify original-exe parity

## Summary

Helper slice for board task `fix12` (owner agent-31). Base: `origin/agent-31/fix12`
@ `e2019bb368bbc7bafa36161aa157658d698625ba` (refetched unchanged at delivery).
Work is on `agent-15/help-fix12`; the commits below are the two/three clean merges
plus one evidence-backed audit correction, followed by this report/evidence commit
made by `bin/ps4-git.py deliver`.

Problem found on the owner tip: `e2019bb3` does not contain the fix03 scoring fixes
(`COIN_ZERO` still 0, `is_special` full-int compare, etc.) and does not contain the
par03 boundary audit script/vectors/report, which exist only on
`origin/agent-60/par03` @ `d99f2317`. So the par03 defect probes could not flip
fixed on the owner tip (agent-32's e2019bb3 run recorded 0/7 fixed).

Actions on `agent-15/help-fix12`:

- `e5045266` — merge `origin/agent-37/fix03` @ `0aafad13` (clean, no conflicts).
- `7e0064e1` — merge `origin/agent-60/par03` @ `d99f2317` (clean, no conflicts).
- `394389b6` — merge `origin/agent-32/help-fix12` @ `ebdc0a77` (clean, no conflicts;
  the a15 tree with fix03/par03 produced the same 568/`aa251774ca587d40` and
  741/`f18f77d0...` traces, so a32's refreshed pins apply directly and take ctest
  from 4 stale-pin failures to 198/198).
- Corrected the par03 boundary audit's B148 (M3) defect expectation to the
  original-exe-verified 4-event sequence (details in Findings).

Merged-tree outcome: **ctest 198/198 passed**, **p07_validate --exe OVERALL PASS
with 476/476 vectors**, **par03 boundary audit 171/171 boundary + 7/7 defect probes
fixed (0 open, verdict BOUNDARY_PASS)**, **par03 independent exe audit 216/216
PASS** on a fresh cooked-data extraction (23/23 files byte-identical to the repo
copy), **adapted 197-case original-exe differential 197/197 MATCH**, fresh r15
trace 568 entries / `aa251774ca587d40` and fresh p20 playthrough 741 records /
`f18f77d0...` byte-identical to the refreshed pins.

Host/static evidence only. **PS4 hardware and live-original capture remain
BLOCKED/PENDING**; no console PASS is claimed.

## Findings

### 1. Owner tip lacked fix03 and par03 work

`git diff a520f1f1 origin/agent-31/fix12` showed none of fix03's scoring/model/
vector changes (the full-int `is_special` and `COIN_ZERO=1` semantics), and
`tools/parity/par03_boundary_audit.py`, `tools/parity/par03_independent_exe_audit.py`,
`analysis/parity/par03_boundary_vectors.json`, `reports/tasks/par03.md` and
`reports/evidence/par03/owner/*` were only on `origin/agent-60/par03` @ `d99f2317`.
Both merges auto-merged cleanly; the only overlap between fix03 and the owner
branch was `tests/gameplay/CMakeLists.txt` (auto-merged).

Before the a32 merge, ctest on e2019bb3+fix03+par03 failed 4 tests, all stale
pins on the integrated owner WIP (not scoring regressions): expected 562/`0518e3a233655d38`
and 735/733 playthrough records vs actual 568/`aa251774ca587d40` and 741/739.
Fresh r15/p20 hashes on the merged tree are identical to e2019bb3, confirming
fix03 changes no trace output.

### 2. M3 defect expectation in the par03 boundary audit was incomplete

The B148 boundary vector (`add_battle_xp`, amount=30, state level=1, total_xp=0,
run_alcohol_consumed=0) runs through the C++ harness, whose `PlayerState` defaults
(`src/gameplay/scoring_recovered.h:182`) are `cached_alcohol_flag = 0`,
`cached_alcohol = 0`, `alcohol_max = 0`, `alcohol_max_base = 0`.

I emulated the original shipping exe `AddBattleXP` (`0x144e05570`) with the
par03 Unicorn emulator on exactly those B148 inputs (`work/a15_b148_exe.py`,
evidence `b148_exe_vs_port.json`):

- `cached_alcohol_flag=0`: exe broadcasts `0x158` effective_xp=30, `0xb0`
  one-shot flag=1, **`0xa0` cached_alcohol {0,16}**, `0x148` level {1,2};
  cached `+0x1e8`=16. The post-fix03 C++ harness emits exactly these 4 events in
  the same order (`effective_xp_changed`, `one_shot_flag_broadcast`,
  `cached_alcohol_changed [0,16]`, `level_changed`).
- `cached_alcohol_flag=1`: exe broadcasts `0x158`, `0xb0`, `0x148` (no `0xa0`);
  the port emits the matching 3 events.

The par03 report itself recorded `levelup_with_1ec0` exe sequence
`['0x158','0xb0','0xa0','0x148']` with cached `+0x1e8=16`, but the boundary
audit's M3 expected list was written as 3 events without `cached_alcohol_changed`.
So the probe stayed FAIL after fix03 even though the port matched the exe.

I corrected the B148 M3 expected events and note in
`tools/parity/par03_boundary_audit.py` (new sha256 `15722584404ade72d49e2fc061e2d4d19a145394e1e75a4b88ef3967c54c3c32`).
This does not change the pre-fix03 baseline: a32's e2019bb3 capture
(`reports/evidence/fix12/agent32/par03_boundary_actual_lf.jsonl`) has
`[effective_xp_changed, alcohol_max_changed, level_changed, one_shot_flag_broadcast]`,
which still fails the corrected expectation (wrong order, synthetic event, missing
`cached_alcohol_changed`), so baseline remains 0/7 open.

### 3. Independent original-exe anchor check

Own `pefile`+`capstone` script (no repo helper imports; output
`anchor_check.json`): exe sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
151,393,064 bytes, image base `0x140000000`; 14/14 checks PASS:

- M1 uint8 difficulty loads: `movzx` from `dl`/`r8b` at `0x144e07f17`,
  `0x144e07fc8`, `0x144e0a7c4`, `0x144e0abd0`.
- `_finite` gate: `call` at `0x144e07f57` -> rip+0x1aea9b3 = IAT slot
  `0x1468f2910` (populated); fallback 1.0f bytes `0000803f` at `0x146926338`.
- M5 `COIN_ZERO=1`: `0x144e128c6` `41 b8 01 00 00 00` (`mov r8d,1`);
  `0x144e12810` `41 b0 01` (`mov r8b,1`).
- M6 `is_special` byte compare: `0x144deceb6` `80 7e 48 00`
  (`cmp byte [rsi+0x48],0`).

### 4. Original-exe differential and scoring data

- Adapted 197-case exe differential (`reports/evidence/fix03/par03_probe43_fix03b.py`
  from fix03, with `par03_emu43.py`, Unicorn 2.1.4 + original exe): **197/197 MATCH,
  0 MISMATCH** (static 4, effective_total_xp 19, thunk 5, get_difficulty 8,
  calc_level_for_xp 26, cumulative table 6, preview 6, apply_level_row 11,
  add_battle_xp 19, coin multiplier 16, excess alcohol 6, is_fam_overkill 9,
  victory coin 18, add_coin 19, set_coin 4, deck bonus 21). Candidate model sha256
  `6cd5664296fea3a5d3b5a02ba162217d958420434b0ce9bb03c3df6607160081` and vectors
  sha256 `fca682672d049ac408e2218db10a9cef68993b454fdc0169532e336b074d9c51` match
  this tree. The 5 `return_value_mismatches` entries are the informational
  void-return RAX notes already documented by fix03 (status remains MATCH).

## Changes

- Merged `origin/agent-37/fix03` @ `0aafad13` (`e5045266`): recovered scoring
  model/tests/vectors (414 -> 476 vectors), M1/M2/M3/M5/M6 fixes, `_finite` gate.
- Merged `origin/agent-60/par03` @ `d99f2317` (`7e0064e1`): par03 boundary and
  independent exe audits, 171 boundary vectors, par03 report/evidence.
- Merged `origin/agent-32/help-fix12` @ `ebdc0a77` (`394389b6`): refreshed
  integrated pins/audits for e2019bb3 (568/`aa251774ca587d40`, 741/`f18f77d0...`).
- `tools/parity/par03_boundary_audit.py`: corrected B148 M3 expected event list
  and note (see Findings 2).
- Added `reports/evidence/fix12/agent15/`: `anchor_check.json`,
  `b148_exe_vs_port.json`, `par03_boundary_audit.json` + stdout,
  `par03_independent_exe_audit.json` + stdout, `adapted_probe_results_197.json`
  + `agent43_adapted_probe_stdout.txt`, `p07_validate_exe.txt`,
  `scoring_conformance_476_72.jsonl` + `scoring_conformance_audit.json` + stdout,
  `full_round_trace.txt`, `full_round_trace_seed12345.txt`,
  `p20_agent47_audit.json` + stdout, `p20_trace_validate.txt`,
  `p20_trace_check_golden.txt`, `p20_trace_determinism.txt`, `ctest_198_tail.txt`,
  `other_checks_summary.txt`.
- No original game binaries/media committed; no production gameplay/event code
  edited by agent-15 beyond the merged branches.

## Verification

All commands run in `C:\dgps4-a15\repo` unless noted. Build: CMake 3.31.6, Ninja
1.13.2, MinGW g++ 14.2.0, Python 3.12.10, Release (`-DDG_BUILD_TESTS=ON`), fresh
configure rc=0 and build rc=0 (660 targets).

- `ctest --test-dir build -C Release --output-on-failure -j 8`
  -> **100% tests passed, 0 tests failed out of 198** (18.32 s; log saved in
  `reports/evidence/fix12/agent15/ctest_198_tail.txt`).
  (Pre-a32-merge on e2019bb3+fix03+par03: 4 stale-pin failures: test 137
  `gameplay.session_controller`, 183 `dg_ps4_runtime_real_flow_tests`, 184
  `dg_ps4_runtime_engine_tests`, 197 `dg_playthrough_cli`.)
- Isolated original-exe anchors:
  `python work\a15_anchors.py reports\evidence\fix12\agent15\anchor_check.json`
  -> 14/14 PASS, `OVERALL: PASS`.
- B148 exe emulation: `python work\a15_b148_exe.py ...\b148_exe_vs_port.json`
  -> exe seq `['0x158','0xb0','0xa0','0x148']` vs port
  `[["effective_xp_changed",30],["one_shot_flag_broadcast",true],["cached_alcohol_changed",[0,16]],["level_changed",[1,2]]]`
  (identical); `f1ec=1` case exe `['0x158','0xb0','0x148']` vs port 3 events.
- `python -X utf8 tools\parity\par03_boundary_audit.py --harness build\bin\dg_p16_agent5_scoring_conformance.exe --out reports\evidence\fix12\agent15\par03_boundary_audit.json`
  -> `vectors=171 checks=178 boundary=171/171 pass (0 fail)
  defect_probes_fixed=7/7 open=0 verdict=BOUNDARY_PASS`; defect_by_class M1 1/1,
  M2 1/1, M3 1/1, M5 3/3, M6 1/1. Harness sha256
  `7be448ebb5add4e583486187708b768b630bbfb83ca1a7ad76938defece016be`.
  (a32's pre-fix03 e2019bb3 evidence: `defect_probes_fixed=0/7 open=7`.)
- Fresh original cooked-data extraction with `tools/gameplay/GameplayExtractor`
  (dotnet build rc=0, extract rc=0 to `work\a15_ge_out\data`):
  `packages=3651 loadFailures=0 rootUnavailable=0`, 59 data files + index.json,
  `textTables=17 tables=3 scripts=127 soundWaves=890 soundCues=5 system=11
  refs=717 unresolved=3`. All 23 JSON files under
  `work\a15_ge_out\data\data` are byte-identical (sha256) to
  `analysis/gameplay/extracted/data` (23/23 identical, 0 different/missing).
- `python -X utf8 tools\parity\par03_independent_exe_audit.py --exe <original exe> --candidate-root . --data-dir work\a15_ge_out\data\data --out reports\evidence\fix12\agent15\par03_independent_exe_audit.json`
  -> `checks=216 passed=216 failed=0 verdict=PASS` (groups: candidate_metadata
  17/17, cooked_data 93/93, defect_anchor 4/4, exe_identity 5/5,
  fresh_data_hash 24/24, instruction_anchor 32/32, rodata 31/31,
  source_of_truth 10/10).
- Adapted 197-case differential: `python -X utf8 work\a15_probe\reports\evidence\fix03\par03_probe43_fix03b.py`
  (model/vectors junctioned to this tree) -> `SUMMARY {'MATCH': 197} total 197`,
  `--- non-MATCH ---` empty.
- `python -X utf8 tools\gameplay\p07_validate.py --exe <original exe>`
  -> `data hashes 5/5 PASS`, `vectors 476/476 PASS units=30`, `dossier 30/30
  resolved=18 partial=12 blocked=0 referenced_vectors=476 PASS`, `constants
  111/111 PASS`, `exe ... fingerprints 88/88 + data_checks 14/14 PASS`,
  `OVERALL PASS` (exit 0).
- Scoring conformance: `build\bin\dg_p16_agent5_scoring_conformance.exe --vectors
  analysis\gameplay\scoring_vectors.json --extra-vectors
  analysis\gameplay\p16_agent5_extra_vectors.json` -> 548 records;
  `python -X utf8 tools\gameplay\p16_agent5_scoring_conformance.py --vectors ...
  --extra-vectors ... --input-jsonl reports\evidence\fix12\agent15\scoring_conformance_476_72.jsonl`
  -> `compare:p07_476 total=476 passed=476 failed=0` and
  `compare:extra total=72 passed=72 failed=0`, `[result] PASS`.
- r15 full round: `build\bin\dg_gameplay_session_trace.exe full_round` -> 568
  entries, 572 lines, 34,063 bytes LF, sha256
  `bace472a66569c3b1b3662a0fc5ea8dd162f59318a7c0d602283fe802e3bb1c2`, hash
  `aa251774ca587d40`; byte-identical to `analysis/gameplay/r15_full_round_trace.txt`.
  `--seed 12345` -> 568 entries, 34,063 bytes, sha256
  `7cf876aa0ff883c40657a16b0c6ca859a58e09cd09106f5fb2aa00d0b6dc5a44`, hash
  `11582cb9482299e1`.
- p20 full playthrough (2 independent runs to fresh output dirs):
  both `741 records / 739 body / 100,664 bytes / sha256
  f18f77d04d9d9ecee2461e5a4e9b9ba56ea7545c2e431a9a01bef242fac13926`, summary
  2,382 bytes sha256 `a288ea21236c93526d7535b8b2c3d2b34d579ef2bc7449f2d7b7024ec560fded`;
  run1 == run2 == committed `analysis/parity/p20_full_playthrough.trace.jsonl`.
  `p20_trace_tool.py validate` PASS; `check-golden --golden
  analysis\parity\p20_trace_golden.json` PASS; `determinism --trace run1 --trace
  run2` PASS identical=true.
- `python -X utf8 tools\parity\p20_agent47_scoring_flow_audit.py --trace <fresh trace>`
  -> `checks passed: 79/79`, `RESULT: PASS (p86 scoring/result transitions conform)`.
- Python suites: `python -X utf8 -m unittest discover -s tests/parity -p "test_p20*.py"`
  -> 150 tests, OK (skipped=1); `python -X utf8 -m unittest discover -s
  tests/gameplay -p "test_*.py"` -> 543 tests, OK (skipped=2);
  `python -X utf8 -m unittest tests.gameplay.test_p16_agent52_generated_data_literals`
  -> 20 tests, OK.

## Handoff / Next steps

- Owner agent-31: merge `agent-15/help-fix12` (or apply the two/three clean
  merges `0aafad13` + `d99f2317` + `ebdc0a77` and the
  `tools/parity/par03_boundary_audit.py` M3 expectation correction). Without the
  correction the par03 boundary audit reports M3 open even though the port
  matches the original exe on B148; the fix03 + par03 merges are required for the
  boundary defect probes to flip from 0/7 to 7/7.
- Still pending on the owner branch (not part of this helper slice, not verified
  here): owner F1/F2/F5/F7 work, a33 `30310232` (StoryScriptRunner OnAborted),
  a22 `bfffe9f8` (F6 retry policy + current_game_level), a51 `62699dbe` (W1
  FamOverkill condition_state bridge, 1089 -> 1096 script commands). After those
  land, regenerate r15/p20 traces/pins and rerun ctest, p07_validate --exe, and
  both par03 audits.
- Console/PS4 hardware and live-original runtime capture remain BLOCKED on this
  RDP (no original runtime session executed; original exe only read statically and
  emulated in Unicorn). Re-run the same audit commands against the PS4 candidate
  when hardware/capture is available.

---

# ROUND 2 - independent original-Kismet reproduction of T26/F2 award paths + candidate review

## Summary

Round 2 is an independent, deterministic reproduction of the T26/F2 award-path
evidence on top of round 1 (`agent-15/help-fix12` @ `68d3eaf5`), plus a review of
the current fix12 candidate branches. It adds a stdlib tool, its test suite, a
fresh `state_probe` dump of the two original cooked assets, a fresh 3,672-package
ref scan, the assembled evidence JSON/Markdown, and a ctest summary.

Round-2 conclusion (static, original assets + original shipping exe):

- The **only statically wired award path** is
  `K2_ActivateAbility@6087 -> Bust@6168/entry6909 -> MarkFamWon@4349 ->
  SwitchValue@4546 -> RunScriptAsync` where **True -> `CS_EVENT_010_00`@4410**
  (first win) and **False -> `CS_Battle_Win`@4429** (repeat win), then decoded
  root command `BP_ChobiCommand_AddCoinBattleWin_C` ->
  `Delay@346(0.5s, SkipOffset 26)` latent resume -> `CalcVictoryCoinReward@56` ->
  `AddCoin@136` -> `FinishExecute@15`.
- The `PopCoin`/`AddCoin@1646` path in `GA_MainGameState_BustBartender` is
  **statically orphaned**: its only caller chain needs `EventReceived_344672`
  bound to a `Bacchus.Event.SkillItem.Selected` wait created inside
  `Start Select Reward Item@7302` / `Wait Item Select@8344`, both of which have
  zero references in the asset, zero mentions in 3,672 scanned packages, and
  zero strings in the original exe.
- `RunScriptAsync` callbacks `OnStarted/OnCompleted/OnAborted/OnFailed` are
  `EX_LetObj + EX_PopExecutionFlow` no-ops; `WB_CoinFlip` is created at `@4963`
  immediately after `Activate@4926`, independent of script completion. There is
  no `Delay(3.0)` / `Out Coin UI` / `Turn.End` / `ChoiseSkillItem` code in those
  callbacks.
- Candidate `agent-20/help-fix12` @ `f973d763` has the correct F1/F2 polarity
  and a single-award helper, but its post-script continuation models the
  statically orphaned `PopCoin` tail (`Delay=3.0`, `Out Coin UI ->
  OnPressedAccept`, `Turn.End` K[28]@875, transition to `ChoiseSkillItem` T26)
  and routes `OnCompleted`/`OnAborted`/`OnFailed` to the same continuation.
- Runtime execution of either path remains **UNRESOLVED_STATIC_BLOCKED_RUNTIME**
  (`B_RUNTIME_CAPTURE`): no live original runtime capture or PS4 console run was
  possible here; static evidence is not a runtime PASS.

## Findings

### 1. Fresh original-asset probe and ref scan (independent inputs)

- Probe: `reports/evidence/fix12/agent15/state_probe_t26_award_paths.json`
  (253,265 B, sha256 `d61d3ba252085f37d2e95c53051c7c10e744280d72d75e002aad8613bd2255c6`),
  schema `dgps4.state_probe/1`, tool `state_probe` (cue4parse `1.2.2.202612`),
  engine `GAME_UE5_8`, mappings `usmap_sha256
  d43af4f51953947968efc9240a9eb132e35e58495910d6eb671f879fc08ad0de`, requested 2 /
  loaded 2 / failed 0: `GA_MainGameState_BustBartender.uasset` and
  `BP_ChobiCommand_AddCoinBattleWin.uasset`.
- Scan: `reports/evidence/fix12/agent15/scan_refs_t26_award_paths.json`
  (7,259 B, sha256 `edb440b2cf41c97e2e94da0fb8a57e5d91d9ab4b5bb39a394814d7f29928d0b2`),
  schema `dgps4.scan_refs/1`, 3,672 packages scanned, 0 failed, 19 matching
  packages, errors `[]`.

### 2. BustBartender award inventory and reachability

- `ExecuteUbergraph_GA_MainGameState_BustBartender`: 334 statements (declared
  334), PCs 0..8575; prologue at PC 0 `PushExecutionFlow PushingAddress=8573`,
  so the base return PC is 8573. 26 entry stubs plus 2 direct-body functions
  (`Add SpecialItems`, `AddRewardByRandom`).
- Only method award sites in the whole asset:
  `BCS_MainGameSubsystem:CalcVictoryCoinReward` @ `1596` and
  `BCS_PlayerProgressSubsystem:AddCoin` @ `1646`; both are in the PopCoin latent
  resume body (1536..1687).
- CFG reachability over `(pc, execution-flow stack)` states:
  - with latent `SkipOffset` edges + same-asset local virtual call edges:
    only `EventReceived_344672E54150CD98197E418DAF8970EC` and `PopCoin` reach
    `@1596/@1646`;
  - without latent edges: **none**;
  - `K2_ActivateAbility`, `Bust`, `Result`, `OnPressed_Event`,
    `Start Select Reward Item`, `Wait Item Select` never reach `@1596/@1646`
    (sync or latent).
- PopCoin entry `8364`: `@8364 SetArray FoundWidgets=[]` -> `@8375
  GetAllWidgetsOfClass WB_MainGame_C` -> `@8427 Array_Get(0)` -> `@8482 local
  virtual Pop Coin UI` -> `@8518 Delay(0.5, SkipOffset 1536, uid -211763396,
  ExecuteUbergraph_GA_MainGameState_BustBartender)` -> `@8572 Pop` -> `@8573
  Return`. Latent resume `@1536`: `@1536 GetGameInstanceSubsystem` (see
  PopCoin latent body) -> `@1596 CalcVictoryCoinReward` -> `@1646 AddCoin` ->
  `@1687 Delay(3.0, SkipOffset 1367, uid 1972044853)` -> latent `@1367` ->
  `@1485 Out Coin UI` -> `@1521 OnPressedAccept` -> `@1535 Pop`.
- PopCoin call sites in asset: only `@5828` (`EX_LocalVirtualFunction
  VirtualFunctionName=PopCoin`), inside `EventReceived_344672` (witness:
  5625, 5652, 5697, 5726, 5736, 5755, 5828).
- `EventReceived_344672` has one delegate bind: `@7422` (`EX_BindDelegate`,
  property on `Bacchus.Event` multicast), paired with
  `WaitGameplayEvent@7332` tag `Bacchus.Event.SkillItem.Selected`
  (`CallFunc_WaitGameplayEvent_ReturnValue_2`) and `ReadyForActivation@7486`.
  Reachability to `@7332`/`@7422` comes **only** from `Start Select Reward
  Item@7302` and `Wait Item Select@8344`. Both names have zero virtual calls,
  zero local-final calls, zero delegate binds, and zero raw-text occurrences in
  the asset; `scan_refs` finds them only in
  `Bacchus/Gameplay/MainGame/State/GA_MainGameState_BustBartender.uasset`; the
  original exe has 0 ASCII / 0 UTF-16 occurrences of `Start Select Reward Item`,
  `PopCoin`, `Pop Coin UI`, `Out Coin UI`, `Wait Item Select`.
  `Bacchus.Event.SkillItem.Selected` also appears in `BP_SkillCard`,
  `BP_SkillItem`, `GA_MainGameState_ChoiseSkillItem` and BustBartender; those
  packages do not create/reference the BustBartender wait task instances
  (zero refs to the function names above).

### 3. MarkFamWon / SwitchValue polarity and RunScriptAsync callbacks

- `K2_ActivateAbility@6087`: `@6117 EX_JumpIfNot bIsRecoverCoinFlip
  CodeOffset=6168` -> true path `@6153 Start CoinFlip` / `@6167 Pop`; false
  path `@6168 Bust` (entry 6909 -> jump 6183 -> 4319).
- Bust outcome: `@4319 GetGameInstanceSubsystem BCS_PlayerProgressSubsystem`
  (`CallFunc_GetGameInstanceSubsystem_ReturnValue_1`) -> `@4349
  BCS_PlayerProgressSubsystem:MarkFamWon` (result
  `CallFunc_MarkFamWon_ReturnValue`) -> `@4391 EX_LetBool
  Temp_bool_Variable = CallFunc_MarkFamWon_ReturnValue`. Script object constants:
  `@4410` `CS_EVENT_010_00` (`/Game/Bacchus/EventScript/Event/EVENT_010/CS_EVENT_010_00`),
  `@4429` `CS_Battle_Win` (`/Game/Bacchus/EventScript/Battle/CS_Battle_Win`).
- `@4546 RunScriptAsync` (`CBS_AsyncAction_RunScript:RunScriptAsync`) with
  `SwitchValue IndexTerm=Temp_bool_Variable`: case `EX_True()` ->
  `Temp_object_Variable_1` (`CS_EVENT_010_00`, next offset 4610); case
  `EX_False()` -> `Temp_object_Variable_2` (`CS_Battle_Win`, next offset 4596).
  This matches the fix12 F2 polarity: first win (MarkFamWon returns true) ->
  `CS_EVENT_010_00`; repeat win (returns false) -> `CS_Battle_Win`.
- After `RunScriptAsync`: `@4631 IsValid` -> `@4660 PopIfNot`; binds
  `OnStarted@4670`, `OnCompleted@4734`, `OnAborted@4798`, `OnFailed@4862`;
  `@4926 Activate`; `@4962 Pop`; `@4963 Create WB_CoinFlip_C`; `@5016` store
  `WB CoinFlip`; `@5035 AddToViewport(0)`.
- Callback entry regions: OnFailed `4239->4258`, OnAborted `4259->4278`,
  OnCompleted `4279->4298`, OnStarted `4299->4318`; every one is exactly
  `[EX_LetObj, EX_PopExecutionFlow]` with no calls or coin tokens. No
  `Delay(3.0)`, `Out Coin UI`, `Turn.End`, `ChoiseSkillItem`, `AddCoin`, or
  `PopCoin` statement exists in them. `K2_ActivateAbility` reachability never
  includes `@1596/@1646`.

### 4. Original `BP_ChobiCommand_AddCoinBattleWin` Kismet

- 18 statements (declared 18), prologue return PC 401, entry `Execute@182`.
- Sync path: `[182, 192, 203, 255, 310, 346, 400, 401]`:
  - `@182` call parent `CBS_Command:Execute`;
  - `@192` `SetArray FoundWidgets=[]`;
  - `@203` `UMG.WidgetBlueprintLibrary:GetAllWidgetsOfClass` with
    `WB_MainGame_C`;
  - `@255` `Engine.KismetArrayLibrary:Array_Get` with **no**
    `Array_IsNotEmpty` / `Array_IsValidIndex` guard;
  - `@310` `EX_LocalVirtualFunction VirtualFunctionName=Pop Coin UI` ->
    `PopCoinUI`;
  - `@346` `KismetSystemLibrary:Delay` callmath, `EX_FloatConst(Value=0.5)`,
    `LatentActionInfo` properties `EX_SkipOffsetConst(Value=26)`,
    `EX_IntConst(Value=1224517412)`, `EX_NameConst(Value=ExecuteUbergraph_BP_ChobiCommand_AddCoinBattleWin)`,
    `EX_Self()`;
  - `@400` `PopExecutionFlow`; `@401` `Return`.
- Latent-only PCs `[26, 56, 106, 136, 177, 15, 25]`: `@26 GetWorldSubsystem
  BCS_MainGameSubsystem` -> `@56 CalcVictoryCoinReward` -> `@106
  GetGameInstanceSubsystem BCS_PlayerProgressSubsystem` -> `@136 AddCoin` ->
  `@177 Jump CodeOffset=15` -> `@15 CBS_Command:FinishExecute` -> `@25
  PopExecutionFlow` -> `@401`.
  Award sites `[56]`/`[136]` are unreachable without the latent edge.
- Call tokens in order (excluding subsystem getters): `["Execute",
  "GetAllWidgetsOfClass", "Array_Get", "Pop Coin UI", "Delay",
  "CalcVictoryCoinReward", "AddCoin", "FinishExecute"]`.

### 5. Decoded event-script inventory (`analysis/gameplay/event_scripts_decoded.json`)

- Schema `dgps4.event_script_decoded/1`, 126 assets, 6,547 exports, errors `[]`;
  3,057 root-command refs checked, 0 unresolved.
- `BP_ChobiCommand_AddCoinBattleWin_C` appears **4 times**, all direct root
  `Commands` children (0 nested refs):

| Script | Root pos | Root cmds | Fingerprint | Preceding If | Skipped by root jump | Root reachable |
|---|---|---|---|---|---|---|
| CS_Battle_Draw | 26 | 48 | 13834586750715580883 | - | - | true |
| CS_Battle_Win | 26 | 103 | 15521337690423348558 | @25 FamOverkill -> TiltBoard + ShowOverkillBonus | - | true |
| CS_EVENT_010_00 | 8 | 57 | 9881880876859785340 | @7 FamOverkill -> TiltBoard + ShowOverkillBonus | - | true |
| CS_EVENT_110_00 | 40 | 79 | 12380971892116244736 | - | @22 -> 48 | false |

- The `FamOverkill` If in `CS_Battle_Win@25` / `CS_EVENT_010_00@7` wraps only
  `TiltBoard` + `ShowOverkillBonus`; the AddCoinBattleWin command follows the
  If at root and is unconditional.
- `CS_EVENT_110_00@40` is skipped at root by `Jump@22` targeting 48 (labels
  `Label_2@24 オーバーキルの嘔吐`, `Label_3@48`); it is not reachable from root
  position 0.
- `BP_ChobiCommand_HideCoinUI_C` appears 6 times, all root-direct:
  `CS_Battle_Draw@30`, `CS_Battle_Win@53`, `CS_EVENT_010_00@20` and `@41`,
  `CS_Search_GetKey_Gold@10`, `CS_Search_GetKey_Silver@10`.

### 6. Port conformance (`src/story/src/recovered_core_handlers.cpp`, `vm.cpp`, headers)

- `make_add_coin_battle_win()` matches the original asset on all 19 scalar
  fields (class, package, entry offset 182, expr count 18, Execute/FinishExecute
  calls, guard flags, widget class/action, delay 0.5 / linkage 26 / uid
  1224517412 / execution function, subsystems, reward/AddCoin method names),
  15/15 steps in exact PC order with matching latent flags and keywords, and the
  8-token `call_sequence`.
- `execute_add_coin()` is events-only: sets `result.reward =
  context.victory_coin_reward`, `result.coin_balance_delta = result.reward`,
  `result.add_coin_invoked = true`, pushes `BpEventKind` events; it performs no
  `Progress::add_coin` call. `vm.cpp` uses a single default-constructed
  `const recovered::BpExecutionContext context;` (header defaults
  `main_game_widget_count = 0`, `victory_coin_reward = 0`), with 0 context field
  assignments and 0 `add_coin(` call sites in 10 scanned files under
  `src/story/src` + include. So the BP VM command path currently emits
  events/telemetry only and awards nothing by itself.

### 7. Original exe byte/string verification

- `PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` size 151,393,064 B, sha256
  `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`.
- PE32+, image base `0x140000000`; `MarkFamWon` impl VA `0x144e0d530` ->
  RVA `0x4e0d530` -> `.text` (vaddr `0x1000`, rawptr `0x600`) -> file offset
  81,840,944; first 32 bytes
  `48895c2410574883ec20488b99d8030000488bf94885db0f858500000033c9e8` and
  byte patterns `80bbb801000000`, `32c0`, `c683b801000001`, `b001` all present.
  Cross-reference a17's separate `work\a17_exe_markfamwon.json` proof: getter
  `0x144d041f0`, thunk `0x144d248f0`, impl `0x144e0d530`; reads save `+0x1b8`
  (`bHasWonAgainstFam`), if 0 sets 1 and fires event returning true, if already 1
  returns false. That is the executable basis for the SwitchValue polarity.
- Strings (ASCII/UTF-16LE counts): `Start Select Reward Item` 0/0, `PopCoin`
  0/0, `Pop Coin UI` 0/0, `Out Coin UI` 0/0, `Wait Item Select` 0/0,
  `CalcVictoryCoinReward` 1/0, `bIsRecoverCoinFlip` 1/0, `bIsSpecial` 1/0,
  `MarkFamWon` 1/0.

### 8. Candidate review (helpers round 2)

- `agent-20/help-fix12` @ `f973d763` (snapshot
  `work\a20_r2_session.cpp`, sha256
  `672a626f9cfdd5993d7dcab10d1cde8fc9a2375c2bac4279358c3921c333feee`, identical
  to `git show f973d763:src/gameplay/main_game_session.cpp`; built on a50
  `e3669f6b` + a30 + HideCoinUI OutCoinUI work):
  - Correct: `award_victory_coin` at line 2015 has the single
    `ctx.progress->add_coin(reward.coins)` at line 2024 (only when `reward.coins
    != 0`), called only when `plan.runs_add_coin_battle_win` at line 2069/2072;
    negative charge line 961 is distinct; polarity line 2199/2205 uses
    `mark_fam_won_result ? "CS_EVENT_010_00" : "CS_Battle_Win"`.
  - Deviations: the post-script continuation lines 2224-2242 records the
    statically orphaned PopCoin tail (`wait_delay Delay=3.000000
    SkipOffset=1367`, `coin_ui WB_MainGame Out Coin UI -> OnPressedAccept`,
    `Turn.End` K[28]@875, transition to `ChoiseSkillItem` T26) and routes
    `OnCompleted`/`OnAborted`/`OnFailed` to the same continuation; original
    callbacks are no-op pops and `WB_CoinFlip` creation at `@4963` happens right
    after `Activate@4926`, not after script completion. The helper also calls
    `award_victory_coin` synchronously from script completion instead of
    modeling the AddCoinBattleWin `Delay@346(0.5)` latent resume; whether a
    host-side immediate award is acceptable should be an explicit owner
    decision, not an inferred original behavior.
- `agent-50/help-fix12` @ `e3669f6b`: underlying F2 polarity fix; a20 includes
  it. `agent-10` @ `6b2d48c2`: F2 polarity fixed, but not the single-award
  helper. `agent-2/help-fix12` @ `cebc9b0f` and `agent-43/help-fix12` @
  `1406a37c`: old both-scripts/direct-`add_coin` session code (a43 merged a15
  round 1 + a2 `cebc9b0f`); they do not satisfy F1/F2 and should not be
  integrated as F1/F2-complete. `agent-5` @ `315af0b5` is B_BP_BYTECODE
  presentation wiring on `e3669f6b`.
- Current `agent-15/help-fix12` tree still has the owner WIP session code at
  `src/gameplay/main_game_session.cpp`: line 1988 `run_script("CS_EVENT_010_00",
  true)`, line 1989 `run_script("CS_Battle_Win", false)`, line 2011 direct
  `add_coin(reward.coins)`, line 948 `add_coin(-charged)`. The tool classifies
  it as `old_owner_both_scripts` (not edited by this helper; owner scope).

## Changes

- Added `tools/parity/fix12_agent15_t26_award_paths.py` - deterministic stdlib
  audit tool: parses the fresh probe's ubergraphs, extracts entry stubs,
  reconstructs CFG with execution-flow stack/Jump/latent/local-call edges,
  computes entry reachability and witnesses, parses SwitchValue and delegate
  binds and callback regions, analyzes decoded event scripts and root
  reachability, parses/checks `make_add_coin_battle_win()` and
  `execute_add_coin()` against the original, scans `src/story/src`, checks the
  original exe bytes/strings, and emits JSON+Markdown evidence with a canonical
  digest.
- Added `reports/evidence/fix12/agent15/state_probe_t26_award_paths.json` (fresh
  probe of the two original assets) and
  `reports/evidence/fix12/agent15/scan_refs_t26_award_paths.json` (fresh ref
  scan, 3,672 packages).
- Added generated `reports/evidence/fix12/agent15/t26_award_paths.json` (65,922
  B) and `reports/evidence/fix12/agent15/t26_award_paths.md` (11,122 B), plus
  `reports/evidence/fix12/agent15/ctest_round2.txt`.
- Added `tests/parity/test_fix12_agent15_t26_award_paths.py` - 20 stdlib
  unittest tests: committed evidence pins/digest/verdicts, original Kismet pins,
  port/VM conformance, decoded scripts, scan/exe pins, Markdown consistency,
  session-source classifier fixtures (old owner / fixed helper / reversed
  ternary) and the a20 snapshot, deterministic offline/full regeneration,
  end-to-end mutations (SwitchValue case swap, remove `SkipOffsetConst(26)`,
  add extra `AddCoin` site, corrupt port step PC, inject `ctx.progress->add_coin`
  into `execute_add_coin`, wrong widget class, nest decoded award ref inside an
  If, delete decoded occurrence, retarget `CS_EVENT_110_00` jump, missing exe ->
  SKIP).
- No C++/gameplay source files were modified in round 2. Report updated with
  this round-2 section only.

## Verification

- Tool (from repo root, full run with original exe):
  `python -X utf8 tools\parity\fix12_agent15_t26_award_paths.py`
  -> `t26_award_paths: PASS verdicts=12/13 failed=[] port_mismatches=0
  decoded_award=4 exe=verified
  evidence_digest=acb2006190eff7c98bfea035fdbefe2d43b17608fbbb0d475627c767cf7e264e`.
  The 13 verdicts are 12 PASS + `runtime_executed_path:
  UNRESOLVED_STATIC_BLOCKED_RUNTIME` (no FAIL, hence `checks_pass=True`).
- Tool (offline, no exe): `python -X utf8
  tools\parity\fix12_agent15_t26_award_paths.py --skip-exe`
  -> `PASS verdicts=11/13 failed=[] ... exe=skipped
  evidence_digest=a52d16c9976b836694211c7c599198f3a336ebb95a4ba10966b6a6cdc42d3087`;
  exe verdict is `SKIP`, not a silent PASS.
- Tests: `python -X utf8 tests\parity\test_fix12_agent15_t26_award_paths.py -v`
  -> `Ran 20 tests in 6.583s`, `OK` (all mutation tests produce the expected
  failures / return code 1; deterministic offline and full runs are byte-equal
  and the full-run digest matches the committed evidence when the session source
  is unchanged).
- CTest on the round-1 merged tree (`work/build15`, host Release Ninja):
  `ctest --test-dir C:\dgps4-a15\work\build15 --output-on-failure -j 8`
  -> `100% tests passed, 0 tests failed out of 198`, total 28.70 s (see
  `reports/evidence/fix12/agent15/ctest_round2.txt`).
- Independent a20 snapshot classification: `analyze_session_source` on
  `work\a20_r2_session.cpp` -> `fixed_polarity_single_award_helper`,
  `award_helper_add_coin_sites=[{"line": 2024, "arg": "reward.coins"}]`,
  `negative_charge_sites=[{"line": 961, "arg": "-charged"}]`.
- No live original runtime capture and no PS4 console execution were performed:
  `runtime_executed_path` stays `UNRESOLVED_STATIC_BLOCKED_RUNTIME`
  (`B_RUNTIME_CAPTURE`).

## Handoff / Next steps

- Owner agent-31: integrate round-2 tool/tests/evidence (branch
  `agent-15/help-fix12`; round-2 changes are additive on top of `68d3eaf5`) and
  consider using `tools\parity\fix12_agent15_t26_award_paths.py` as the
  reproducible T26/F2 award-path gate.
- For the F2 implementation, keep polarity `True -> CS_EVENT_010_00`,
  `False -> CS_Battle_Win` and a single award per executed AddCoinBattleWin
  command (a20 f973d763 already does the single-award helper part), but do not
  treat the PopCoin `Delay(3.0)`/`Out Coin UI`/`Turn.End`/`ChoiseSkillItem`
  continuation as original BustBartender behavior without runtime evidence:
  original callbacks are no-op pops, `WB_CoinFlip@4963` is created immediately
  after `Activate@4926`, and the PopCoin tail is statically orphaned.
  `OnAborted` should be routed separately from completed (original `OnAborted`
  is a no-op pop), and the synchronous host award vs latent `Delay@346(0.5)`
  timing should be an explicit, documented host-modeling decision.
- After the owner continuation changes, regenerate the affected p20/r15
  traces/goldens/pins and rerun ctest + parity audits on the final owner tree.
- Runtime capture remains BLOCKED (`B_RUNTIME_CAPTURE`): confirm on a live
  original build / PS4 candidate which path actually executes at runtime before
  marking F2 runtime-verified; the static evidence here is complete and
  reproducible but explicitly not a runtime PASS.

# Round 3 — Independent verification of final owner tree `e4803e4d` (source commit `168120a5`)

## Summary

Independent helper re-verification (agent-15, round 3) of the rewritten FINAL
owner integration tree: `origin/agent-20/fix12` @ `e4803e4d` (source commit
`168120a5`, report `reports/tasks/fix12.md`). The tree was merged onto
`agent-15/help-fix12` in merge commit `6b0c3ef7`; `git diff --name-status
origin/agent-20/fix12 HEAD` contains **only 36 A (added) a15-only
evidence/tool/report files and zero M/D**, so every owner source, test, tool,
doc, report and evidence file in the verified tree is byte-identical to
`e4803e4d` (`src` subtree `c60d6bae168dfae13f8d5666db5a04b0f552ae7c`).

Fresh MinGW Release rebuild in `C:\dgps4-a15\work\build-a15-r3`
(`ninja: no work to do` on re-run) and the full host verification matrix were
re-run from scratch on this tree against the original shipping exe
(`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
151,393,064 B, image base `0x140000000`).

**Verdict: host verification PASS; all defects this helper (and peers) found on
the earlier `af2ddd78` tree are fixed and independently re-verified on
`e4803e4d`.** One reproducible repository-level gate defect remains OPEN,
carried over from before fix12 and also reported by agent-8 (`FIX12-A8-R3-01`):
`python tools\assets\compile_story.py --check` exits 1 on a fresh checkout
because the committed schema JSON is stored LF while the bundle/constants
expect its CRLF bytes (EOL-only mismatch; the CRLF form reproduces the committed
bundle byte-for-byte and passes `--check`). Details in the Finding below.
Blocked residuals (`B_RUNTIME_CAPTURE`, `B_BP_BYTECODE`, `B_RETRY_OPTION_BYTES`,
PS4 hardware 0/12) remain truthfully blocked; no live original/console capture
was performed by me.

## Findings

### Previously open defects confirmed fixed on `e4803e4d`

1. **IsFamOverkill player-busted (`+0x120`) gate** — `src/gameplay/scoring.cpp`
   now writes `status_obj["byte_0x120"] = player_busted ? 1.0 : 0.0` in both
   `evaluate_overkill` and `evaluate_victory_coin_reward`;
   `main_game_session.cpp` computes `player_busted` and sets
   `ctx.last_player_busted` (line 2225/2227) before `evaluate_overkill` (2248,
   passing `player_busted`), and forwards it to victory-coin evaluation (2573)
   and the overkill bridge (4011); `event_router`/`condition_providers`,
   `scoring_ui` and `runtime_engine` thread the value. My own independent
   Capstone probe of the original exe (`independent_exe_overkill_probe.json`)
   confirms: `IsFamOverkill` @ `0x144df26b0` calls `GetExcessAlcohol`
   `0x144daa4d0` at `0x144df26f5`, reads rule `[rcx+0x2d0]->+0xec` clamped to
   min 1 (default 10), dereferences player `[rdi+0xb0]->[+0x340]`,
   `0x144df273c: cmp byte ptr [rdx + 0x120], 0` / `0x144df2745: mov dl, 1`,
   then `0x144df275f cmp esi, eax` / `0x144df2761 jl false` /
   `0x144df2763 test dl, dl` / `0x144df2765 jne false` / `0x144df2767 mov al, 1`;
   `CalcVictoryCoinReward` @ `0x144ded2b0` calls it at `0x144ded350`, `test al,
   al; je 0x144ded3a1` skips the overkill term when false. a16 audit 40/40 (was
   26/40 on `af2ddd78`), a57 exe audit 8/8 includes
   `is_fam_overkill_player_status_byte_0x120_must_be_zero`, event_router and
   session regression tests pass (ctest 206/206).
2. **a28 stale abort-callback audit** — now 45/45 (was 44/45) on the final
   tree: `GameOverState` uses the 6-arg `on_done`/`on_done`/`on_done` shared
   `@508` form; `BustBartender`/`BustBoth` explicit `ScriptDone{}` on abort.
3. **a49 retry branch progress reset gating** — `main_game_session.cpp`
   `apply_retry_save_state` + `handle_wb_gameover_navigation`: progress rebuild
   only on no-retry-state default, `ClearedToNewGame`, or rebuilt `Challenge`
   (which calls `mark_fam_won()` after reset per `0x144e0ea8a`); Blocked /
   PendingToken1b0 / ConsumedContinue / RestoredLastBattle preserve baseline.
   a49 audit 72/72 PASS with original exe; new session tests pass (71/71).
4. **a2 per-launch endings counter** — `runtime_engine.cpp` lines 853-868 take
   a per-launch delta of `RuntimeSaveService::new_endings_recorded()`;
   `dg_ps4_runtime_engine_tests.exe` prints `second launch
   gameplay_endings_recorded=0` / `third launch gameplay_endings_recorded=0`
   and PASS.
5. **a14 persist-failure truthfulness + int32 ending tokens** —
   `launch_gameplay` checks `search_runtime->persist()`, sets
   `gameplay_progress_written_back` only on success and fails with
   `last_error` on failure (runtime_engine.cpp 964-973); `search_runtime.cpp`
   has `parse_int32_token` full-int32 ending token contract + dedupe. a52 42/42,
   a9 bridge audit 26/26, session/parity suites pass.
6. **a37 growth-widget command consumer** — new
   `src/gameplay/growth_widget_state.h`, event_runtime/runtime_engine projection
   (`RuntimeEngineStatus.gameplay_growth_widget_*`, runtime_engine.cpp 898-912),
   `test_fix12_agent37_growth_widget.cpp` (`gameplay.fix12_agent37_growth_widget`
   in ctest 206/206). It never writes `ctx.growth_is_level_up_only`. a37 audit
   60/60 with `--harness` (owner report counted 59/59 without the harness check).
7. **fix12b corrected report + duplicate guard** — `check_duplicate_dg_tests.py`
   present and PASS: `files_scanned=144 total_tests=466 distinct_names=466
   duplicates=0`.
8. **Pin registry / lifecycle probe / docs counts** — pin audit 54 checked, 0
   stale/missing; lifecycle probe 61/61; `docs/parity_playthrough.md` now
   770 records / 768 body / 596 event; committed r15/p20/ref-flow pins unchanged
   since `af2ddd78` and byte-identical to fresh runs.

### CONFIRMED OPEN defect on `e4803e4d` — `FIX12-A15-R3-01` (`compile_story.py --check`)

Reproduced independently on the final tree (same as agent-8's
`FIX12-A8-R3-01`; not fixed by any post-`af2ddd78` commit):

- `python -X utf8 tools\assets\compile_story.py --check` -> **exit 1**:
  - `story_bundle.json`: expected `1292aaaacbbabaf3e603d487d46e1733ceef5126f79f1679a396d8a8879f8257`,
    got `07185bc0632f4bceee3849624b2385bfb8a5233f96ec7f51a8c7437f9c444e70`
    (same 3,475,630 B size).
  - `story_index.json`: expected `b90cff5c3375bf5ba866f3840e73c236c0176d93fbc6d0fade897971c6e59d4a`,
    got `b587603b503f92cd66dabf75470ac3494784f61a11828e56a2deffaf665be7f8`
    (same 262,850 B size).
- Cause is EOL-only metadata: committed
  `analysis/gameplay/event_command_schema.json` is LF (`git ls-files --eol`:
  `i/lf w/lf attr/text eol=lf`), 689,679 B, sha256
  `d53eb1efd5288e851e36fd23f90c570bae8dbea51630879dee8689a80b257ed2`; converting
  the same content to CRLF gives 719,355 B, sha256
  `553d6405eecd18e046774656d1680e8a3a84c010d318a034d9f13e8ebfdab7ad`, which is
  exactly what `src/story/src/bundle.cpp:37-38` (`kCommandSchemaSha256`) and
  the committed bundle metadata expect.
- `python -X utf8 tools\assets\compile_story.py --check --schema <CRLF copy>`
  -> **exit 0**: `[compile_story] check OK: 126 scripts, bundle sha256=07185bc0632f4bceee3849624b2385bfb8a5233f96ec7f51a8c7437f9c444e70`
  (matches the committed bundle file).
- Pre-existing: the schema blob and `tools/assets/compile_story.py` /
  `src/story/src/bundle.cpp` / `story_bundle.json` are unchanged between
  `af2ddd78` and `e4803e4d`, and `origin/main` carries the same LF schema
  (`d53eb1ef...`). No test or tool in `tests/` / `tools/` invokes
  `compile_story.py`, so ctest/parity suites do not catch it.
- Impact: runtime artifacts are self-consistent (runtime loads the committed
  bundle, all traces/tests pass), but the documented reproducibility check
  fails on a fresh checkout. Remediation: cherry-pick agent-8's
  `4dbe1b6f` (or equivalent: store schema with CRLF bytes /
  `-text` attribute, or regenerate bundle/constants from an LF schema), then
  add a gate invoking `compile_story.py --check`.
- Evidence: `reports/evidence/fix12/agent15/r3/compile_story_check_lf.txt`,
  `compile_story_check_crlf.txt`.

### T26/F2 award-path audit (round-2 tool re-run on final tree)

`tools\parity\fix12_agent15_t26_award_paths.py --exe <orig>` on `e4803e4d` ->
exit 0: `PASS verdicts=12/13 failed=[] port_mismatches=0 decoded_award=4
exe=verified evidence_digest=3750844dcabce24717bd5c9904e1536e76d2aa07a32d6e5e50bbe72149721be0`.
The single non-PASS verdict is `runtime_executed_path:
UNRESOLVED_STATIC_BLOCKED_RUNTIME` (live capture blocked). The final tree now
documents the PopCoin/Delay(3.0) continuation as a statically unlinked host
model (`main_game_session.cpp` 2752-2757 / 2827-2831) with the double-award
question explicitly under `B_RUNTIME_CAPTURE`, which matches my tool's
findings (PopCoin statically orphaned; OnCompleted/OnAborted/OnFailed no-op
pops; only wired path is RunScriptAsync -> `CS_EVENT_010_00` / `CS_Battle_Win`
-> latent `AddCoinBattleWin`). Tool unit tests: 20 OK (skipped=1).

### Minor wording observations (non-functional)

- Owner report calls `168120a5` the "final source tree"; it is the final source
  commit (its `src` subtree `c60d6bae` equals `e4803e4d:src`; final branch tip
  is `e4803e4d`). `reports/evidence/fix12/agent-20/head_sha.txt` holds
  `168120a5...`, consistent with the source commit.
- Owner report lists a37 audit 59/59; running the tool with `--harness`
  evaluates the added harness check -> 60/60 PASS.

## Changes

- Merged `origin/agent-20/fix12` @ `e4803e4d` into `agent-15/help-fix12`
  (`6b0c3ef7`); tree is owner final tree + 36 a15-only files (r1/r2 evidence,
  `tools/parity/fix12_agent15_t26_award_paths.py` + test, agent-32 extras
  inherited from earlier branch).
- Added round-3 evidence under `reports/evidence/fix12/agent15/r3/` (71 files,
  ~1.02 MB, no original binaries/media).
- Appended this round-3 report section. No owner source/tool/doc file was
  modified in this round.

## Verification

All commands run from `C:\dgps4-a15\repo` against build dir
`C:\dgps4-a15\work\build-a15-r3` (MinGW g++ 14.2.0, CMake 3.31.6, Ninja 1.13.2,
Python 3.12.10, Release). Evidence paths are relative to
`reports/evidence/fix12/agent15/r3/`.

| check | result |
| --- | --- |
| `ninja -C work\build-a15-r3 -j 8` | incremental rebuild after merge OK; re-run `ninja: no work to do` |
| `ctest --test-dir work\build-a15-r3 --output-on-failure -j 8` | **206/206 passed**, 0 failed (22.66 s) — `ctest.txt` |
| `bin\dg_gameplay_session_tests.exe` | exit 0, **71/71 tests passed, 0 failed checks** — `session_tests.txt` |
| `tools\parity\fix12_pin_consistency_audit.py --repo-root . --build-dir ...` | **verdict=PASS, 54 pins checked, 0 stale/missing**; r15 598/153/`84d8b725fc947348` sha256 `4417b1ab...`; seed 12345 598/153/`e8295db5d337a882` sha256 `d59f5e2c...`; p20 770/768/106,429 B/`a079ce1b...` final_tick 2795 deterministic — `pin_audit.txt/json` |
| `dg_gameplay_session_trace.exe full_round` (+ `--seed 12345`) | default byte-identical to committed `analysis/gameplay/r15_full_round_trace.txt` (37,580 B, sha256 `4417b1ab...`); seed 12345 37,580 B sha256 `d59f5e2c...` — `r15_full_round_trace.txt`, `r15_full_round_seed12345.txt` |
| `tools\parity\par03_boundary_audit.py --vectors ... --harness ...` | 171/171 boundary, 178 checks, 7/7 defect probes fixed (M1/M2/M3/M5 3/3/M6), open=0, **BOUNDARY_PASS** — `par03_boundary_audit.txt/json` |
| `tools\parity\par03_independent_exe_audit.py --exe <orig> ...` | **216/216 passed, 0 failed, PASS** (candidate_metadata 17, cooked_data 93, defect_anchor 4, exe_identity 5, fresh_data_hash 24, instruction_anchor 32, rodata 31, source_of_truth 10) — `par03_independent_exe_audit.txt/json` |
| `tools\gameplay\p07_validate.py --exe <orig>` | **OVERALL PASS** (vectors 476/476, constants 111/111, exe 88/88 + data_checks 14/14) — `p07_validate.txt` |
| `tools\parity\fix12_agent43_cpp_exe_scoring_conformance.py ...` | exit 0, probe summary `MATCH 197`, cpp-vs-exe summary `MATCH 193`, 5 documented `add_coin_helper` early-out rax residuals, mismatch list empty — `p16_a43_conformance.txt/json` |
| `dg_playthrough.exe` x2 fresh + `p20_trace_tool.py` validate/check-golden/determinism | both exit 0, 106,429 B, 770 records, sha256 `a079ce1b51189c0b977fe4e5133f6faf527a3a66a65227db30c38b8b19928f77` = committed trace; validate PASS; golden PASS; determinism PASS runs=3 identical — `p20_run{1,2}.txt`, `p20_trace_validate.txt`, `p20_check_golden.txt`, `p20_determinism.txt` |
| `tools\parity\run_parity.py validate --trace analysis\parity\p20_full_playthrough.trace.jsonl` | VALID, 770 records, all 12 screens — `p20_run_parity_validate.txt` |
| `p20_agent47_scoring_flow_audit.py` / `p20_build_av_cue_table.py --check` | 79/79 PASS; AV cue OK sha256 `5c38fa85...` 25,213 B — `p20_agent47_scoring_flow_audit.txt/json`, `p20_av_cue_table_check.txt` |
| `p20_agent31_acceptance.py run --runs 2` | exit 0, `pass=True`, both runs `a079ce1b...` — `p20_agent31_acceptance.json/txt` |
| `p20_agent9_host_integration_check.py ... --build-dir ...` | exit 0, `PASS checks=10 failed=[] skipped=[] gaps=[] trace_sha256=a079ce1b... records=770` (linkage checked with build dir) — `p20_agent9_host_integration.json/txt` |
| `tools\qa\p20_agent35_acceptance_audit.py --binary ... --json` | exit 0, verdict **PASS** — `p20_agent35_acceptance_audit.json/txt` |
| `p20_agent21_reference_flow\run_reference_flow.py ...` | 818 records, 146,463 B, sha256 `e11f4bbe267915424eb89d1c14a4680f7038263a9c75ea1d4ee381728bae0219`, runs=2 deterministic=true, 63/63 checks — `p20_agent21_reference_flow.txt/evidence json` |
| `python -m unittest discover -s tests\parity -p "test_*.py"` | **Ran 430 tests, OK (skipped=5)** exit 0 (owner tree 410 OK skipped=4; +20 a15 round-2 tests, +1 skipped) — `unittest_parity.txt` |
| `fix12a_agent16_overkill_busted_audit.py --exe <orig> --repo . --json` | **40/40 passed, 0 failed** exit 0 — `a16_overkill_busted_audit.json` |
| `fix12a_agent28_abort_callback_audit.py --json ...` | **45/45 passed** exit 0 — `a28_abort_callback_audit.json/txt` |
| `fix12_agent49_retry_branch_progress_audit.py --exe <orig> ...` | **72/72 PASS** exit 0 — `a49_retry_branch_progress_audit.json/txt` |
| `fix12a_agent52_polarity_bridge_audit.py ...` | **42/42 PASS** exit 0 — `a52_polarity_bridge_audit.json` |
| `fix12_agent53_f2_markfamwon_polarity_audit.py --exe <orig> ...` | **36/36 PASS** (skipped=0) exit 0 — `a53_f2_markfamwon_polarity_audit.json` |
| `fix12a_agent56_restart_audit.py --exe <orig> --repo . --json` | **26/26 passed, 0 failed** exit 0 — `a56_restart_audit.json` |
| `fix12_agent57_overkill_branch_audit.py` + `..._exe_audit.py --exe <orig>` | **17/17 PASS** and **8/8 PASS** exit 0 — `a57_overkill_branch_audit.json`, `a57_overkill_exe_audit.json` |
| `fix12a_agent19_result_command_audit.py ...` | 7/7 checks, 0 mismatches, `commands_before_script_completed=True`, trace hash `84d8b725fc947348`, PASS exit 0 — `a19_result_command_audit.json` |
| `fix12_agent6_coin_flow_order_audit.py` + `fix12_agent6_retry_state_probe.py --exe <orig>` | coin flow 93/93 PASS; retry probe byte 100/100, call 17/17, jmp 2/2, model 23/23, bundle_commands_ok True, VERDICT PASS exit 0 — `a6_*.txt/json` |
| `fix12_agent9_save_load_f2_f7_audit.py --build-dir ...` | 26/26 checks, 0 skipped, 0 errors, pass=1 exit 0 — `a9_save_load_f2_f7_audit.txt/json` |
| `fix12_agent37_growth_widget_audit.py --exe <orig> --harness ...` | **60/60 checks passed** exit 0 (harness 4/4 tests) — `a37_growth_widget_audit.json/txt` |
| `check_duplicate_dg_tests.py` | 144 files / 466 tests / 466 distinct / 0 duplicates, RESULT PASS — `duplicate_dg_tests.txt` |
| `fix12_lifecycle_probe\run_probe.ps1 -BuildDir ... -CandidateRoot .` | **61/61 checks passed, 0 failed** exit 0 — `lifecycle_probe_final.json`, `lifecycle_probe.txt` |
| `bin\dg_ps4_runtime_engine_tests.exe` | exit 0 PASS; `second launch gameplay_endings_recorded=0`, `third launch ...=0` — `runtime_engine_tests.txt` |
| own Capstone/pefile probe of original exe | `IsFamOverkill` `0x144df273c cmp byte ptr [rdx+0x120], 0` / `0x144df2763 test dl,dl; jne false`; `CalcVictoryCoinReward` calls it at `0x144ded350` — `independent_exe_overkill_probe.json` |
| `tools\parity\fix12_agent15_t26_award_paths.py --exe <orig>` + its unit tests | tool exit 0, 12/13 verdicts PASS, 0 port mismatches, 1 `UNRESOLVED_STATIC_BLOCKED_RUNTIME`; tests 20 OK (skipped=1) — `t26_award_paths_r3.*` |
| `tools\assets\compile_story.py --check` / `--check --schema <CRLF>` | **LF committed schema: exit 1** (bundle/index hash mismatch); **CRLF schema: exit 0 check OK** 126 scripts, bundle sha256 `07185bc0...` — `compile_story_check_lf.txt`, `compile_story_check_crlf.txt` |

## Handoff / Next steps

- **Host result:** `e4803e4d` reproduces every owner final-report host claim
  independently (counts in the table above match the report, with the noted
  a37 59-vs-60 harness-count and wording nits); no product-code mismatch was
  found on this tree.
- **Open before/at main integration:** fix `FIX12-A15-R3-01`
  (`compile_story.py --check` EOL mismatch: LF-committed
  `analysis/gameplay/event_command_schema.json` vs CRLF hash `553d6405...` in
  `bundle.cpp:37-38` / bundle metadata), e.g. cherry-pick agent-8's `4dbe1b6f`
  or normalize the schema bytes/constants consistently, and add a gate that
  actually runs `compile_story.py --check`. Until then the check remains red on
  a fresh checkout (also true on `origin/main`).
- **Blocked residuals unchanged:** B_RUNTIME_CAPTURE (live original/PS4 capture,
  PopCoin double-award timing, a54 RNG/trigger), B_BP_BYTECODE,
  B_RETRY_OPTION_BYTES, PS4 console 0/12. My verification is host/static only
  and does not claim a console PASS.
- Branch `agent-15/help-fix12` (merge `6b0c3ef7` + this report/evidence commit)
  is pushed via `ps4-git.py deliver`; evidence under
  `reports/evidence/fix12/agent15/r3/`.
