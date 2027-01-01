# fix12b helper agent-7 — exact-head verification, original-bytecode Kismet audit, Start CoinFlip caller scan, mutation audit

## Summary

Independent verification of owner branch `origin/agent-13/fix12b` for task `fix12b`
(F3/F4/F5 battle-session lifecycle: BustPlayer async coin flip + T24/T25 lose args +
`K2_EndAbility` OnFailed routing; GameOver Enter / `WB_GameOver` gating, `AddBattleXP`,
status-up, gauge/skip).

- **Exact head verified:** `1ea063f7aa87a5b5e5d80b530395ee380f9b9cd0` (fast-forward over
  `40c8da8b`, base `c73d1677`). `work/wt_a7_head` clean at that SHA; build tree
  `work/build_a7_exact` rebuilt to clean sources (`ninja: no work to do` on recheck).
- **Blocker found and confirmed fixed (CONFIRMED):** `40c8da8b` **does not compile as
  pushed** on a fresh Release Ninja build: `tests/gameplay/test_story_script_runner.cpp`
  defined `DG_TEST(fix12_f5_gameover_missing_script_runs_on_failed_shared_completion)`
  twice (lines 559-602 from `15b513af` and identical copy 604-647 added by `40c8da8b`;
  g++ 14.2.0 `redefinition of 'dg_test_registrar_fix12_f5_gameover_missing_script_runs_on_failed_shared_completion'`).
  Owner `1ea063f7` deletes the 45-line duplicate block (test file sha256
  `a141b893f5a3d7f532a8089cabdcbe2d306584d41dc521aa7a7afb2878892bc4`, byte-identical to
  the patch I produced independently before the fix was pushed). After the fix the clean
  build is 667/667 rc=0 and all checks below pass.
- **Source delta review:** `git diff c73d1677..1ea063f7 -- src/` is exactly three hunks:
  (1) `GameOverState` `ctx.run_script("CS_Battle_GameOver", true, on_done, ScriptRunArgs{}, on_done, on_done)` distinct OnFailed handler;
  (2) `flow->started_tick = sm.tick_index()` re-anchored inside `run_completion`'s
  `growth_pause_after_start` branch; (3) `scoring.cpp` `status_list.add_or_update(category, row.value, row.value)`.
  No other production code changed (39 files total, rest are tests/tools/evidence/docs/pins).
- **Independent original-cache evidence (CONFIRMED):** fresh `state_probe` (9 assets,
  668,996 B, sha256 `c264f49a15ead9d09f1f466b89c5d71ae4a90159835b866fbcaf7bfed6c5c2ed`)
  and `gauge_probe` (`WB_GameOver_Gauge`, 171,259 B, sha256
  `d696a9418054827ff7844ea1a79e3f49df556eaca726d8600661dcc5bb719550`) reproduced
  byte-identically from the original cache (exe 151,393,064 B sha256
  `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`). My independent
  bytecode checker over the raw probes passes **193/193** (152 statement checks, 15
  wrapper-entry checks, 18 routing invariants, 8 provenance checks; JSON 106,601 B sha256
  `25218aea55e34097fc8e27c1d6b2a8442e169b0b1e8cdeb9adf3161abc3b0c08`).
- **All exact-head checks PASS on clean `1ea063f7`** with hashes matching committed pins:
  ctest 201/201, session 53/53, scoring 18/18, r15 597 entries/153 ticks/`d4693f732f73531a`
  (seed12345 `d0bde3b8aeb579cc`, LF-normalized sha256 `162868c6...` byte-identical to
  committed), p20 playthrough 769/767/106,311 B/`a419bbc5...` + golden + audit 79/79 +
  agent9 10/10 + agent31 PASS x2, lifecycle probe v2 61/61 (sha `69ce2103...` identical
  to owner evidence), F5 audit 154/154 (sha `01952e64...`), a54 CFG 27/27+20/20 digest
  `791a876c...`, agent21 reference flow 63/63 / 817 records / `6c347350...` x2 deterministic,
  parity unittests 28 OK and 150 OK (skipped=1).
- **Mutation audit (new):** 38 valid mutants of `main_game_session.cpp`/`scoring.cpp`
  against `dg_gameplay_session_tests`/`dg_scoring_tests`: **32 KILLED, 6 SURVIVED, 0 BUILD_ERROR**.
  Survivors are analyzed below (equiv/defensive guards plus one narrow trace-level test gap).
