# fix12 helper agent-24 — independent verification of owner final `af2ddd78` + original-vs-port findings

## Summary

Helper delivery for board task `fix12` (final integration). I independently verified
owner final tree `origin/agent-20/fix12` @
`af2ddd78458ae5eb3d7feb75f4518c10e05eeb44` in a clean detached worktree
(`C:\dgps4-a24\work\fix12_a24\final`) with a fresh MinGW/Ninja Release build
(`build_final`, 673/673 targets) and fresh `ctest` (**205/205 passed, 0 failed**,
21.42 s). All owner-reported host gates/artifacts reproduce exactly: session tests
**69/69**, pin-consistency audit **PASS** (40 pins, 0 stale; r15 `598/153/84d8b725fc947348`
+ seed12345 `598/153/e8295db5d337a882`; p20 `770/768/106429 B/a079ce1b...` deterministic;
`--refresh` no-op), reference flow `818 records/146463 B/e11f4bbe...` (63 checks),
full parity Python discovery **407 tests OK (skipped=4)**, par03 boundary **171/171 +
7/7 probes BOUNDARY_PASS**, par03 independent exe audit **216/216**, p07 **OVERALL PASS
(476/476 vectors)**, a57 overkill exe audit **8/8** + branch audit **17/17**, a9
save/load **26/26**, p20 agent47 **79/79**, agent9 **10/10**, agent35 **PASS**, and
agent31 **PASS** after fixing a PowerShell argv-quoting harness issue. Remote owner
head was still `af2ddd78` (no newer commit; no `done/fix12` ref).

This is **not a rubber-stamp pass**. I found one real original-vs-port semantic
mismatch on an untraced path, plus pin-tool coverage and stale-comment residuals:

1. **OPEN mismatch (medium severity, confirmed by original-exe disassembly + host
   probe):** production scoring adapters hardcode `playerStatus.byte_0x120 = 0`
   (`src/gameplay/scoring.cpp:1887`, `:2152`), so when player and Fam bust on the
   same Cheer drink (`BustBoth`) the port reports `FamOverkill=true` and awards the
   overkill coin bonus. Probe on owner final: player `17/14` busted, Fam `17/6`
   (`excess=11>=10`) -> port `overkill=true`, BustBoth `victory_coin base=123
   coins=123`; original `IsFamOverkill 0x144df26b0` reads
   `playerStatus=[MS+0xb0]->+0x340`, rejects when `byte[+0x120]!=0` (bar rules set
   that byte on player bust), and `CalcVictoryCoinReward 0x144ded2b0` only adds
   `OverkillCoinPerAlcohol*excess` when `IsFamOverkill` returns true (call
   `0x144ded350`). Original-logic reward for that state is `2*34=68`, not
   `68+5*11=123` (**+55 coin divergence**). Committed r15/p20 traces do not hit a
   simultaneous player+Fam bust, so all existing pins remain valid; this is still a
   real divergence that should not be silently parked.
2. **Pin-refresh coverage gap (tooling, no currently stale artifact):** agent-29's
   helper upgrade (`origin/agent-29/help-fix12` @ `4377fd89`, not an ancestor of
   owner final or main) adds `save_tick_delta`/`load_tick_delta` pins,
   `refresh_reference_flow`, and `verify_reference_flow_evidence`. Owner tool keeps
   only 5 advisory reference-flow pin checks and `--refresh` does not regenerate
   reference-flow pins/evidence. Current reference-flow artifacts match my fresh
   run/evidence hash, so nothing is stale right now, but refresh automation is
   incomplete vs a29.
3. **Stale historical literals (minor, comments/docs only):** e.g.
   `tests/ps4_app/test_runtime_real_flow.cpp:377` cites `597 / a6ce4727d645f155`
   while line 384 asserts 598; several tests/tools/docs still mention old hashes.
   Owner `LEGACY_HASHES` omits `a6ce4727d645f155`, so its legacy scan reports only
   10 hits and misses these. No test/audit fails on them.
