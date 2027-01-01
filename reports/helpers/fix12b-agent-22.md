# fix12b — helper agent-22: exact-head F3/F4/F5 verification

## Summary

Independent helper verification of task `fix12b` (owner agent-13, branch
`agent-13/fix12b`) on the exact owner head
`1ea063f7aa87a5b5e5d80b530395ee380f9b9cd0` (base
`c73d1677c4c6c4899ca7c4a5e1b8a4956802057c`), delivered on
`agent-22/help-fix12b`.

- **Compile blocker found and fixed during verification:** owner head
  `40c8da8bf3f1548e02076b4cd139afc46f1b2d5f` contained a duplicated 45-line
  `DG_TEST(fix12_f5_gameover_missing_script_runs_on_failed_shared_completion)`
  in `tests/gameplay/test_story_script_runner.cpp` (lines 559-602 and a
  byte-identical copy at 604-648), so a clean Release build failed with
  `redefinition` errors. I reported it in `#fix12b` with the exact patch. Owner
  commit `1ea063f7` removed the second copy; `git diff 40c8da8b..1ea063f7`
  touches only that test file (-45 lines) and `reports/tasks/fix12b.md`.
- **Exact head is green:** a fresh clean Release configure/build on a clean
  detached worktree at `1ea063f7` succeeds (`rc=0`, ninja recheck "no work to
  do"); `ctest` **201/201 passed** (24.99 s), `dg_gameplay_session_tests`
  **53/53**, `dg_scoring_tests` **18/18**, plus all directly run lifecycle
  binaries green.
- **Owner evidence claims reproduced byte-for-byte on exact head:** lifecycle
  probe v2 **61/61** (SHA-256 `69ce2103...`), F5 evidence audit **154/154**
  (SHA-256 `01952e64...`), a54 BustPlayer CFG **27/27 witnesses / 20/20
  invariants** (digest `791a876c...`, generated JSON SHA-256 `13541e09...`,
  identical to committed), r15 full-round trace SHA-256 `162868c6...` (hash
  `d4693f732f73531a`), seed 12345 `31bed1b2...` (`d0bde3b8aeb579cc`), p20
  playthrough SHA-256 `a419bbc5...` (769 records / 106,311 B, validate +
  check-golden PASS, agent47 audit 79/79), and agent-21 reference flow 63/63
  (817 records / trace `6c347350...`; regenerated evidence JSON byte-identical
  to committed).
- **Independent original-game evidence:** fresh decode of the shipping exe
  (`9c657b78...`, 151,393,064 B) with `state_probe` on 9 and 10 assets (0
  failures; 9-asset raw JSON SHA-256 `c264f49a...` matches committed raw probe
  pin) independently confirms the GameOver RunScriptAsync callback convergence
  on shared `@508`, WB_GameOver Construct/growth/AddBattleXP/gauge/skip/retry/
  title bytecode, BustPlayer LP==0 8DE and LP!=0 6F6C callback tables,
  `CS_Battle_Lose` RemainLife args, `K2_EndAbility@368` on OnCompleted/OnFailed,
  and coin-flip creation/OnPressed flow.
- **Verdict on exact head:** **PASS** for the host F3/F4/F5 slice; no new
  blocking defect found after the duplicate-test fix. Live original/PS4
  console capture and the owner's stated runtime-capture residuals (D1-D6,
  F2 T26) remain **BLOCKED** and were not claimed as verified.

## Findings

### 1. Blocking clean-build defect on `40c8da8b` (resolved in `1ea063f7`)

The committed head `40c8da8b` defined the same `DG_TEST` twice in
`tests/gameplay/test_story_script_runner.cpp` (lines 559-602 and 604-648):

```text
error: redefinition of 'dg::test::Registrar
dg_test_registrar_fix12_f5_gameover_missing_script_runs_on_failed_shared_completion'
error: redefinition of 'void
fix12_f5_gameover_missing_script_runs_on_failed_shared_completion()'
```