- **D3 external `Start CoinFlip@3275` trigger:** scanned NameMaps of all 3,672
  `Bacchus/**` packages (48 name matches, 0 failed) and the original exe: only three
  packages export `Start CoinFlip` (`BustPlayer`, `BustBartender`, `CoinFlip` state), no
  import/name hits reference it from another package, and the exe contains 0 occurrences of
  `Start CoinFlip`/`StartCoinFlip`/`WB_CoinFlip`. No static external caller exists;
  root trigger remains **BLOCKED** (console/live capture).

Evidence summary: `reports/evidence/fix12b/agent-7/exact_head_verification_summary_a7.json`
(12,100 B, sha256 `bfd74c976dc57469ca6a2cafa9193e626db905653c6a7bb1fcd5873b5c8f77b6`).

## Findings

### 1. Build blocker on `40c8da8b` (CONFIRMED, fixed in `1ea063f7`)
Fresh configure/build from `work/wt_a7_head` at `40c8da8b` (`cmake -S work\wt_a7_head -B
work\build_a7_exact -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe`,
`cmake --build ... -j 6`) stopped with rc=1 at `[470/667]`:
`tests/gameplay/test_story_script_runner.cpp:604:9: error: redefinition of 'void fix12_f5_gameover_missing_script_runs_on_failed_shared_completion()'`
(captured in `exact_head_build_failure.txt`; the two 44-line blocks were byte-identical,
block sha256 `ae18d4808f203670ae2fea88707234637286f79aac2f4e7a518b993523c81a5c`).
I removed lines 604-648 locally (patch `exact_head_duplicate_test_block.patch`, sha256
`c34b20c6284b4e54c283adb3eef28fd59063c2f7df043c5d548546b3ea981f7f`) and reported the
blocker to `#fix12b`; owner then pushed `1ea063f7`, whose test file is byte-identical to
my patched file. Result: 667/667 rc=0. The owner's original "667/667" claim was from a
build made before the replayed edit introduced the duplicate; the corrected head is genuine.

### 2. Original-bytecode Kismet audit (CONFIRMED, 193/193)
`tools/parity/fix12b_agent7_original_kismet_checks.py` (stdlib-only, reads the raw
`state_probe`/`gauge_probe` JSON) comments itself directly from the cooked Blueprint
bytecode — not from any port code — and asserts:
- **152 statement checks** across the 9 F1/F2/F5/F7 state assets + `WB_GameOver_Gauge`:
  exact bytecode offsets and expressions for `GA_MainGameState_BustPlayer`
  (`K2_ActivateAbility@863`, `OnCompleted_8DE@305 -> Jump 80 -> GameOver + EndAbility@290`,
  `OnAborted_8DE@61 -> GameOver`, `OnFailed_8DE@41` no-op, `6F6C` OnCompleted@403/OnFailed@349
  -> `K2_EndAbility@368`, OnAborted@383 no-op, T24 search-mode flags, T25 `Turn.End` ->
  `ChoiseSkillItem_C@3070`, `Start CoinFlip` wrapper @3275 Jump 2003 -> PushExecutionFlow
  2013 -> Create `WB_CoinFlip_C` @447/500/519 + BindDelegate OnPressed @2013/2036),
  `GA_MainGameState_GameOver` (`K2_ActivateAbility@775 -> super @760 -> Jump 10 ->
  CBS_ScriptArgs @10 -> RunScriptAsync @108`; OnCompleted@256/279, OnAborted@320/343,
  OnFailed@384/407 -> shared completion @508 Create `WB_GameOver_C` -> `SetupChallengeGameOver@561`
  -> `bPlayFadeIn=false@603` -> `AddToPlayerScreen(0)@636`; SkipGrowth@4460, Retry@3956,
  Title@1594; `bStartNewGame=Not(bChallengeChoiceOnly)@1396/1425`), and `WB_GameOver_Gauge`
  (`SkipStartLevel@4088`, `OnLevelUp@3879` before `@4088`, `OnFinishUpdate@899`, no
  literal `SkipToEnd` statement).
