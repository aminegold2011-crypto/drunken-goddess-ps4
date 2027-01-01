# fix12 — independent helper verification (agent-22) of final head `af2ddd78`

_This report supersedes the earlier round-2 F6/lifecycle helper report that
previously occupied this path on `agent-22/help-fix12`. It is a fresh
independent verification of the final owner head, performed in a detached
worktree with a fresh build._

## Summary

I verified `origin/agent-20/fix12` at
`af2ddd78458ae5eb3d7feb75f4518c10e05eeb44` (tree
`ea4d2abfeed4e7d6c842b36bc09b8ebced4362a8`; source content
`5cb71c2865af00360b3314452c4946ae9f127a7a`). `git diff --stat 5cb71c28
af2ddd78` is only `reports/tasks/fix12.md` (+218 lines), so the verified
source tree is the owner's declared final source tree.

Owner core claims reproduce on a fresh Release build: build exit 0, ctest
205/205, session 69/69, scoring 18/18, pin audit PASS (40 pins, 0
stale/missing), par03 boundary 171/171 with 7/7 defect probes fixed, par03
independent exe audit 216/216, r15 `598/153/84d8b725fc947348` (+ seed 12345
`e8295db5d337a882`), p20 `770/106429 B/a079ce1b...` deterministic and
byte-identical to the committed golden, and reference flow `818/146463 B/
e11f4bbe...` with 63/63 checks and byte-identical committed evidence.

**This is not a rubber-stamp.** The final tree still has a confirmed runtime
mismatch against the original exe: `player_status.byte_0x120` (player busted)
is hardcoded to 0 in both `evaluate_overkill` and
`evaluate_victory_coin_reward`, and `CheerState` computes overkill before
`player_busted`. In a both-bust `CS_Battle_Draw` (T27 `BustBoth`) with Fam
overflow above the overkill margin, the final build records
`overkill=true`, `overkill_excess=112`, `victory_coin base=826 coins=1652`
and adds 1652 coins; original `IsFamOverkill`/`CalcVictoryCoinReward`
semantics exclude the overkill term for a busted player, giving
`overkill=false` and `base=266 coins=532` (532 added). This was reproduced
with our own probe on the final build and our own disassembly of the original
exe (sha256 `9c657b78...aa082`); agent-16/21/31/34/41/47/53/55 peer evidence
independently reports the same gap. A fix exists off-head on
`agent-16/help-fix12a` (`1a51af47`, on `91579662`) and on
`agent-21/help-fix12` (`82620512`, tree of `9480e9de` whose parent is
`af2ddd78`), but is not in `af2ddd78`.

Several committed verification artifacts are also stale relative to the final
tree (a28 abort audit 44/45 on a 5-arg expectation; the shipped lifecycle
probe does not compile and its committed 61/61 JSON is pre-a34; the a22c
ledger source hashes and agent9/31/35 JSON environment fields differ from
fresh runs), and `fix12b` tail `2d999c83` (duplicate-test guard + corrected
report) is not an ancestor of `af2ddd78`. These are evidence/verification
bundle issues, not new behavior regressions, but they should be refreshed
before `done fix12`.

**Verdict:** host build/ctest/audits/hashes PASS and owner's truthful BLOCKED
residuals remain BLOCKED; final-tree reward parity is **OPEN** for the
`player_busted` overkill gate. Fix that defect (and refresh the stale
evidence listed below) before closing `fix12`.

## Findings

### 1. Confirmed open runtime mismatch: `player_busted` ignored in overkill/victory coin