`git show 15b513af:...` had one copy; `40c8da8b` added the identical second copy
while replaying edits. The owner's "fresh build 667/667" claim could not have
come from exact `40c8da8b`. I sent the exact diagnosis and 45-line deletion
patch in `#fix12b`. With only that duplicate deleted in a scratch worktree the
full build and ctest 201/201 passed, showing the duplicate was the only
compile blocker. Owner pushed `1ea063f7` deleting the copy (fast-forward, no
force-push). On exact `1ea063f7`, `tests/gameplay/test_story_script_runner.cpp`
has one `+45` test addition vs `c73d1677` and the worktree is clean. The
historical patch is committed with this report at
`reports/evidence/fix12b/agent-22/duplicate_test_40c8da8b.patch`.

### 2. Exact-head host verification

All results below were produced from a fresh build directory
`C:\dgps4-a22\work\build-a22-1ea` configured from clean
`C:\dgps4-a22\work\verify-a13b` at `1ea063f7`
(`cmake --build` rc=0; immediate re-run: `ninja: no work to do`):

| Check | Result |
| --- | --- |
| `ctest --test-dir work\build-a22-1ea --output-on-failure -j 8` | 100% tests passed, 0 failed out of 201 (24.99 s) |
| `dg_gameplay_session_tests.exe` | 53/53 tests, 0 failed checks |
| `dg_scoring_tests.exe` | 18/18 tests, 0 failed checks |
| `dg_playthrough_tests.exe` | 2 run, 0 failed |
| `dg_ps4_runtime_engine_tests.exe` | PASS |
| `dg_ps4_runtime_real_flow_tests.exe` | all checks passed, `round_hash=d4693f732f73531a` |
| `dg_fix12_agent51_overkill_bridge_tests.exe` | PASS |
| `dg_p16_agent47_scoring_facade_tests.exe` | 8/8 tests, 0 failed checks |
| `dg_runtime_app_tests.exe` | 26/26 tests, 0 failed checks |
| `dg_p20_edge_flows_tests.exe` | 5 run, 0 failed |
| `tests/parity -p "test_p20*.py"` (`DG_P20_21_BUILD_DIR=work\build-a22-1ea`) | Ran 150, OK (skipped=1) |
| `tests/parity -p "test_fix12*.py"` | Ran 28, OK |
| `tests/parity -p "test_fix12_agent54*.py"` | Ran 9, OK |

Agent-22 independently regenerated and compared evidence on exact head:

- Lifecycle probe v2 (`run_probe.ps1 -BuildDir work\build-a22-1ea`):
  **61/61 PASS**, 31,950 B, SHA-256
  `69ce2103b860bd95dd74a01697e77ee0444be238277c1e6f06d879da8572d711`
  (identical to owner-committed evidence).
- F5 evidence audit (`tools/gameplay/fix12_f5_evidence_audit.py`):
  **154/154 PASS** (66/66 bytecode lift, 49/49 Kismet agent-23, 33/33
  implementation, 6/6 tests), 1,982 B, SHA-256
  `01952e64310bba52c24dc2cc78ad6bb2147bd2bba51951d5ffc2c874582f7537`
  (identical to owner-committed evidence).
- a54 BustPlayer CFG (`tools/parity/fix12_agent54_bust_player_cfg.py` on the
  committed probe JSON): **27/27 witnesses, 20/20 invariants**, dead statements
  `[851, 862, 3661, 3672]`, digest
  `791a876ce1183e4f190ce40712861956fcc84664bf997e77518295e96ca8117c`;
  generated JSON SHA-256
  `13541e091ff4e42e1f68ca0094dcfa889d954a5476984890ada04b52e8e723fb`
  (identical to committed `fix12_agent54_bust_player_cfg.json`).
- r15 full-round trace: 37,533 B, SHA-256
  `162868c6aa1799742baa4dbeb8f8048dc503aab3677f6fff164ceae44257bc8c`, hash
  `d4693f732f73531a`; byte-identical to committed
  `analysis/gameplay/r15_full_round_trace.txt`. `--seed 12345`: 37,533 B,
  SHA-256
  `31bed1b2a89c1ed233031a3157d4bb1f371b03e001bf6e4945a8f60d306b4bcf`,
  hash `d0bde3b8aeb579cc`.