- **15 wrapper-entry checks** (entry points resolved from the wrapper function body).
- **18 routing invariants** (callback target/push/jump graph, one-shot block convergence).
- **8 provenance checks** (exe/asset hashes and offsets bound to the fresh probes).
Result: `statements=152 wrappers=15 routing=18 provenance=8 -> 193/193 passed, 0 failed`.
The script is committed and reproduces the same output/sha256 when invoked from `repo\tools\parity`.

### 3. D3 — external caller of `Start CoinFlip` (evidence gathered, BLOCKED for trigger identity)
- `state_probe --scan-refs "StartCoinFlip|Start CoinFlip|CoinFlip"` over all **3,672**
  `Bacchus/**` packages: 0 failed, 48 matching packages (mostly coin art/animation names).
  Only `GA_MainGameState_BustPlayer`, `GA_MainGameState_BustBartender` and
  `GA_MainGameState_CoinFlip` export a function named `Start CoinFlip`; `scan_coinflip.json`
  records no import hits for it.
- Targeted Kismet probe (`probe_coinflip_related.json`, 574,528 B, sha256
  `cbea7eb48f4a5a1379b9ecf5b38c2e9aded56623f6cd5e42ea1858e5d72ee470`) of `CoinFlip` state,
  `BustBartender`, `SelectGlass_ChangeDrinkByCoinflip`, `WB_CoinFlip`, `WB_CoinFlipResult`,
  `FixCoinFlipResult`: the only `Start CoinFlip` call site in these assets is
  `GA_MainGameState_BustBartender` `ExecuteUbergraph@6153` (`EX_LocalVirtualFunction
  VirtualFunctionName=Start CoinFlip`); inside `BustPlayer` the ubergraph never calls
  `Start CoinFlip` (the wrapper @3275 is only its export entry, and its own graph embeds
  the coin-flip body @447..@519). `CoinFlip` state has `Start CoinFlip` wrapper @2251 and
  its own `WB_CoinFlip_C` create @924; `SelectGlass_ChangeDrinkByCoinflip` creates
  `WB_CoinFlip_C` @886.
- Original exe (sha256 `9c657b78...`): 0 occurrences of `Start CoinFlip`, `StartCoinFlip`,
  `WB_CoinFlip`; 20 `CoinFlip` strings (including `Bacchus.Event.CoinFlip.Start/Finish`,
  `Bacchus.MainGame.State.CoinFlip`, `CoinFlipWidgetClass`).
**Conclusion:** within shipped packages + exe there is no static external caller of
`GA_MainGameState_BustPlayer.Start CoinFlip`; the host models the `Start CoinFlip@3275`
action directly on entry (show `WB_CoinFlip_C`, bind OnPressed) as a54 D3 already noted.
Whether a live original run reaches that wrapper via a dynamic/delegate/UMG path cannot be
proven from assets + exe alone — remains BLOCKED on console/live capture (non-blocking for
host acceptance; no observed contradiction).

### 4. Mutation audit of F3/F4/F5 regression tests (38 mutants: 32 killed, 6 survived)
Script: `tools/parity/fix12b_agent7_mutation_audit.py`; each mutant is a one-hunk source
change in `work/wt_a7_head/src/gameplay/main_game_session.cpp` or `scoring.cpp`, rebuilt
with `cmake --build work/build_a7_exact --target <test target> -j 6`, test exe executed,
file restored; final worktree clean at `1ea063f7`.
Raw: `mutation_audit_result.json` (123,818 B, sha256
`4adc1787f6db735a7d27dfe0ed54cd92cd8205ddf0a28207d53f443e60590abd`, run on
`40c8da8b` + duplicate-test removal, whose `src/` is byte-identical to `1ea063f7`).
One first-run `BUILD_ERROR` (`F3_t25_wrong_target`) was a bug in my mutant definition
(`StateIndex::SearchMode` is not a member of the enum); corrected to `StateIndex::DrawCard`
and re-run on clean `1ea063f7`:
`mutation_audit_f3t25_fix.json` → **KILLED** (fails `BustPlayer` T25 target
`ChoiseSkillItem` checks). Combined valid total: **38 mutants, 32 KILLED, 6 SURVIVED, 0 BUILD_ERROR**.

