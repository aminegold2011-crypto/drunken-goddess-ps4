# fix12a — helper agent-1: T27 RestartMainGame actor-status reset fix + independent verification

## Summary

Independent helper review and verification of `fix12a` on the real recompile
tree `origin/agent-25/fix12a @ 91579662` plus helper agent-16's commit
`origin/agent-16/help-fix12a @ 1a51af47` (review base `1a51af47`; branch
`agent-1/help-fix12a` adds one commit on top).

One remaining real F1/T27 mismatch was found, reproduced, fixed and verified
against the original shipping executable:

- Original `RestartMainGame 0x144df5ed0` resets BOTH actor statuses
  (`[actor+0x340]`) before `StartGamePhase`: it clears the busted byte
  `[status+0x120] = 0` and calls `0x144dab010(status, 0, 0)`, which sets
  current alcohol `[status+0x124] = 0`, previous `[status+0x128] = 0`,
  pct `[status+0x130] = 0` and state byte `[status+0x1a0] = 0`.
- The port ran that restart on BustBoth T27 `CS_Battle_Draw` (`scoring.cpp`
  plan `runs_restart_main_game = true`) but carried the pre-restart
  `ctx.player_intoxication` / `ctx.fam_intoxication` (15/14 and 16/6 in the
  reproducing scenario), `last_player_busted` / `last_fam_busted`,
  `overkill_excess` and `battle_alcohol_score` into the restarted round.
  The next Cheer after a BustBoth draw therefore immediately busted again
  and fed stale IsOverkill/CalcVictoryCoinReward inputs instead of starting
  clean (original: Player/Fam 0/max, `+0x120 == 0`).
- Fixed in `BustBoth::execute_script_body` at the native `RestartMainGame`
  point, after decoded `CS_Battle_Draw` commands (which must price the coin
  from pre-restart inputs) and before the T27 `start_game_phase_restart`
  flag.

Independently reproduced on this RDP:

- Full host build + `ctest`: **205/205 passed**; `dg_gameplay_session_tests`
  **64/64** (includes new a1 regression test), `dg_scoring_tests` 18/18,
  `dg_event_runtime_tests` 96/0 failed, `dg_scoring_ui_tests` 11/11,
  `dg_scoring_ui_p16_agent29_tests` 10/10, bridge/overkill bridge tests PASS.
- a16 fix verified: `fix12a_agent16_overkill_busted_audit.py` **40/40**;
  original exe disassembly independently re-checked (`IsFamOverkill`
  `+0x120` gate, `CalcVictoryCoinReward` call/skip, drink apply
  `+0x120=1` at `0x144daa3a2`; safe path only clears `+0x121`, so the flag
  is sticky until an explicit reset).
- New a1 audit tool: **38/38 checks** (raw exe bytes/calls/branches + source
  + regression-test assertions).
- Pin audit: **PASS**, 40 pins checked, 0 stale; r15 full_round
  `598 entries / 153 ticks / 84d8b725fc947348`, seed 12345
  `598 / e8295db5d337a882`, p20 `770 records / sha256 a079ce1b...` — all
  unchanged by the fix.
- With the original UE5 core now present locally, all original-exe audits
  the owner could only run `--skip-exe` were re-run with the real exe and
  pass: a52 polarity/bridge **42/42**, a53 polarity **36/36**, a56 restart
  audit **26/26**, `fix12_script_command_spec` **81 script + 7 exe**,
  `fix12_condition_default_probe` **11 offline + 7 exe** (exe sha256
  `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`
  match).
- Other owner/helper audits re-run: a6 **93/93**, a9 **26/26**, a19
  **7 checks / 0 mismatches** (trace hash `84d8b725fc947348`), a28
  **45/45**, a57 **17/17 PASS**, p20 scoring flow **79/79 PASS**, parity
  unittest discover **407 tests OK (skipped=4)** after installing capstone.