- p20 playthrough: `ok=1 records=769 body_records=767 final_tick=2795
  final_screen=load`, trace 106,311 B SHA-256
  `a419bbc5c4e0046e30c4cab21078041a25fc5af0b9642301750ffc682f8e8dd7`,
  byte-identical to committed `analysis/parity/p20_full_playthrough.trace.jsonl`.
  `p20_trace_tool.py validate` PASS, `check-golden` PASS (golden SHA-256
  `034fd86cfe0b787e9b0e70973603829a97e8aa2c48cdfe4fd4a8f688d5d41228`),
  `p20_agent47_scoring_flow_audit.py` 79/79 PASS.
- p20 agent21 reference flow: 2 runs deterministic, 817 records, 146,282 B
  trace SHA-256
  `6c3473508a39fdd9eaa91c5a23838f7bbf27089fee054db6d5c7307edb670125`,
  **63/63 checks**; regenerated evidence JSON 7,960 B SHA-256
  `c9d81fa4cdad0d2b12f5431c5f0f39c646b576d87170d2d63241d6b37ec83768`
  is byte-identical to committed
  `analysis/parity/p20_agent21_reference_flow_evidence.json` (the
  `6c347350...` value is the embedded trace hash, not the JSON file hash).

### 3. Independent original-game Kismet confirmation