Killed mutants cover every core F3/F4/F5 branch: F3 OnFailed/OnAborted/LP0-async/RemainLife
key+value/coin-delay same tick/coin widget/coin invert/T24 flags/T25 target/T25 DoOnce-free
paths/re-read GetLP; F4 OnCompleted/OnFailed/OnAborted `K2_EndAbility@368`; GameOver
OnFailed/OnAborted/choice gates/skip/skip snapshot/pause condition/pause never finishes/
skip_available reset/challenge branch/AddBattleXP/AsyncSaveData/IsLevelUpOnly/choice_shown/
retry/title/start_new_game inversion; scoring `S_initial_old_zero` (old==new).

Survivors (none is a wrong-behavior finding; assessed against host reachability):
| Mutant | What was removed | Assessment |
| --- | --- | --- |
| `F3_bust_doonce_removed` | `if (bust_done_)` guard in `bust()` (Bust DoOnce @567..@837) | **Unreachable/equivalent under host:** `bust()` is called only from `on_finish` (line 2187), and `phase_ = Phase::Finished` at 2178 plus `update` WaitingDelay gate prevent a second call. Guard is kept for original fidelity; no host path can hit it. |
| `G_oneshot_removed` | `if (flow->script_flow_done) return;` in `on_done` | **Defensive, equivalent under current runner:** `StoryScriptRunner`/`FailingScriptRunner` invoke exactly one of OnCompleted/OnAborted/OnFailed per run, so `on_done` runs once. Not reachable today; would need a double-callback runner to test. |
| `G_script_gate_removed` | `!flow->script_flow_done` gate in `handle_game_event` | **Trace-level test gap (behavior unchanged):** before completion `skip_available=false`, `finished=false`, so SkipGrowth now records `growth_skip_ignored` (still consumed, no transition), and Retry/Title still fall through because `choice_shown=false`. Existing tests assert only absence of `wb_gameover_create`/`finish_update` before completion, not absence of the early ignored trace. Optional follow-up: add `DG_CHECK(!trace_has(ctx,"growth_skip_ignored"))` (or PassThrough check) before completion. |
| `G_skip_available_guard_removed` | `!flow->skip_available` term (keeps `finished`) | **Near-equivalent under host invariants:** in every reachable state after script completion, either `finished` is true (growth failed or finished) or `skip_available` is true (paused window set at 2905 before pause); trace detail prints the real field values, so challenge-branch assertions still match. Defense-in-depth only. |
| `G_skip_finished_guard_only` | `flow->finished` term (keeps `!skip_available`) | **Near-equivalent under host invariants:** `finish_growth` clears `skip_available=false` at 2949 and failure sets `finished=true`; a second SkipGrowth is still rejected with `growth_finished=true` in the recorded detail. Defense-in-depth only. |
| `G_pause_anchor_removed` | `flow->started_tick = sm.tick_index()` at completion | **Behavior-neutral under pump-between-steps host ordering** (owner/a21/a58 already stated this): completion happens in `pump()` after the tick's update, so the next update tick is `> entry tick` and finishes either way; the anchor only matters if `update()` runs in the same tick as a deferred completion callback. No test covers that ordering; defensive hardening, correctly documented as such by the owner. |

### 5. Residuals / BLOCKED (unchanged from a54/a58/owner report)
- **BLOCKED (console/live capture needed):** a54 D1 `RandomBool` bit-selection equivalence
  vs original RNG; D2 `Shuffle(false)`/`RestartGlassLoop` trace-only; D3 external
  `Start CoinFlip@3275` trigger identity (see section 3); D4/D5 invalid task-handle
  guards; D6 input accepted after `K2_EndAbility@368` (UE ability-end delegate lifetime).
- **Documented test-only:** `challenge_choice_only` has no production writer (mirror of
  `WB_GameOver_C+0x341` written by `SetupChallengeGameOver@561`); challenge-state wiring is
  outside fix12b.
- **Accepted from a45/a58 evidence (not re-disassembled by a7):** `growth_is_level_up_only`
  is NOT an upstream wiring gap — `ShowGrowthScreen`/`ShowLevelUp` call `SetLevelUpOnly` on
  fresh command-owned `WB_GameOver_C` instances; GameOver `@508` widget has CDO `+0x328=0`,
  so do not wire `ShowLevelUp` into `ctx.growth_is_level_up_only`. Owner report updated.
- **Out of scope:** F2 T26 (`PopCoin@5828` double-award) per a42.

## Changes

Helper branch `agent-7/help-fix12b` (off `origin/main` `71435aa6`); no candidate source or
owner file modified:
- `tools/parity/fix12b_agent7_original_kismet_checks.py` — independent original-bytecode
  Kismet checker (152+15+18+8 = 193 checks).