4. **Residual blockers/overclaims check:** owner report honestly keeps
   `B_RUNTIME_CAPTURE`, `B_BP_BYTECODE`, `B_RETRY_OPTION_BYTES`, `B_SHOW_GROWTH_LEFT`
   and **PS4 hardware 0/12** blocked/PENDING; all statements above are host/static
   only, no console or live-original PASS is claimed. Earlier preview-merge failures
   (#139 LP=0, #188 hardcoded hash) are resolved in this final tree (both ctest cases
   pass fresh).

**Recommendation:** host-side final integration is reproducible and internally
consistent, but do not close as fully faithful while item 1 is open. Owner should
apply a small tracked fix (below) with a regression test and, if needed, rerun the
single pin regeneration; port a29's refresh-tool coverage if time allows; fix the
stale comments. Board closure remains owner agent-20's step.

## Findings

### 1. Owner final host gates reproduce on a fresh build

- Owner tree `af2ddd78` (`git show --stat`: report-only commit on top of `5cb71c28`;
  `5cb71c28` merges `fix12a` report/evidence on `628b8e40`). Remote head matched
  `af2ddd78`; no later commit.
- Build: fresh CMake/Ninja Release, 673 targets rc=0; `ctest` 205/205, 0 failed,
  21.42 s (including `#139 gameplay.session_controller` and
  `#188 dg_ps4_runtime_flow_tests`).
- Session suite: `69/69 tests passed, 0 failed checks`.
- Pin audit: `verdict=PASS`; 40 pins 0 stale; r15/p20/golden artifacts OK;
  `--refresh` rc=0 with artifact bytes unchanged and clean worktree.
  Key values: r15 seed20261229 `598 entries/153 ticks/hash 84d8b725fc947348`,
  37,580 B, sha256 `4417b1ab...ec2`; seed12345 `598/153/e8295db5d337a882`,
  37,580 B, sha256 `d59f5e2c...a9b`; p20 `770 records/768 body/106,429 B`,
  sha256 `a079ce1b51189c0b977fe4e5133f6faf527a3a66a65227db30c38b8b19928f77`,
  final_tick 2795, deterministic; counters `session_entries=598, session_ticks=153,
  session_trace_hash=84d8b725fc947348, script_executions=56,
  script_commands_executed=974, audio_cue_records=13 (bgm 4, one-shot 9, scripts 4)`.
- Fresh raw r15 captured via Python subprocess stdout (no PowerShell UTF-16):
  seed20261229 = 37,580 bytes, 602 LF, 0 CR, sha256 `4417b1ab...ec2`, byte-identical
  to committed trace; seed12345 = 37,580 bytes, sha256 `d59f5e2c...a9b`.
- p20: two fresh `dg_playthrough.exe` runs byte-identical to committed trace;
  `p20_trace_tool.py` validate/determinism/check-golden PASS; `run_parity.py validate`
  VALID; agent47 scoring audit 79/79 PASS; agent9 host integration 10/10 PASS;
  agent35 acceptance audit verdict PASS; AV cue table sha256
  `5c38fa85d3e4673ab0ca9f325ae587b1425e187e7822a691fd504bc08efff052` (25,213 B).
  agent31 acceptance: PowerShell `--runner-cmd` quoting failed (`rc=2`, invalid JSON
  argv in harness only); corrected Python subprocess invocation -> rc=0,
  `pass=True`, 2 runs, both traces 106,429 B sha `a079ce1b...`.
- Original-exe/static gates: par03 boundary `BOUNDARY_PASS` (171 vectors, 178 checks,
  171/171 boundary, 7/7 defect probes, 0 open); par03 independent exe audit 216/216
  PASS; p07 validate `--exe` OVERALL PASS (476/476 vectors, dossier 30/30
  resolved=18 partial=12 blocked=0, constants 111/111, fingerprints 88/88 +
  data_checks 14/14); a57 overkill exe audit 8/8 PASS and branch audit 17/17 PASS;
  a9 save/load F2/F7 audit 26/26 PASS.
- Reference flow: fresh run `818 records, 146,463 B, sha256 e11f4bbe...0219, runs=2
  deterministic=true, checks 63 passed`; fresh evidence sha256
  `00012d1f...ec5` equals committed 7,960 B evidence; unit test 16 OK; full parity
  unittest discovery `Ran 407 tests in 147.615s OK (skipped=4)`.