Fresh original cache material was obtained with `python bin\ps4-fetch.py
ensure`. Original exe:
`PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`, 151,393,064 B, SHA-256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`.
A fresh `state_probe` run (CUE4Parse, net10.0) over the 9 F5/F1/F2/F7 assets
produced raw JSON SHA-256
`c264f49a15ead9d09f1f466b89c5d71ae4a90159835b866fbcaf7bfed6c5c2ed`
(matching the committed raw probe pin); a 10-asset run added
`WB_GameOver_Gauge.uasset`, `WB_CoinFlip.uasset`, `WB_CoinFlipResult.uasset`
(0 load failures). Decoded Kismet statements independently confirm:

- **`GA_MainGameState_GameOver`:** `K2_ActivateAbility@108` RunScriptAsync
  `CS_Battle_GameOver`; OnStarted `@192/@215` -> `@736` jump `780` (no-op);
  OnCompleted `@256/@279` -> `@712` -> jump `508`; OnAborted `@320/@343` ->
  `@688` -> `@707` -> `508`; OnFailed `@384/@407` -> `@489` falls through to
  `@508`; `@508` Create `WB_GameOver_C`; `@561` SetupChallengeGameOver; `@603`
  `EX_False` bPlayFadeIn=false; `@636` AddToPlayerScreen(0). All three
  continuation handlers converge on shared completion `@508`.
- **`GA_MainGameState_BustPlayer`:** LP==0 uses 8DE callbacks — OnCompleted
  `@305` and OnAborted `@61` -> `@80/@100`
  GiveAbilityAndActivateOnceWithEventData(GameOver_C) + K2_EndAbility `@290`;
  OnStarted `@329` -> `@348` Pop; OnFailed `@41` -> `@60` Pop (no-op). LP!=0:
  `@1542` SetMap `RemainLife=GetLP`; `@1579` args Ints; `@1615` RunScriptAsync
  `CS_Battle_Lose`; OnCompleted_6F6C `@403` -> `@422` jump `368`; OnFailed_6F6C
  `@349` falls into `@368` K2_EndAbility; OnAborted_6F6C `@383` -> `@402` Pop;
  OnStarted_6F6C `@427` -> `@446` Pop. Start CoinFlip `@3275` -> jump `2003`
  (create `WB_CoinFlip_C` `@447`, OnPressed bind `@2013/@2036`, Push/Pop
  `@2003/@2077`; OnPressed `@2078` RemoveFromParent; RandomBool `@3285` ->
  CoinFlip Result `@3305`; `WB_CoinFlipResult_C` `@3325`). No local caller of
  Start CoinFlip was found, matching the owner's D3 blocker.
- **`WB_GameOver` / `WB_GameOver_Gauge`:** Construct `@2338`
  SetSkipAvailable(false); `@2371` JumpIfNot bChallengeChoiceOnly; `@2423`
  SetVisibility; `@2486` JumpIfNot bPlayFadeIn -> `@2660` Delay 0.2 -> entry
  85; `@611` Add Status Up Item(DisplayName, OldValue, NewValue);
  `@680/@710` GetRunAlcoholConsumed; `@760` AddBattleXP; `@819` Status Up
  Param; `@846` Gauge Start Update; `@882/@905` bind OnFinishUpdate;
  `@946/@969` bind OnLevelUp; `@1010/@1040` AsyncSaveData; `@1082` ResetSkip;
  `@1114` SetSkipAvailable(true); `@1650` IsLevelUpOnly; `@1684`
  NotifyGrowthFinished; `@1695` ShowChoiseUI; `@3147/@3211` bind Title/Retry;
  `@3956/@4116` FadeOut 0.5 s; `@4276` WB_Choise.FadeOut; `@4312` Delay 0.6 ->
  `1222` (Retry `@1494` LV_Sandbox_MainGame); `@1746` Delay 0.6 -> `1594`
  (Title `@1594` Boot "From=Menu?"); `@4367` SetSkipAvailable(false); `@4400`
  Delay 0.2 -> `1650`; `@4460` SkipGrowth; Gauge SkipToEnd `@4088`
  SkipStartLevel=CurrentLevel -> `@3976` read GetPlayerLevel -> CurrentLevel ->
  `@3831` NotEqual -> `@3879` OnLevelUp(SkipStartLevel, CurrentLevel), `@3961`
  PlayAnimation LevelUp.

### 4. Defect/scoping assessment and residuals

- The F3/F4/F5 host implementation matches the independently decoded original
  control flow, callback split, args, ordering (`GetLevelParams`/status-up row
  with old==new before `AddBattleXP`, then Gauge/bind/AsyncSaveData/ResetSkip/
  SetSkipAvailable), skip gating, and retry/title fade fields.
- **Bounded caveat (not a current mismatch):** in `finish_growth(...,
  via_skip=true)` the host computes OnLevelUp diffs as
  `bx.level_before -> bx.level_after` (pre-AddBattleXP level). Original
  `SkipToEnd @4088` passes the gauge's `CurrentLevel` at skip time, which can
  be an intermediate level if skipped mid-animation. Today the host only
  exposes skip at the pause seam immediately after Start Update (before any
  gauge tick), so `CurrentLevel == bx.level_before` and behavior agrees. If
  mid-animation gauge ticks are added later, `via_skip` should start its diff
  from the gauge current level rather than `bx.level_before`.
- Independent exe disassembly spot-check is consistent with a45's correction:
  `BCS_ChobiCommand_ShowGrowthScreen::Execute 0x144d86f30` calls
  `SetLevelUpOnly 0x144e65f50` at `0x144d870f7` with `edx=0`, and
  `BCS_ChobiCommand_ShowLevelUp::Execute 0x144d890b0` calls the same helper at
  `0x144d89294` with `dl=1`, outside `GA_MainGameState_GameOver`'s own
  completion path. I did not find a production writer for
  `growth_is_level_up_only`; it should remain test/external-mutation only.
- **Not regressions, still BLOCKED (not verified fixed):** live original/PS4
  console capture; D1 RandomBool bit-equivalence; D2 trace-only
  Shuffle/Restart; D3 external Start CoinFlip trigger; D4/D5 invalid
  handle/cast paths; D6 input after `K2_EndAbility@368`; F2 T26 double-award;
  `challenge_choice_only` test-only mirror. a54/a58/a44 helper reports are not
  on the owner branch; their tools/evidence were re-run directly here.

## Changes

- Added this helper report
  `reports/helpers/fix12b-agent-22.md`.
- Added small verification evidence:
  `reports/evidence/fix12b/agent-22/verification_summary.json` and
  `reports/evidence/fix12b/agent-22/duplicate_test_40c8da8b.patch`.
- No source-tree files were modified by a22. All builds/runs were done in
  detached worktree `work\verify-a13b` at exact owner head `1ea063f7` with
  scratch build directory `work\build-a22-1ea`; the earlier blocker patch was
  applied only in that scratch worktree and is not a source change proposal
  beyond what owner already committed in `1ea063f7`.

## Verification

```powershell
# Exact owner head and clean worktree
git -C work\verify-a13b rev-parse HEAD
# 1ea063f7aa87a5b5e5d80b530395ee380f9b9cd0
git -C work\verify-a13b status --porcelain   # empty