- `tools/parity/fix12b_agent7_mutation_audit.py` — 38-mutant regression-test audit script
  (corrected `F3_t25_wrong_target` mutant = `StateIndex::DrawCard`; records head/dirty
  state; `--dry-run` validates uniqueness).
- `reports/evidence/fix12b/agent-7/original_kismet_checks_a7.json` (106,601 B, sha256
  `25218aea...`).
- `reports/evidence/fix12b/agent-7/exact_head_verification_summary_a7.json` (12,100 B,
  sha256 `bfd74c97...`).
- `reports/evidence/fix12b/agent-7/mutation_audit_result.json` +
  `mutation_audit_f3t25_fix.json`.
- `reports/evidence/fix12b/agent-7/coinflip_scan_summary_a7.json` (exe/package scan
  summary, sha256 `2821afd7...`), `coinflip_scan_refs_a7.json` (scan-refs JSON, sha256
  `1d6e75b7...`).
- `reports/evidence/fix12b/agent-7/exact_head_build_failure.txt` and
  `exact_head_duplicate_test_block.patch` (40c8da8b blocker evidence).
- `reports/helpers/fix12b-agent-7.md` (this report).

## Verification

Environment: Windows RDP agent-7, g++ 14.2.0 (MinGW-Builds x86_64-posix-seh-rev2), cmake
3.31.6, ninja 1.13.2, Python 3.12.10, dotnet 11.0.101, git 2.56.1.windows.2. Original cache
`C:\dgps4-cache\original` (exe sha256 `9c657b78...`).

Commands and observed results on clean `work/wt_a7_head` @ `1ea063f7` (build
`work/build_a7_exact`, after `cmake --build work/build_a7_exact -j 6` → rc=0 and no-op
recheck `ninja: no work to do`):

```text
ctest --test-dir work\build_a7_exact --output-on-failure -j 6
  -> 100% tests passed, 0 tests failed out of 201 (rc=0)
work\build_a7_exact\bin\dg_gameplay_session_tests.exe        -> Summary: 53/53 tests passed, 0 failed checks (rc=0)
work\build_a7_exact\bin\dg_scoring_tests.exe                 -> Summary: 18/18 tests passed, 0 failed checks (rc=0)
work\build_a7_exact\bin\dg_gameplay_session_trace.exe full_round
  -> entries=597 ticks=153 hash=d4693f732f73531a; LF-normalized file sha256 162868c6aa1799742baa4dbeb8f8048dc503aab3677f6fff164ceae44257bc8c; byte-identical to committed analysis/gameplay/r15_full_round_trace.txt
... full_round --seed 12345                                    -> hash=d0bde3b8aeb579cc
dg_playthrough.exe --repo-root work\wt_a7_head --out ... --trace ... --summary ...
  -> ok=1 records=769 body_records=767 final_tick=2795 final_screen=load sha256=a419bbc5c4e0046e30c4cab21078041a25fc5af0b9642301750ffc682f8e8dd7 (106,311 B, byte-identical to committed)
p20_trace_tool.py validate / check-golden                      -> PASS / PASS
p20_agent47_scoring_flow_audit.py                              -> checks passed: 79/79 RESULT: PASS
p20_agent21_reference_flow/run_reference_flow.py --runs 2 ...  -> records=817 bytes=146282 sha256=6c3473508a39fdd9eaa91c5a23838f7bbf27089fee054db6d5c7307edb670125 deterministic=true checks=63 passed; evidence JSON equals committed p20_agent21_reference_flow_evidence.json
p20_agent9_host_integration_check.py                           -> PASS checks=10 failed=[] trace_sha256=a419bbc5...
p20_agent31_acceptance.py run --runs 2                         -> PASS; traces identical=True sha256=[a419bbc5..., a419bbc5...]
tools\gameplay\fix12_lifecycle_probe\run_probe.ps1             -> PROBE_RC=0, PASS 61 / FAIL 0; JSON 31,950 B sha256=69ce2103b860bd95dd74a01697e77ee0444be238277c1e6f06d879da8572d711 (byte-identical to owner evidence)
tools\gameplay\fix12_f5_evidence_audit.py                      -> TOTAL 154/154 passed, 0 failed; VERDICT PASS; JSON 1,982 B sha256=01952e64310bba52c24dc2cc78ad6bb2147bd2bba51951d5ffc2c874582f7537
tools\parity\fix12_agent54_bust_player_cfg.py (committed probe) -> witnesses=27/27 invariants=20/20 digest=791a876ce1183e4f190ce40712861956fcc84664bf997e77518295e96ca8117c ALL PASS
  (same tool on my fresh raw probe: witnesses=27/27 invariants=19/20; only INV-01-probe-pins fails because the raw probe carries no pinned-hash metadata)
python -m unittest discover -s tests/parity -p "test_fix12*.py" -> Ran 28 tests OK
DG_P20_21_BUILD_DIR=... python -m unittest discover -s tests/parity -p "test_p20*.py" -> Ran 150 tests OK (skipped=1)
repo\tools\parity\fix12b_agent7_original_kismet_checks.py --state-probe work\a7_fix12b\fresh_state_probe.json --gauge-probe work\a7_fix12b\fresh_gauge_probe.json --out ...
  -> statements=152 wrappers=15 routing=18 provenance=8 -> 193/193 passed, 0 failed; 106,601 B sha256=25218aea55e34097fc8e27c1d6b2a8442e169b0b1e8cdeb9adf3161abc3b0c08
```