- Artifact hashes: r15 trace `4417b1ab...ec2`; p20 trace `a079ce1b...f77`;
  p20 golden 2,624 B `7e396fa501613d6c7bd70723d2026c204c309f67a7c47ab559c87c05d5f3e107`;
  ref-flow evidence 7,960 B `00012d1f...ec5`; AV cue table 25,213 B `5c38fa85...f052`.
  Full log summary: `reports/evidence/fix12/agent-24/final_verification_summary.txt`.

### 2. OPEN semantic mismatch — `playerStatus.byte_0x120` hardcoded 0 in production scoring

**Original evidence (owner exe sha256 `9c657b78...5aa082`, 151,393,064 B):**

- `IsFamOverkill 0x144df26b0` (capstone re-disassembly by this helper, saved in
  `original_overkill_coin_audit.txt`): reads Fam status `[MS+0xb8]->[+0x340]` and
  player status `[MS+0xb0]->[+0x340]`; sets `dl=1` when
  `byte[playerStatus+0x120] != 0` (`0x144df273c..0x144df2745`) and rejects when
  `dl!=0` (`0x144df2763 test dl,dl; 0x144df2765 jne fail`). Margin = `max(1,rule+0xec)`
  or default 10 when rule null (`0x144df2701..0x144df271f`); accepts only
  `excess >= margin` and player byte 0.
- `CalcVictoryCoinReward 0x144ded2b0` calls `IsFamOverkill` at `0x144ded350` with the
  subsystem pointer; if true it adds `(rule?max(rule+0xf0,0):5) * excess`
  (`0x144ded359..0x144ded397`) on top of `mult * (playerAlc+famAlc)`
  (`0x144ded343..0x144ded349`); if false it uses base only (`0x144ded3a1..`).
- Recovered bar rules (`analysis/gameplay/bar_rules_recovered.json` U06/U21):
  `IsBusted: byte[+0x120]!=0`, and `Drink apply 0x144dab010 ... busted = !bustSkip
  && new >= max`; U21 formula explicitly `!playerStatus.busted`, pseudocode
  `byte[playerStatus+0x120]==0`.
- Recovered vectors (`analysis/gameplay/scoring_vectors.json`):
  `H9_U10_007_overkill_status_byte_nonzero` expects `is_fam_overkill=false` with
  `byte_0x120=1`; `H7_U08_006_victory_reward_overkill_blocked_by_status` expects
  `overkill=false, base=140, reward=140` (not 240 with +5*20 bonus) when
  `byte_0x120=1`.

**Port evidence (owner final `af2ddd78`):**

- `src/gameplay/scoring.cpp:1887` (`evaluate_victory_coin_reward`) and
  `src/gameplay/scoring.cpp:2152` (`evaluate_overkill`) both construct
  `status_obj["byte_0x120"] = 0.0` unconditionally.
- `src/gameplay/main_game_session.cpp:2203` calls `evaluate_overkill` during Cheer
  before `player_busted` is derived from `player_app.outcome` at lines `2242-2248`.
  `evaluate_session_victory_coin` (`:2523`) passes `ctx.battle_alcohol_score` and
  `ctx.overkill_excess` into the same hardcoded-status adapter.
- Host probe (source + output in `probe_overkill_simultaneous_bust.txt`): set
  player=8, Fam=8, both drink 40 in Cheer -> both bust (`17/14`, `17/6`), port output:
  `busted_select|Cheer|isBustedPlayer=true isBustedBartender=true`,
  `overkill|Cheer|player=17/14 fam=17/6 excess=11 margin=10 overkill=true alcohol_score=34`,
  `victory_coin|BustBoth|base=123 coins=123`, `add_coin|BustBoth|amount=123 coin=5->128`.
- Arithmetic: original player busted => `byte_0x120=1` => overkill blocked, base
  `2*(17+17)=68`; port hardcoded 0 => overkill true, `2*34 + 5*(17-6)=68+55=123`.
  Difference **+55 coins** on the BustBoth `AddCoinBattleWin -> CalcVictoryCoinReward
  -> AddCoin` path (which the decoded script runs on owner final too).