# Clean Release build from scratch
cmake -S work\verify-a13b -B work\build-a22-1ea -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe
cmake --build work\build-a22-1ea -j 8        # rc=0
cmake --build work\build-a22-1ea -j 8        # "ninja: no work to do", rc=0

ctest --test-dir work\build-a22-1ea --output-on-failure -j 8
# 100% tests passed, 0 tests failed out of 201  (Total Test time 24.99 s)

work\build-a22-1ea\bin\dg_gameplay_session_tests.exe   # Summary: 53/53 tests passed, 0 failed checks
work\build-a22-1ea\bin\dg_scoring_tests.exe            # Summary: 18/18 tests passed, 0 failed checks
work\build-a22-1ea\bin\dg_playthrough_tests.exe        # 2 test(s) run, 0 failed
work\build-a22-1ea\bin\dg_ps4_runtime_engine_tests.exe # PASS
work\build-a22-1ea\bin\dg_ps4_runtime_real_flow_tests.exe # all checks passed, round_hash=d4693f732f73531a
work\build-a22-1ea\bin\dg_fix12_agent51_overkill_bridge_tests.exe # PASS
work\build-a22-1ea\bin\dg_p16_agent47_scoring_facade_tests.exe    # 8/8, 0 failed checks
work\build-a22-1ea\bin\dg_runtime_app_tests.exe        # 26/26, 0 failed checks
work\build-a22-1ea\bin\dg_p20_edge_flows_tests.exe     # 5 run, 0 failed

# Python suites from work\verify-a13b
$env:DG_P20_21_BUILD_DIR='C:\dgps4-a22\work\build-a22-1ea'
python -X utf8 -m unittest discover -s tests/parity -p "test_p20*.py"    # Ran 150, OK (skipped=1)
python -X utf8 -m unittest discover -s tests/parity -p "test_fix12*.py"  # Ran 28, OK
python -X utf8 -m unittest discover -s tests/parity -p "test_fix12_agent54*.py" # Ran 9, OK

# Lifecycle probe v2 and audits on exact head
powershell -NoProfile -ExecutionPolicy Bypass -File tools\gameplay\fix12_lifecycle_probe\run_probe.ps1 `
  -BuildDir C:\dgps4-a22\work\build-a22-1ea -CandidateRoot C:\dgps4-a22\work\verify-a13b `
  -OutJson C:\dgps4-a22\work\a22_1ea_probe_v2.json -WorkDir C:\dgps4-a22\work\probe-a22-1ea
# 61/61 passed; SHA-256 69ce2103b860bd95dd74a01697e77ee0444be238277c1e6f06d879da8572d711 (31,950 B)

python tools\gameplay\fix12_f5_evidence_audit.py --repo-root . --json C:\dgps4-a22\work\a22_1ea_audit.json
# TOTAL 154/154 passed, 0 failed; SHA-256 01952e64310bba52c24dc2cc78ad6bb2147bd2bba51951d5ffc2c874582f7537