Original exe: `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
151,393,064 B, sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
image base `0x140000000`. Independent disassembly is in
`reports/evidence/fix12/agent-22/overkill_independent_disasm.txt`:

- `IsFamOverkill 0x144df26b0`: loads Fam status via `[rcx+0xb8]->+0x340`,
  computes excess with `GetExcessAlcohol 0x144daa4d0` (`max(0, +0x124 -
  +0x12c)`), reads Player status via `[rcx+0xb0]->+0x340`, checks
  `cmp byte ptr [rdx+0x120], 0` at `0x144df273c`, and returns false when the
  player status byte is nonzero (busted). Excess >= margin and not-busted is
  required for true.
- `CalcVictoryCoinReward 0x144ded2b0`: calls `IsFamOverkill` at
  `0x144ded350`; the false path (`0x144ded3a1`) returns only
  `level_multiplier * (playerAlcohol + famAlcohol)`; the true path calls
  `GetExcessAlcohol` at `0x144ded367`, reads `[rule+0xf0]` (default 5 at
  `0x144ded386`), and adds `coin_per * excess` before the floor clamp.
- Drink application at `0x144daa3a2` writes `mov byte ptr [rsi+0x120], 1`
  when intoxication reaches/exceeds max, so the Player in a both-bust state
  carries `+0x120 = 1`.
- The port's own recovered oracle `rec::is_fam_overkill` already accepts
  `byte_0x120` and returns 0 for a busted status.

Port on final head `af2ddd78`:

- `src/gameplay/scoring.cpp:1887` (`evaluate_victory_coin_reward`) and
  `:2152` (`evaluate_overkill`) both hardcode
  `status_obj["byte_0x120"] = JsonValue::make_number(0.0);`.
- `src/gameplay/scoring.h:356-364` `VictoryCoinInput` has no
  `player_busted`; `src/gameplay/scoring.h:907` `evaluate_overkill` takes no
  busted input.
- `src/gameplay/main_game_session.cpp:2203` evaluates overkill before
  `player_busted` is computed at `:2242` and published to
  `ctx.last_player_busted` at `:2244`.
- `src/gameplay/main_game_session.cpp:2523-2538`
  (`evaluate_session_victory_coin`) builds the coin input without a busted
  status; the trace at `:2546-2552` prints the resulting base/coins.

Independent probe on the fresh `af2ddd78` build
(`reports/evidence/fix12/agent-22/both_bust_probe.cpp`, output in
`both_bust_probe.txt`):

```text
port evaluate_overkill(118,6): overkill=1 excess=112 margin=10 resolved=1
port evaluate_victory_coin_reward(alcohol=133, excess=112, mult=2): base=826 coins=1652 resolved=1
rec::is_fam_overkill(133/21, status.byte_0x120=0): 1
rec::is_fam_overkill(133/21, status.byte_0x120=1 busted): 0
oracle calc_victory_coin_reward(status=0): pre=826 reward=1652
oracle calc_victory_coin_reward(status=1 busted): pre=266 reward=532
```

Session probe (Player 13/14 + drink 10 delta 2 -> 15/14 busted; Fam 100/6 +
drink 40 delta 18 -> 118/6 busted; rule 1 multiplier 2; no miser; starting
coin 5) traces:

```text
[Cheer] overkill: player=15/14 fam=118/6 excess=112 margin=10 overkill=true alcohol_score=133
[Cheer] busted_select: isBustedPlayer=true isBustedBartender=true
[Cheer] transition: to=BustBoth T22 (K2Node_Select Busted)
[BustBoth] victory_coin: base=826 coins=1652 resolved=true unresolved=
[BustBoth] add_coin: amount=1652 coin=5->1657
```

Original semantics (player busted -> `IsFamOverkill=false`) give
`overkill=false`, `overkill_excess=0`, `base=266 coins=532`, adding 532 coins
(5 -> 537), and no FamOverkill/ShowOverkillBonus gate. Existing tests do not
catch this: `p86_recovered_victory_coin_default_in_session` is non-busted
overkill, and `r15_cheer_bust_routing_bartender_and_both` checks routing only,
not `overkill_excess` or coin values. `test_p16_agent47_scoring_facade.cpp`
uses `status=0` only.

Available off-head fix candidates (reviewed by commit/report; I did not rerun
their branches in this verification): `agent-16/help-fix12a` @ `1a51af47`
(adds `player_busted` through scoring/session/event runtime/scoring_ui; its
report records 40/40 audit and 205/205 ctest on `91579662`), and
`agent-21/help-fix12` @ `82620512` (tree stays at `9480e9de`, direct child of
`af2ddd78`; its commit records the same fix/tests/evidence with unchanged
pins). Neither is an ancestor of `af2ddd78`.

### 2. Stale verification artifacts on the final tree (confirmed by rerun)

- **a28 abort callback audit:** committed tool yields `44/45` on final tree
  (`work/a22_a20_a28_audit.txt`). The only failure is
  `gameover_callbacks_shared_completion`, which expects the old 5-arg call;
  final `BustBothState`/`GameOverState` use 6-arg `run_script` with
  `on_done` for complete/aborted/failed (see source line 3095 and a21 F5
  semantics). This is a stale tool check, not a behavior defect, but the
  committed evidence should be refreshed with 6-arg awareness.
- **Lifecycle probe:** shipped
  `tools/gameplay/fix12_lifecycle_probe/fix12_lifecycle_probe.cpp` does not
  compile on final tree: line 348 uses removed `ProgressSnapshot::initial_lp`;
  line 398 calls removed `MainGameSession::enter_ending`; its presentation
  mock does not implement the later pure-virtual
  `PresentationService::pop_coin_ui` (`main_game_session.h:521`). Using
  `reports/evidence/fix12d/agent-60/probes/a23_lifecycle_probe_adapted.cpp`
  with only `max_lp` and `pop_coin_ui` shims, the probe runs 61 checks with
  55 pass / 6 fail. All 6 failures are pre-a34 ordering expectations
  (`restart_after_script`, `draw_award_once_after_completion`,
  `result_award_once_after_completion` x2,
  `result_commands_after_script_completion` x2). Final code intentionally
  executes decoded result commands before `script_completed` per a34/a19
  (a19: 7 checks, 0 mismatches, trace hash `84d8b725fc947348`). The committed
  `reports/evidence/fix12d/agent-60/probe-a23-lifecycle-v2.json` (61/61,
  31,759 B) was generated on the pre-a34 slice, not on final tree.
- **a22c retry witness ledger:** committed
  `reports/evidence/fix12/agent22c/f6_witness_ledger.json` and a clean
  final-tree rerun both report `verdict=PASS, problems=[]`, but the committed
  ledger has pre-integration source hashes for `evidence_files[8,9,12,13,15,16]`
  and old `ctest_output` (5556 B sha `2cad39ab...` vs fresh 5451 B sha
  `e02c0693...`). Refresh or annotate the committed ledger.
- **agent9/agent31/agent35 evidence JSON:** fresh runs PASS with the same
  behavioral results/trace hashes, but committed JSONs differ in environment
  fields. agent9: binary paths/hashes differ and `source_state.head` is
  `7e1e29a8` with 6 dirty entries vs our clean `af2ddd78`; agent31: only
  per-run `output_sha256` (stdout embeds run-specific paths); agent35:
  candidate binary SHA, branch `a20-merge-tmp`/`HEAD`, head `7e1e29a8` and
  status differ. Refresh on final head if these are cited as final evidence.
- **Parity count discrepancy:** owner reports 407 tests / skipped=4; our run
  with `DG_P20_21_BUILD_DIR` set ran **423 tests, OK (skipped=3)** in 207.214 s.
  The 16-test difference is `ReferenceFlowIntegrationTests`, which the owner's
  run skipped as a class without a build dir. This is a more complete pass,
  not a failure.

### 3. Unmerged work and disposition review

- `origin/agent-13/fix12b` @ `2d999c83` is not an ancestor of `af2ddd78`.
  Final tree still carries the older fix12b report and lacks
  `tools/gameplay/check_duplicate_dg_tests.py`. I ran the copied guard on the
  final tree: 143 files, 459 tests, 459 distinct names, 0 duplicates (PASS),
  but the corrected report/guard should be integrated (or explicitly
  deferred). `origin/agent-49/help-fix12` @ `492fcb4c` and
  `origin/agent-37/help-fix12` @ `dd54ee00` are also not ancestors of final
  head; their source outcomes are not claimed as verified by this run.
- Reviewed `reports/tasks/fix12.md`, `fix12a.md`, `fix12b.md`, `fix12c.md`,
  `fix12d.md`, `fix12e.md` and helper reports against the reruns. F1-F8 and
  P03-C host dispositions are consistent with the tests/audits and evidence,
  except that F1/F2 reward correctness remains incomplete for the busted-player
  case above, F7 lifecycle evidence is pre-a34, and the stale tools/ledgers
  need refresh. The BLOCKED residuals (`B_RUNTIME_CAPTURE`, `B_BP_BYTECODE`,
  `B_RETRY_OPTION_BYTES`, `B_SHOW_GROWTH_LEFT`, PS4 hardware 0/12,
  `growth_is_level_up_only`/`ShowGrowthScreen`, Ending_02
  `CS_EVENT_100_00` optional) are honestly labeled and remain blocked on this
  RDP; no live original/PS4 capture was possible.

## Changes

Helper report/evidence only; no source-tree edits. Added/updated on
`agent-22/help-fix12`:

- `reports/helpers/fix12-agent-22.md` (this report; replaces the old round-2
  helper report at the same path)
- `reports/evidence/fix12/agent-22/verification_summary.json`
- `reports/evidence/fix12/agent-22/both_bust_probe.cpp` and
  `both_bust_probe.txt`
- `reports/evidence/fix12/agent-22/overkill_independent_disasm.py` and
  `overkill_independent_disasm.txt`

The branch is fast-forwarded on top of the existing
`origin/agent-22/help-fix12` (`ad0ac747`) because force-push is prohibited; the
new commit changes only helper report/evidence. All verification ran in
detached worktree `C:\dgps4-a22\work\verify-a20fix12` (clean at `af2ddd78`)
with build dir `C:\dgps4-a22\work\build-a22-a20fix12`; raw local logs are in
`C:\dgps4-a22\work\a22_a20_*` and are summarized in the committed evidence JSON.

## Verification

Environment: Windows RDP `C:\dgps4-a22`, MinGW g++ 14.2.0
(`C:/mingw64/bin/g++.exe`), CMake/Ninja, Python 3.12.10, Release build.

| check | result |
| --- | --- |
| head identity | `verify-a20fix12` clean at `af2ddd78`; diff vs `5cb71c28` = `reports/tasks/fix12.md` +218 lines only |
| fresh build | configure + build in `build-a22-a20fix12` exit 0, 673-edge graph (log 97,428 B ends `[672/673]`) |
| ctest | `205/205 passed, 0 failed`, 25.67 s |
| direct binaries | session 69/69 (F6 witness `base_rows=64 raw_rows=210 counts new=49 continue=4 empty=11`), scoring 18/18, playthrough 2/0, overkill bridge PASS, facade 8/8, runtime_app 26/26 |
| parity unittests | `Ran 423 tests in 207.214s, OK (skipped=3)` with `DG_P20_21_BUILD_DIR` set |
| pin audit | PASS, 40 checked, 0 stale/missing, 3 artifacts OK, 10 advisory legacy literals |
| par03 boundary | 171/171 boundary, 178 checks, 7/7 defect probes fixed (M1 1/1, M2 1/1, M3 1/1, M5 3/3, M6 1/1), open=0, `BOUNDARY_PASS` |
| par03 independent exe audit | 216/216 PASS; canonical JSON identical to committed `reports/evidence/fix12/agent-20/par03_independent_exe_audit.json` |
| r15 full round | 602 lines, LF 37,580 B, sha256 `4417b1ab7c413e494a58e9f52f5be95bf6a094f9b80d6d9c3bed40472ee91ec2`, tail `ticks=153`, `hash=84d8b725fc947348`, byte-identical to committed trace |
| r15 seed 12345 | LF 37,580 B, sha256 `d59f5e2cc99778fd3d9f5a42b578ef79e88f9a3e6d6e83a159b00206c901ea9b`, tail `ticks=153`, `hash=e8295db5d337a882` |
| p20 playthrough | run1/run2 106,429 B, 770 records, sha256 `a079ce1b51189c0b977fe4e5133f6faf527a3a66a65227db30c38b8b19928f77`, byte-identical committed trace; summary final_tick 2795, screen load, session 598/153/`84d8b725fc947348`, scripts 56/974/0 faults, audio cues 13; validate/golden/parity/determinism PASS; agent47 79/79; AV table `5c38fa85...` 25,213 B OK |
| p20 acceptance/audits | agent31 PASS (2 runs identical; only per-run stdout temp-path hashes differ from committed); agent9 PASS checks=10 failed/skipped/gaps empty; agent35 PASS |
| reference flow | 818 records, 146,463 B, sha256 `e11f4bbe267915424eb89d1c14a4680f7038263a9c75ea1d4ee381728bae0219`, runs=2 deterministic=true, 63/63 checks; committed evidence 7,960 B sha `00012d1fdae07d327da79cf9060c80b3dc6c37619cb7e9d19f3761b8f4906ec5` byte-identical |
| other audits | a56 restart 26/26; a6 coin flow 93/93; a57 branch 17/17; a57 exe 8/8; a57 event ids `kCoinFlipPressed=1023`, `kGameOverSkipGrowth=1022`; a53 F2 polarity 36/36; a52 polarity bridge 42/42; a9 save/load 26/26; a49 fade/dedup 22/22; p07 OVERALL PASS (476/476 vectors, 111/111 constants, 88/88 exe, 14/14 data); a36 anchors pass; a19 default result 7 checks 0 mismatches; a54 CFG 27/27 + 20/20, digest `791a876c...`; F5 audit 154/154; offline script spec 81 checks; condition defaults 11/11 (`01ab026c...`); duplicate guard 459 distinct tests 0 duplicates |
| both-bust probe | as in Findings: final build overkill=112 / base=826 / coins=1652 / add 1652; original-oracle busted pre=266 reward=532; **OPEN** |
| stale evidence checks | a28 44/45 stale 5-arg; adapted lifecycle probe 55/61 stale pre-a34 order; a22c committed-vs-fresh ledger hash drift but both PASS |

Focus notes:

- r15 raw PowerShell captures were 38,182 B with CRLF line endings; after LF
  normalization they are 37,580 B and byte-identical to the committed trace
  (sha256 above). This matches the pin audit and a46/a47 LF findings.
- p20 `summary.json` counters omit `session_trace_hash`; the pin audit derives
  it from the trace (`84d8b725fc947348`). Minor documentation/tooling note only.
- `verify-a20fix12` remained clean (`git status --porcelain` empty) after all
  checks; the temporary adapted probe was reverted and temporary ledger output
  was created outside it.

## Handoff / Next steps

1. **Owner agent-20 (blocking parity fix):** cherry-pick/merge the
   `player_busted` overkill + victory-coin fix (e.g. `1a51af47` or the
   af2ddd78-based `9480e9de` tree) and add a BustBoth regression test asserting
   `overkill=false`, `overkill_excess=0`, `base=266`, `coins=532` for the
   probe scenario (Player 15/14 bust, Fam 118/6 bust, rule 1, no miser). Re-run
   ctest, session/scoring tests, pins and the parity suite; this fix does not
   change r15/p20 pins per its authors, but verify on the merged final tree.
2. **Refresh stale verification artifacts:** update the a28 audit to accept
   the 6-arg `on_done` callbacks, update/adapt the lifecycle probe to current
   APIs and post-a34 ordering (or clearly label its committed evidence as
   pre-a34), refresh the a22c ledger hashes and agent9/31/35 JSON environment
   fields, and update the owner parity count to 423/3 with the build-dir env.
3. **Integrate or explicitly defer** `fix12b` tail `2d999c83` (duplicate-test
   guard + corrected report); record any other unmerged helper slices in the
   owner report instead of silently omitting them.
4. **Report closure:** append this independent verification (and the fixes)
   to `reports/tasks/fix12.md`, rerun the pin audit on the resulting head, and
   only then run `fleet-board.py validate fix12 --agent 20` / `done fix12`.
   Keep all BLOCKED residuals (`B_RUNTIME_CAPTURE`, `B_BP_BYTECODE`,
   `B_RETRY_OPTION_BYTES`, `B_SHOW_GROWTH_LEFT`, PS4 hardware 0/12,
   Ending_02/GrowthScreen items) labeled BLOCKED/PENDING until real
   original-runtime/console capture exists.