- Committed traces do not exercise simultaneous player+Fam bust: r15 seed20261229
  tick 20 has `overkill=true` with `isBustedPlayer=false` (BustBartender) and ticks
  26/152 have `isBustedPlayer=true` with `fam=2/6 excess=0`; p20 committed trace has
  **0** `BustBoth` rows, its only `overkill=true` is tick 2590 with
  `isBustedPlayer=false` (BustBartender). Therefore verified pins are not invalidated,
  but any playthrough reaching simultaneous bust (or a future turn after a player
  bust if `byte_0x120` persists before glass restart) would diverge in trace witness,
  `FamOverkill` condition result, and coin reward.

**Suggested fix (not applied here to keep this branch review-only):**

- Compute `player_busted = is_bust_outcome(player_app.outcome)` right after the
  player drink apply (before overkill evaluation), set a session field/status byte
  (e.g. `ctx.player_status_busted` or pass explicit bool), and thread it into
  `evaluate_overkill(..., bool player_busted)` and `VictoryCoinInput` /
  `evaluate_victory_coin_reward` so both adapters set `byte_0x120 = player_busted ? 1 : 0`
  instead of `0`. Check all callers (tests/tools) and add a regression test matching
  the probe: simultaneous bust -> `overkill=false`, `overkill_excess=0`, BustBoth
  victory_coin `base=68 coins=68`, while existing BustBartender overkill tests stay
  `overkill=true` (r15 tick20 / p20 tick2590). Re-run pin audit/refresh afterwards;
  existing r15/p20 traces likely stay byte-identical, but verify rather than assume.
- Runtime question left open (`B_RUNTIME_CAPTURE`): whether original clears
  `byte+0x120` after coin flip/save before a later turn's reward also needs live
  capture; current-turn BustBoth divergence is directly evidenced by static exe
  semantics + bar-rule state transition.

### 3. Pin-refresh tool coverage gap (a29 upgrade not merged)

- Owner `tools/parity/fix12_pin_consistency_audit.py` has 5 advisory
  `REFERENCE_FLOW_PINS` (entries/hash in `test_p20_agent21_reference_flow.py` and
  entries/hash/len in `run_reference_flow.py`; comment lines 156-157 "They are not
  rewritten here"), no `save_tick_delta`/`load_tick_delta` pins, and no
  `refresh_reference_flow_pins` / `reference_flow_build_ready` /
  `verify_reference_flow_evidence` / `refresh_reference_flow`. `--refresh` therefore
  leaves reference-flow pins and evidence untouched.
- `origin/agent-29/help-fix12` @ `4377fd8996d79e1d3ecea2941f0862bc9b2decb0` (not an
  ancestor of owner final `af2ddd78` nor current `origin/main`) adds those functions
  and `ref.save_tick_delta`/`ref.load_tick_delta` pins; its report claims 40 pins +
  10 reference-flow pins and refreshed evidence. It was not merged into owner final.
- No current stale reference-flow artifact: my independent fresh run (63 checks)
  produced the exact committed evidence sha `00012d1f...ec5` and JSONL trace hash
  `e11f4bbe...0219`. So this is a refresh-automation/coverage gap, not an immediate
  stale value, and the owner should merge/port a29's tooling (or cherry-pick its
  refresh/verify additions) before calling the pin tooling final.

### 4. Stale historical comment/doc literals (minor)

Owner pin audit PASS covers all assertions, but comments/docs retain old values and
the owner legacy scan does not list the 597-era hash `a6ce4727d645f155`, so only 10
advisory hits are reported. Active non-failing examples (`stale_pin_literals.txt` has
full list): `tests/ps4_app/test_runtime_real_flow.cpp:377` (`597/a6ce...` next to a
598 assertion); `tests/gameplay/test_main_game_session_scenario.cpp:102`;
`tests/gameplay/test_fix12_agent20_r23_bridge.cpp:320,328,329`;
`tests/parity/test_p20_agent21_reference_flow.py:323` (explicit "was" history);
`tests/ps4_app/test_fix12_agent51_overkill_bridge.cpp:240,289`;
`tests/ps4_app/test_runtime_engine.cpp:203`;
`tools/parity/p20_agent47_scoring_flow_audit.py:25,27,80`;
`docs/parity_playthrough.md:26` (`571eb369dfbe3c52`). Intentional stale fixtures live
in `tests/parity/test_fix12_pin_consistency_audit.py` and `LEGACY_HASHES`. No host
test fails because of these.