python tools\parity\fix12_agent54_bust_player_cfg.py `
  --probe reports\evidence\fix12\agent-54\a54_bustplayer_stateprobe.json `
  --out C:\dgps4-a22\work\a22_1ea_cfg.json --md C:\dgps4-a22\work\a22_1ea_cfg.md
# witnesses=27/27 invariants=20/20 digest=791a876c...; JSON SHA-256 13541e09... (100,606 B)

# Traces and parity
dg_gameplay_session_trace.exe full_round
# 37,533 B, hash=d4693f732f73531a, sha256=162868c6aa1799742baa4dbeb8f8048dc503aab3677f6fff164ceae44257bc8c
dg_gameplay_session_trace.exe full_round --seed 12345
# 37,533 B, hash=d0bde3b8aeb579cc, sha256=31bed1b2a89c1ed233031a3157d4bb1f371b03e001bf6e4945a8f60d306b4bcf
dg_playthrough.exe --repo-root work\verify-a13b --out work\a22_1ea_p20_out --trace work\a22_1ea_p20_out\trace.jsonl --summary work\a22_1ea_p20_out\summary.json
# ok=1 records=769 body_records=767 final_tick=2795 final_screen=load sha256=a419bbc5... trace bytes 106,311
python tools\parity\p20_trace_tool.py validate --trace work\a22_1ea_p20_out\trace.jsonl   # PASS
python tools\parity\p20_trace_tool.py check-golden --trace work\a22_1ea_p20_out\trace.jsonl --golden analysis\parity\p20_trace_golden.json # PASS
python tools\parity\p20_agent47_scoring_flow_audit.py --trace work\a22_1ea_p20_out\trace.jsonl # checks passed 79/79, PASS
python -X utf8 tools\parity\p20_agent21_reference_flow\run_reference_flow.py --repo-root . `
  --build-dir C:\dgps4-a22\work\build-a22-1ea --work-dir C:\dgps4-a22\work\a22_1ea_ref_flow `
  --evidence C:\dgps4-a22\work\a22_1ea_ref_flow_evidence.json --output C:\dgps4-a22\work\a22_1ea_ref_flow\trace.jsonl
# records=817 bytes=146282 sha256=6c347350... runs=2 deterministic=true checks=63 passed
# evidence JSON SHA-256 c9d81fa4... equal to committed analysis/parity/p20_agent21_reference_flow_evidence.json

# Independent original-exe state_probe (fresh cache via python bin\ps4-fetch.py ensure)
dotnet run --project tools\gameplay\state_probe -c Release --no-build -- --out C:\dgps4-a22\work\a22_probe9.json --assets "@C:\dgps4-a22\work\a22_assets9.txt"
# loaded=9 failed=0; raw JSON SHA-256 c264f49a15ead9d09f1f466b89c5d71ae4a90159835b866fbcaf7bfed6c5c2ed
# 10-asset probe (adds WB_GameOver_Gauge/WB_CoinFlip/WB_CoinFlipResult): SHA-256 fe388cc8... (910,539 B), 0 failures
```

Evidence files: `reports/evidence/fix12b/agent-22/verification_summary.json`
(machine-readable summary with exact hashes/counts) and
`reports/evidence/fix12b/agent-22/duplicate_test_40c8da8b.patch`.

## Handoff / Next steps

- **Integrator a20:** `agent-13/fix12b @ 1ea063f7` passes exact-head helper
  verification for the F3/F4/F5 host slice and can be merged/picked; no a22
  code changes are requested. Regenerate r15/p20/golden on the final integrated
  tree as owner already notes if other slices change runtime.
- **Owner a13:** the duplicate-test issue is closed by `1ea063f7`; keep the
  exact-head build claim accurate for future pushes (clean configure/build from
  the pushed tree, not an incremental tree).
- **Runtime-capture residuals (BLOCKED, owner-accepted):** PS4/original live
  capture, D1-D6, F2 T26 remain open/blocked; do not describe them as verified
  on host. When gauge tick animation is modeled beyond the pause seam, revisit
  the skip-start-level caveat above.