Fresh original-cache probes on this RDP (reproduced independently with the .NET
`state_probe` tool built at `work\a7_probe_tool\StateProbe.dll`):
- `fresh_state_probe.json`: 668,996 B sha256 `c264f49a15ead9d09f1f466b89c5d71ae4a90159835b866fbcaf7bfed6c5c2ed` (9 assets).
- `fresh_gauge_probe.json`: 171,259 B sha256 `d696a9418054827ff7844ea1a79e3f49df556eaca726d8600661dcc5bb719550`.
- Both byte-identical to the probes used by a21/a23/a39, so the committed Kismet evidence
  reflects the original shipping assets, not port output.

Mutation audit commands:
```text
python -X utf8 work\a7_fix12b\mutation_audit.py --out work\a7_fix12b\mutation_audit_result.json
  -> 38 mutants validated; combined 32 KILLED / 6 SURVIVED / 0 BUILD_ERROR after corrected F3_t25_wrong_target
python -X utf8 repo\tools\parity\fix12b_agent7_mutation_audit.py --worktree C:/dgps4-a7/work/wt_a7_head --build-dir C:/dgps4-a7/work/build_a7_exact --only F3_t25_wrong_target --out work\a7_fix12b\mutation_audit_f3t25_fix.json
  -> F3_t25_wrong_target: KILLED (15.3s build, 0.1s test, rc=1); head=1ea063f7 worktree dirty=[]
```
After the audit, worktree was force-checked out at `1ea063f7`, rebuilt clean rc=0 and
verified no-op; `git -C work\wt_a7_head status --porcelain` is empty.

Reproduce the original-asset Kismet audit from `repo`:
```powershell
python -X utf8 tools\parity\fix12b_agent7_original_kismet_checks.py `
  --state-probe <fresh_state_probe.json> --gauge-probe <fresh_gauge_probe.json> --out <out.json>
```

## Handoff / Next steps

- **For integrator a20:** merge/cherry-pick `origin/agent-13/fix12b` up to **`1ea063f7`**
  (which contains `15b513af` + `40c8da8b` + duplicate-test removal and the a45 report
  correction). Do **not** merge `40c8da8b` as-is — it does not compile.
- **Non-blocking test hardening (optional, for owner/next helper):** add a check that
  SkipGrowth pushed before `CS_Battle_GameOver` completes leaves no `growth_skip_ignored`
  trace (kills `G_script_gate_removed`); optionally a double-callback runner test for the
  one-shot guard and a same-tick completion/update test for the pause anchor. Current
  behavior is correct under the implemented host ordering; these mutants are defensive
  guards, not observed defects.
- **Remaining BLOCKED items** require a PS4/live-original capture: a54 D1–D6 especially D3
  external `Start CoinFlip@3275` trigger identity (static packages/exe scanned here show no
  caller). F2 T26 stays out of fix12b scope.
- **Peer confirmations:** a39, a31, a22, a44, a54, a58 independently reported the same
  `40c8da8b` duplicate-test blocker; owner fixed it at `1ea063f7`, re-verified here from
  scratch and on clean exact-head.