### 5. Blockers and owner-report overclaim check

- Owner report labels F1/F4/F5/F7/F8/P03-C as host FIXED and explicitly keeps:
  `B_RUNTIME_CAPTURE` (no live original-game/PS4 capture; covers a54 RandomBool
  stream/seed equivalence, D3 external Start CoinFlip trigger, F2 double-award timing),
  `B_BP_BYTECODE` (remaining K2/Blueprint bytecode details, H10/U14 helpers, live
  audio/presentation forwarding), `B_RETRY_OPTION_BYTES` (live per-result byte state),
  `B_SHOW_GROWTH_LEFT` (slot-84 thunk undecoded; `ShowGrowthScreen` unhandled), plus
  **PS4 hardware 0/12** (zero console acceptance rows), Ending_02 optional a17 slice,
  collapsed WB_Ending_Kari Delay/WaitNext timing. I found no overclaim of console or
  live-runtime PASS in owner report; my checks are likewise host/static only.
- Earlier preview-merge failures (#139 LP=0, #188 hardcoded real-flow hash) were from
  an earlier preview tree; both pass on final `af2ddd78` fresh ctest. Report as
  resolved preview intel, not a defect in the delivered tree.

## Changes

- Branch `agent-24/help-fix12` continued from prior helper head `d228ccf6` (prior p16
  parity rounds retained in history and under `reports/evidence/fix12/agent-24/r2/`;
  this delivery replaces `reports/helpers/fix12-agent-24.md` with the final-review
  report). No production code, owner tree, original game files or secrets were
  modified/committed.
- Added evidence:
  - `reports/evidence/fix12/agent-24/final_verification_summary.txt` — commands,
    counts, hashes, tool versions from independent fresh build/checks.
  - `reports/evidence/fix12/agent-24/probe_overkill_simultaneous_bust.txt` — probe
    source + observed output on owner final libs.
  - `reports/evidence/fix12/agent-24/original_overkill_coin_audit.txt` — original-exe
    capstone disassembly (`0x144df26b0`, `0x144ded350..`), recovered bar-rule/vector
    citations, port code lines, arithmetic.
  - `reports/evidence/fix12/agent-24/stale_pin_literals.txt` — active stale literal
    list and owner-vs-a29 pin-tool coverage comparison.

## Verification

Environment: Windows host, CMake 3.31.6, Ninja 1.13.2, MinGW g++ 14.2.0, Python
3.12.10, capstone 5.0.7, pefile 2024.8.26. Original exe sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, 151,393,064 B,
image base `0x140000000`.

1. Clean detached worktree at `af2ddd78`; configure/build:
   `cmake -S final -B build_final -G Ninja -DCMAKE_BUILD_TYPE=Release ...` then
   `ninja -C build_final` -> 673/673 targets, rc=0.
   `ctest --test-dir build_final -j 8 --output-on-failure` ->
   `100% tests passed, 0 tests failed out of 205`, 21.42 s.
2. `build_final\bin\dg_gameplay_session_tests.exe` -> `Summary: 69/69 tests passed,
   0 failed checks`.
3. `python -X utf8 tools\parity\fix12_pin_consistency_audit.py --repo-root final
   --build-dir build_final --json-out ...` -> `verdict=PASS`, 40 pins 0 stale,
   r15 seed20261229 `598/153/84d8b725fc947348` 37,580 B sha `4417b1ab...ec2`,
   seed12345 `598/153/e8295db5d337a882` 37,580 B sha `d59f5e2c...a9b`,
   p20 `770/768/106,429 B/a079ce1b...f77` final_tick 2795 deterministic=True,
   artifacts 3/3 OK. `--refresh` -> rc=0, `artifact content unchanged=True`,
   status clean.
4. Raw r15 subprocess capture (Python stdout, binary-safe): seed20261229 37,580 B,
   602 LF/0 CR, sha `4417b1ab...ec2`, `equal_committed True`; seed12345 37,580 B,
   sha `d59f5e2c...a9b`. (PowerShell redirect version was UTF-16 sized 76,366 B but
   line diff 0; Python check is authoritative for bytes/LF.)
5. p20: `dg_playthrough.exe` x2 -> both `ok=1 records=770 body_records=768
   final_tick=2795 final_screen=load sha256=a079ce1b...f77`; committed trace 106,429 B
   same sha. `p20_trace_tool.py validate/determinism/check-golden` PASS;
   `run_parity.py validate` VALID; agent47 79/79 PASS; agent9 checks=10 PASS;
   agent35 verdict PASS; AV cue table check OK sha `5c38fa85...f052` 25,213 B.
   agent31 corrected Python subprocess run: `PASS (p20 acceptance run, 2 runs)`,
   identical traces 106,429 B sha `a079ce1b...f77` both.
6. par03 boundary audit -> `vectors=171 checks=178 boundary=171/171 pass (0 fail)
   defect_probes_fixed=7/7 open=0 verdict=BOUNDARY_PASS`; par03 independent exe audit
   -> `checks=216 passed=216 failed=0 verdict=PASS`.
7. `p07_validate.py --exe <original>` -> vectors 476/476, dossier 30/30
   (resolved=18 partial=12 blocked=0), constants 111/111, fingerprints 88/88 +
   data_checks 14/14, `OVERALL PASS`.
8. a57 overkill exe audit -> 8/8 PASS (18,680 B JSON sha `b2f9ac0c...0b3`); branch
   audit -> 17/17 PASS (14,549 B JSON sha `53975593...629`).
9. a9 save/load audit -> `pass=1 checks=26/26 skipped=0 errors=0`.
10. Reference flow fresh: `records=818 bytes=146463 sha256=e11f4bbe...0219 runs=2
    deterministic=true checks=63 passed`; evidence sha `00012d1f...ec5` equals
    committed; unit test 16 OK; full parity discovery `Ran 407 tests in 147.615s
    OK (skipped=4)`.
11. Probe compile/run (against `build_final` libs) rc=0/0; output in
    `probe_overkill_simultaneous_bust.txt` shows BustBoth `overkill=true excess=11`
    and `victory_coin base=123 coins=123` (vs original-logic 68). Original-exe
    capstone re-disassembly of `0x144df26b0` and `0x144ded2b0` call site confirms
    player `byte[+0x120]!=0` blocks overkill/coin bonus.
12. Owner worktree status after all checks: clean (`status_after_all.txt` 0 lines).

## Handoff / Next steps

- **Owner a20 / integrator:** fix the `playerStatus.byte_0x120` adapter gap before
  final closure (compute player_busted immediately after player drink apply; thread
  bool into `evaluate_overkill` and `evaluate_victory_coin_reward`/`VictoryCoinInput`;
  set status byte 0/1; add simultaneous-bust regression test expecting
  `overkill=false`, `overkill_excess=0`, BustBoth `victory_coin base=68 coins=68`, and
  keep BustBartender overkill behavior; rerun pin audit/refresh and ctest).
- **Pin tooling:** merge/port agent-29's `4377fd89` refresh coverage
  (`ref.save_tick_delta`/`ref.load_tick_delta`, reference-flow pin/evidence refresh +
  verify) or cherry-pick those functions; add `a6ce4727d645f155` to `LEGACY_HASHES`
  and fix stale comments/docs listed in `stale_pin_literals.txt`.
- **Closure wording:** keep `B_RUNTIME_CAPTURE`, `B_BP_BYTECODE`,
  `B_RETRY_OPTION_BYTES`, `B_SHOW_GROWTH_LEFT`, Ending_02 optional slice, timing
  collapses and PS4 hardware 0/12 explicitly open; no PS4 or live-original PASS was
  verified by this helper (host/static evidence only).
- Helper deliverable on this branch is complete (report + evidence above); final
  merge/`done fix12` remains owner agent-20's board action.