Limits kept honest: host-only verification; PS4 console/live capture is
**BLOCKED**; original-Kismet state probe was **not re-run** because the local
`C:\dgps4-cache\original` fetch contains the UE5 core + shipping exe but no
shipping `Content/Paks` assets (a47's committed probe digest 22/22 remains
the Kismet evidence); script-vs-state double-award remains **BLOCKED** on
live capture as documented in `award_victory_coin`.

## Findings

1. **Confirmed remaining F1/T27 defect (fixed here): T27 `RestartMainGame`
   did not reset actor alcohol / bust flags.**
   Original exe evidence (sha256
   `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
   image base `0x140000000`), disassembly saved under
   `reports/evidence/fix12a/agent-1/dis_restartmaingame_144df5ed0.txt`,
   `dis_statushydrate_144dab010.txt`,
   `dis_drinkapply_bustflag_144daa350.txt`:
   - `RestartMainGame 0x144df5ed0`: `0x144df5ed6 cmp byte [rcx+0x58],0; je`,
     `0x144df5ee3 cmp byte [rcx+0x458],0; jne`, `0x144df5ef8
     mov byte [rcx+0x459],1`, `0x144df5eff call qword [rax+0x2f8]`
     (EndGamePhase).
   - `0x144df5f05` stores the two actor pointers `[rdi+0xb0]` and
     `[rdi+0xb8]` into `[rsp+0x20]`/`[rsp+0x28]`. The loop
     `0x144df5f22..0x144df5f5a` loads `status = [actor+0x340]` (skip if
     either null), executes `0x144df5f36 c6 80 20 01 00 00 00
     mov byte [rax+0x120],0`, `0x144df5f3d xor r8d,r8d`, `0x144df5f47
     xor edx,edx`, `0x144df5f49 e8 c2 50 fb ff call 0x144dab010`, then
     `add rbx,8; lea rax,[rsp+0x30]; cmp rbx,rax; jne 0x144df5f22` — so
     BOTH actors are reset.
   - `0x144dab010(status, edx=0, r8b=0)`: `0x144dab016 mov eax,[rcx+0x124]`
     -> prev `[rcx+0x128]`; `xor eax,eax; test edx,edx; cmovg eax,edx;
     mov [rcx+0x124],eax` => current 0; `test r8b,r8b; jne; mov
     [rcx+0x128],eax` => prev 0; max `[rcx+0x12c] <= 0` -> `0x144dab08d
     xorps xmm0,xmm0; movss [rbx+0x130],xmm0; mov byte [rbx+0x1a0],0`.
   - Drink apply `0x144daa389..0x144daa3a2` sets `byte [rsi+0x120]=1`
     when current `[rsi+0x124] >= max [rsi+0x12c]`; the safe branch
     `0x144daa46a` clears only `0x121(%rsi)`, not `+0x120`, so `+0x120` is
     sticky until an explicit reset such as RestartMainGame.
   - Port state before fix: on `1a51af47`, `git grep` showed
     `player_intoxication`/`fam_intoxication` written only in Cheer,
     fam-rule activation and test setup; `last_player_busted` only in
     Cheer; `overkill_excess` only in Cheer. The T27 restart branch in
     `BustBoth::execute_script_body` only cleared glass slots and set
     `start_game_phase_restart = true`; `StartState` restart branch only
     skipped round/level refresh. The pre-fix test
     `r15_cheer_bust_routing_bartender_and_both` even asserted
     `ctx.player_intoxication == 17` / `ctx.fam_intoxication == 17` and
     `last_player_busted`/`last_fam_busted` true **after** T27 had already
     returned to `PlayDrinkToBoard`, directly exposing the carryover.
   - Reproduction before expectation update: after applying only the source
     fix, that test failed 4 checks (`ctx.last_player_busted`,
     `ctx.last_fam_busted`, `player_intoxication == 17 (got 0)`,
     `fam_intoxication == 17 (got 0)`), confirming the old assertions pinned
     the pre-restart values on the restarted context.
   - Behavioral impact pinned by the new regression test: after BustBoth
     (Player 14/14 +1 = 15/14 bust; Fam 15/6 +1 = 16/6, excess 10,
     coin 62 with IsFamOverkill suppressed by `+0x120=1`), the next Cheer
     with Rule 0 drink 10 must start from 0/14 and 0/6 -> 1/14 and 1/6
     (`cheer_safe`, `battle_alcohol_score=2`), not from the carried-over
     15/14 and 16/6 which would immediately bust both again (16/14, 17/6).

2. **a16 `IsFamOverkill` player-busted fix is valid and complete for its
   scope.** Re-ran `tools/gameplay/fix12a_agent16_overkill_busted_audit.py`
   -> 40/40 (raw bytes, call targets, branch targets, 11 vectors, source
   assertions). Disassembly independently matches the a16 report: `+0x120`
   check at `0x144df273c`; `CalcVictoryCoinReward` calls `IsFamOverkill` at
   `0x144df350` and skips the overkill term at `0x144ded357 je 0x144ded3a1`.
   Drink apply `0x144daa3a2` sets `+0x120=1` when `current >= max`
   (`0x144daa389..0x144daa395`). Cheer publishes
   `ctx.last_player_busted` before `evaluate_overkill`/observer, and
   `evaluate_session_victory_coin` / `RuntimeEngine` / `apply_fam_overkill`
   forward it. With the new T27 reset, `+0x120`/alcohol are also cleared at
   the exact native restart point, matching the fact that original clears
   the sticky flag there.

3. **Owner/helper verification claims reproduced.** All hosted tests and
   audits listed in the owner report pass on this tree (details below).
   Running the original-exe-dependent audits with the real original exe
   removes the owner's `--skip-exe` limitation: a52 42/42, a53 36/36
   (0 skipped), a56 26/26, script spec 81+7, condition probe 11+7.

4. **Parity unittest environment artifact (not a code defect).** First
   parity discover run failed 1/407 in
   `test_fix12_agent40_retry_writers_probe.test_full_exe_check_when_original_available`
   because Python had no `capstone` module: generated `writer_scan=SKIPPED`
   vs committed probe JSON `writer_scan=CHECKED (capstone 5.0.7)`,
   `probe_canonical_sha256 f5ad368b... vs bf93827b...`. Installed
   `python -m pip install capstone` (package 5.0.9, module reports 5.0.7)
   and re-ran: **Ran 407 tests ... OK (skipped=4)**.

5. **Kismet probe not re-run.** The local original fetch
   (`python bin\ps4-fetch.py ensure`) has `Engine/` and the shipping exe but
   `PUKEY_GODDESS_SHOT_TRICK\Content\Paks` contains no game pak assets, so
   `tools/gameplay/state_probe` cannot rebuild the original Kismet JSON
   here (no probe JSON is committed in the repo). a47's committed digest
   `reports/evidence/fix12a/agent-47/original_kismet_probe_digest.txt`
   (22/22) remains the Kismet evidence; flagged as not re-executed on this
   RDP.

6. **Advisory from agent-31 fleet chat (2027-01-01T11:11:51Z, local talk
   ref):** after `fix12b`/a21 merges, GameOver's `run_script` becomes the
   6-arg form with distinct `on_done` OnFailed, whereas
   `fix12a_agent28_abort_callback_audit.py` (`gameover_callbacks_shared_completion`)
   currently expects the 5-arg shared form; the integrator/owner should
   adapt that audit after merging fix12b (pairs with agent-31's note that
   a29 is registering a9 bridge pins in the pin audit). Not applicable to
   the fix12a-only tree verified here.

## Changes

Branch `agent-1/help-fix12a` (base `agent-16/help-fix12a @ 1a51af47`,
which is one commit on `agent-25/fix12a @ 91579662`); one commit adding:

- `src/gameplay/main_game_session.cpp` — in `BustBoth::execute_script_body`,
  inside `if (plan.runs_restart_main_game)` after
  `apply_battle_result_script_commands(c, "BustBoth", ...)` and before
  `c.start_game_phase_restart = true;` (lines ~2739-2760), reset the six
  live actor mirrors at the native RestartMainGame point:
  - `c.player_intoxication = 0;` and `c.fam_intoxication = 0;`
    (`0x144dab010(status,0,0)` current `+0x124 = 0`);
  - `c.last_player_busted = false;` and `c.last_fam_busted = false;`
    (`mov byte [status+0x120],0` for both actors; clears IsFamOverkill
    gate for the next round);
  - `c.overkill_excess = 0;` and `c.battle_alcohol_score = 0;`
    (derived from actor alcohol; both 0 after hydrate, prevents stale
    reward inputs if a later script/observer reads them before the next
    Cheer).
  Comment cites exact exe addresses `0x144df5ed0`, `0x144df5f05`,
  `0x144df5f36`, `0x144df5f49`, `0x144dab010`, `0x144dab016..0x144dab03b`.

- `tests/gameplay/test_main_game_session_results.cpp`:
  - `r15_cheer_bust_routing_bartender_and_both`: updated the post-T27
    assertions (old lines 538-544) from the buggy carryover
    (`last_*_busted == true`, `player/fam_intoxication == 17`) to the
    native post-restart state (`false`, `0`, `overkill_excess == 0`,
    `battle_alcohol_score == 0`) with an explanatory comment; all trace
    and ordering assertions untouched.
  - New `DG_TEST(fix12a_agent1_bust_both_restart_resets_actor_alcohol_and_bust_flags)`:
    deferred script runner exposes the reset point right after
    `rig.session.pump` (`RestartMainGame` body): asserts coin 62 already
    awarded from pre-restart inputs, then Player/Fam intoxication 0,
    bust flags false, overkill_excess 0, battle_alcohol_score 0; `rig.step(2)`
    lands on `PlayDrinkToBoard` with round_index not advanced; a following
    Cheer with Rule 0 drink 10 asserts `cheer_safe`, 1/14 and 1/6,
    `last_bust_outcome == "None"`, `battle_alcohol_score == 2`,
    no second `isBustedPlayer=true`, and only one `restart_main_game`.

- `tools/gameplay/fix12a_agent1_restart_reset_audit.py` — stdlib-only
  38-check audit: exe sha256/image base, 9 raw-byte anchors (RestartMainGame
  guards/slot loop/reset call/tail, `0x144dab010` argument/prev/max<=0
  paths, drink apply `+0x120=1`), 1 call target (`0x144df5f49 ->
  0x144dab010`), 6 branch targets (null actor/status skip, two-slot loop,
  r8b guard, max<=0, drink apply safe jump), 15 source/test checks (reset
  block ordering/placement, NativeScriptEffects cross-check, Cheer/coin
  plumbing, regression test presence + assertions).

- Evidence `reports/evidence/fix12a/agent-1/`:
  `a1_restart_reset_audit.txt/.json`,
  `dis_restartmaingame_144df5ed0.txt`, `dis_statushydrate_144dab010.txt`,
  `dis_drinkapply_bustflag_144daa350.txt`, `ctest.txt`, `direct_tests.txt`,
  `pin_consistency_audit.txt`, `a16_overkill_busted_audit.txt`,
  `a52_polarity_bridge.txt/.json`, `a53_polarity.txt/.json`,
  `a56_restart_audit.txt`, `script_command_spec.txt`,
  `condition_default_probe.txt`, `a6_coin_flow_order.txt/.json`,
  `a9_save_load.txt/.json`, `a19_result_command.txt/.json`,
  `a28_abort.txt/.json`, `a57_overkill_branch.txt/.json`,
  `p20_scoring_flow.txt/.json`, `parity_unittest.txt`.

No pin/trace/golden/docs files changed.

## Verification

Environment: Windows RDP `C:\dgps4-a1`, MinGW g++ 14.2.0
(`x86_64-posix-seh-rev2`), CMake 3.31.6, Ninja 1.13.2, Python 3.12.10
(+ installed capstone package 5.0.9 / module 5.0.7), build dir
`C:\dgps4-a1\work\build-a1-fix12a` (Ninja Release,
`-DDG_BUILD_TESTS=ON`, source `C:/dgps4-a1/repo`). Original exe
`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`.

Commands run and observed results:

- `cmake --build C:\dgps4-a1\work\build-a1-fix12a -j 4` -> exit 0
  (76 incremental steps on checkout of `1a51af47`; rebuild of
  `dg_gameplay_session_tests` after test edit).
- Pre-fix-expectation check: `dg_gameplay_session_tests.exe` after source
  fix but before updating old assertions -> `Summary: 62/63 tests passed,
  4 failed checks` (only `r15_cheer_bust_routing_bartender_and_both`,
  lines 538-544, as described above).
- Final `ctest --test-dir C:\dgps4-a1\work\build-a1-fix12a -j 4
  --output-on-failure` -> `100% tests passed, 0 tests failed out of 205`
  (`reports/evidence/fix12a/agent-1/ctest.txt`).
- Direct binaries (`direct_tests.txt`):
  - `dg_scoring_tests.exe` -> `Summary: 18/18 tests passed, 0 failed checks`
    (`fix12a_agent16_is_fam_overkill_excludes_busted_player` OK).
  - `dg_gameplay_session_tests.exe` -> `Summary: 64/64 tests passed, 0 failed
    checks` (includes new a1 test + a16 test).
  - `dg_event_runtime_tests.exe` -> `[==========] 96 test(s) run, 0 failed`.
  - `dg_scoring_ui_tests.exe` -> 11/11; `dg_scoring_ui_p16_agent29_tests.exe`
    -> 10/10.
  - `dg_fix12_agent9_saved_progress_bridge_tests.exe` -> all passed;
    `dg_fix12_agent51_overkill_bridge_tests.exe` -> PASS.
- `python tools\gameplay\fix12a_agent1_restart_reset_audit.py` ->
  `Summary: 38/38 checks passed, 0 failed` (`--json` exit 0).
- `python tools\gameplay\fix12a_agent16_overkill_busted_audit.py` ->
  `Summary: 40/40 checks passed, 0 failed`.
- `python tools\parity\fix12_pin_consistency_audit.py --build-dir
  C:\dgps4-a1\work\build-a1-fix12a --repo-root .` -> `verdict=PASS`,
  r15 `598/153/84d8b725fc947348` bytes=37580 sha256
  `4417b1ab...`; seed 12345 `598/153/e8295db5d337a882`; p20 `770/768`
  sha256 `a079ce1b51189c0b977fe4e5133f6faf527a3a66a65227db30c38b8b19928f77`
  deterministic=True; artifacts r15/p20/golden OK; `pins: 40 checked,
  0 stale/missing`.
- Original-exe audits (using `--exe` / `--original-root
  C:\dgps4-cache\original`):
  - `fix12a_agent52_polarity_bridge_audit.py` -> `checked=42 passed=42
    failed=0 -> PASS`.
  - `fix12_agent53_f2_markfamwon_polarity_audit.py --exe ...` ->
    `checked=36 passed=36 failed=0 skipped=0 -> PASS` (19 exe checks no
    longer skipped; owner offline had 16/16 + 19 skipped).
  - `fix12a_agent56_restart_audit.py --repo . --exe ...` ->
    `Summary: 26/26 checks passed, 0 failed`.
  - `fix12_script_command_spec.py --repo . --exe ...` ->
    `PASS: 81 script checks, 7 exe checks`.
  - `fix12_condition_default_probe.py --repo . --exe ...` ->
    `offline_checks=11/11 exe_checks=7/7`, exe sha256 match=True,
    constructors_ok=6/6; `PASS: 11/11 offline checks, 7/7 exe checks`.
- Other audits:
  - `fix12_agent6_coin_flow_order_audit.py` -> `PASS: 93/93 checks
    decoded_sha256=4033434e0ee73f341e68dfb9763e86ad9f560c735302889e9608a86a394dd52c`.
  - `fix12_agent9_save_load_f2_f7_audit.py --build-dir ...` -> `pass=1
    checks=26/26 skipped=0 errors=0`.
  - `fix12a_agent19_result_command_audit.py` -> `PASS: 1 result-script
    run(s), 7 checks, 0 mismatches (trace hash 84d8b725fc947348)`.
  - `fix12a_agent28_abort_callback_audit.py` -> JSON `passed=45/45`
    (7-arg calls, explicit `ScriptDone{}`, distinct abort handlers).
  - `fix12_agent57_overkill_branch_audit.py` -> `checks=17 passed=17
    failed=0 verdict=PASS`.
  - `p20_agent47_scoring_flow_audit.py --trace
    analysis\parity\p20_full_playthrough.trace.jsonl` -> `checks passed:
    79/79`, `RESULT: PASS`.
- `python -X utf8 -m unittest discover -s tests/parity -p "test_*.py"`:
  first run without capstone -> `Ran 407 tests ... FAILED (failures=1,
  skipped=4)` (test_fix12_agent40... environment writer_scan SKIPPED);
  after `python -m pip install capstone` -> `Ran 407 tests in 163.574s
  OK (skipped=4)` (`parity_unittest.txt`).
- Pre-fix ctest baseline on `c3eaa84a` (from earlier build, superseded):
  not used as final evidence; final evidence above is on `1a51af47` + a1
  commit.

Not run / blocked:

- Kismet probe (`fix12a_agent47_original_kismet_probe.py` needs the
  original state_probe JSON; local original cache has no shipping paks):
  **not re-run**, a47 digest 22/22 remains referenced.
- PS4 console/hardware capture and live double-award confirmation:
  **BLOCKED** (host-only; no PS4 hardware in this task).

## Handoff / Next steps

- Owner agent-25: integrate helper agent-16's commit `1a51af47` and the a1
  commit on `agent-1/help-fix12a` (you can cherry-pick the a1 commit alone
  if a16 is already applied; our branch contains both, parent `1a51af47`).
  No pin/trace refresh is required for these two commits: pin audit stays
  PASS 40/40 on the combined tree (r15 `598/84d8b725fc947348`, seed 12345
  `598/e8295db5d337a882`, p20 `770/a079ce1b...`). Update
  `reports/tasks/fix12a.md` to record both helper fixes (a16
  IsFamOverkill `+0x120` gate; a1 T27 RestartMainGame actor reset) and the
  local original-exe audit results above.
- Integrator agent-20: after merging `agent-25/fix12a` (+ a16 + a1) onto
  `agent-20/fix12`, re-run pin audit on the final merged tree and
  regenerate p20/reference-flow evidence as the owner handoff already
  requires. Note the agent-31 advisory: after fix12b/a21 merges, the
  GameOver `run_script` call becomes 6-arg with distinct OnFailed, so
  `fix12a_agent28_abort_callback_audit.py`'s
  `gameover_callbacks_shared_completion` check needs a 5/6-arg update,
  and a29's a9 bridge pin registry addition should be kept in the final
  refresh.
- Follow-up verification for a fresh RDP with original paks: run
  `fix12a_agent47_original_kismet_probe.py --probe-json <state_probe JSON>
  --out ...` if the a47 probe can be regenerated; keep console/live
  capture PENDING until PS4 hardware evidence exists.
- Re-run commands: `python tools\gameplay\fix12a_agent1_restart_reset_audit.py
  --json`, `python tools\gameplay\fix12a_agent16_overkill_busted_audit.py`,
  `ctest --test-dir work\build-a1-fix12a -j 4 --output-on-failure`.
