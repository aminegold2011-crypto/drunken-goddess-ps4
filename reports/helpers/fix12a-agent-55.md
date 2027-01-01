# fix12a — independent helper verification (agent-55)

## Summary

I independently verified the owner integration head `agent-25/fix12a @ 91579662`
against the original shipping executable and the port tree, then reviewed and
A/B-verified the pending helper fix from agent-16 (`origin/agent-16/help-fix12a
@ 1a51af47`).

- **Owner head `91579662` reproduces green on every existing check I re-ran**
  (full ctest 205/205, refreshed r15/p20 pins, 40/40 pin literals, a9 26/26,
  a19 7/0 mismatches, a6 93/93, p20 scoring 79/79, p20 host 10/10, par03
  boundary 171/171 + 7/7 probes, par03 exe 216/216, a52 42/42, a53 36/36,
  a56 26/26, a57 pass, condition-default 11/11 + 7/7, reference flow 63/63 and
  deterministic, regenerated original Kismet probe 22/22).
- **Confirmed open original-vs-port mismatch on `91579662`:** the port hardcoded
  `playerStatus.byte_0x120 = 0` in `scoring.cpp`, so `IsFamOverkill` and
  `CalcVictoryCoinReward` ignored the player-busted flag. In a `BustBoth` round
  (player busted, Fam overflow >= OverkillAlcoholMargin) the port awarded the
  `5 * excess` overkill coin bonus even though the original returns false when
  `byte[+0x120] != 0`. Baseline A/B: 112 coins instead of the original 62.
- **Fix integrated on `agent-55/help-fix12a` as commit `e70f3100`** (source +
  regression tests + audit tool ported from agent-16 `1a51af47`, credited to
  agent-16). A/B verification on this tree: the new BustBoth regression test
  fails 7 checks on baseline and passes after the fix; full ctest 205/205;
  all audits above re-run green; r15/p20/reference-flow pins are byte-identical
  to the owner head.
- Host-only verification: no PS4 console or live original-runtime capture was
  performed (same limitation as the owner report).

## Findings

### 1. Confirmed defect on `91579662` — IsFamOverkill +0x120 gate

Original executable (`PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`, sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
image base `0x140000000`):

- `IsFamOverkill 0x144df26b0` checks the Player status object:
  - `0x144df273c: cmp byte ptr [rdx+0x120], 0`
  - `0x144df2745: mov dl, 1` when non-zero
  - `0x144df275f: cmp esi, eax; jl false` (excess >= margin)
  - `0x144df2763: test dl, dl; jne false`; only then `mov al, 1`
- `CalcVictoryCoinReward 0x144ded2b0` calls `IsFamOverkill` at `0x144ded350`;
  `0x144ded355: test al, al; je 0x144ded3a1` skips the overkill term when false,
  so `Rule.OverkillCoinPerAlcohol (+0xf0, CDO 5) * GetExcessAlcohol(Fam)` is
  added only while the Player is not busted.
- `DrinkApply` sets the Player busted byte: `0x144daa39b: mov byte ptr
  [rsi+0x120], 1`.

Port on `91579662`:

- `src/gameplay/scoring.cpp:1887` (`evaluate_victory_coin_reward`) and
  `scoring.cpp:2152` (`evaluate_overkill`) both set
  `status_obj["byte_0x120"] = 0.0`.
- `src/gameplay/main_game_session.cpp` resolved `player_busted` only after
  evaluating overkill and did not forward it into `VictoryCoinInput` or the
  `apply_fam_overkill` bridge; `scoring_ui::bind_overkill` likewise hardcoded
  `predicate.player_status_byte_0x120 = 0`.

Reproduction (baseline build of `91579662`, new test from agent-16 applied to
the test file only, saved in
`reports/evidence/fix12a/agent-55/ab_baseline_session_test.txt`):

```text
DG_TEST(fix12a_bust_both_draw_coin_excludes_overkill_for_busted_player)
  Rule 0 drink 10: Player 14/14 + 1 = 15/14 (busted); Fam 15/6 + 1 = 16/6 (excess 10)
[ FAIL ] fix12a_bust_both_draw_coin_excludes_overkill_for_busted_player (7 failed checks)
  FAIL ...:3188: ctx.overkill_excess == 0 (got 10 vs 0)
  FAIL ...:3190: trace_has(... "overkill=false ... alcohol_score=31")
  FAIL ...:3203: trace_has(... "base=62 coins=62 resolved=true unresolved=")
  FAIL ...:3205: !trace_has(... "base=112")
  FAIL ...:3206: trace_has(... "amount=62 coin=0->62")
  FAIL ...:3208: rig.progress->coin() == 62 (got 112 vs 62)
  FAIL ...:3209: done.last_coin_delta == 62 (got 112 vs 62)
Summary: 62/63 tests passed, 7 failed checks
```

Impact: `BustBoth` (T22 -> T27 `CS_Battle_Draw` -> `AddCoinBattleWin`) paid the
overkill bonus when the player was busted; the original only pays
`levelMultiplier * alcohol_score` in that case (`2 * 31 = 62`, not
`62 + 5*10 = 112`).

### 2. Fix review (agent-16 patch on top of `91579662`)

The patch is minimal and preserves all existing defaults:

- `VictoryCoinInput::player_busted = false`; `evaluate_overkill(...,
  bool player_busted = false)`; both feed `byte_0x120 = player_busted ? 1 : 0`
  into the recovered `is_fam_overkill` predicate.
- `CheerState::on_enter` now resolves `player_busted`/`fam_busted` before
  evaluating overkill, publishes `ctx.last_player_busted`/`last_fam_busted`
  before `on_overkill_evaluated`, and passes `player_busted` to
  `evaluate_overkill`.
- `evaluate_session_victory_coin` forwards `ctx.last_player_busted`.
- `apply_fam_overkill` / `RuntimeGameplayService::apply_battle_overkill` /
  full-round `StoryScriptRunner` bridge / `RuntimeEngine::launch_gameplay`
  callback forward the busted flag.
- `scoring_ui::bind_overkill` accepts `player_busted` (default false) and sets
  `player_status_byte_0x120` for the recovered result-composition predicate.
- No other caller/hardcoded `byte_0x120` remains in `src/` (grep checked).
- Regression tests added: `fix12a_agent16_is_fam_overkill_excludes_busted_player`,
  `fix12a_bust_both_draw_coin_excludes_overkill_for_busted_player`,
  event-router busted-player assertion, and scoring-UI busted predicate case.
  The assertions are real value checks (62 vs 112 coins, 84 vs 144 base, hooks
  receive gated reference), not existence-only checks.

### 3. Owner / helper evidence cross-check (no rubber-stamp found)

- Regenerated the original Kismet probe independently with
  `tools/gameplay/state_probe` (`dotnet run -c Release`, 5/5 assets loaded)
  and ran `tools/parity/fix12a_agent47_original_kismet_probe.py`: **22/22 PASS**,
  same 22 check IDs and outcomes as agent-47's committed digest. Raw probe
  sha256 differs from agent-47's (`acb3de0a...` vs `8f53290c...`, both 541462 B;
  same usmap sha256 `d43af4f5...`, same loaded assets); all decoded script
  command counts/indices/membership checks are identical.
- Re-ran every audit listed in the owner report on `91579662`; all matched the
  claimed counts (see Verification).
- The new tests added by owner/a16/a47 check concrete values/trace rows and
  fail on the unpatched tree (demonstrated above), not just source strings.

### 4. Pin / trace stability and residual notes

- r15 `full_round` (598 entries, 37580 B, sha256
  `4417b1ab...`, hash `84d8b725fc947348`), `--seed 12345` (598 entries, 37580 B,
  sha256 `d59f5e2c...`, hash `e8295db5d337a882`), and p20 playthrough (770
  records / 768 body, 106429 B, sha256 `a079ce1b...`, final tick 2795,
  final screen load) are byte-identical before and after the fix and match the
  committed analysis files.
- Reason: the r15/p20 reference traces contain no `BustBoth`+overkill coin
  case. In r15 tick 20 (`BustBartender`, player not busted) the overkill bonus
  remains correct (`base=800 = 2*120 + 5*112`); tick 26 has player busted but
  Fam overflow 0, so the predicate is false either way.
- Minor residual coverage note (unchanged by this fix): the reference traces
  do not execute nested `RunScript` sub-scripts such as `CS_EVENT_110_00`
  inside `CS_Battle_Win`; they are covered by decoded-bundle static audits
  (a57) and StoryScriptRunner tests. Host-only: PS4 console playback of the
  fixed package still needs hardware verification by the release gate.

## Changes

Branch `agent-55/help-fix12a` (base `91579662`):

1. Commit `e70f3100` — "fix12a helper a55: integrate verified agent-16
   IsFamOverkill +0x120 player-busted fix" (15 files, +492/-22; source, tests
   and audit tool only, copied from `origin/agent-16/help-fix12a @ 1a51af47`,
   credited to agent-16; agent-16's report/evidence files were not duplicated):
   - `src/gameplay/scoring.{h,cpp}`, `src/gameplay/main_game_session.cpp`
   - `src/event_runtime/include/dg/event_runtime/{condition_providers,event_router}.hpp`,
     `src/event_runtime/src/{condition_providers,event_router}.cpp`
   - `src/ps4_app/runtime_engine.cpp`
   - `src/scoring_ui/scoring_ui.{h,cpp}`
   - `tests/gameplay/test_main_game_session_results.cpp`,
     `tests/gameplay/test_scoring.cpp`,
     `tests/event_runtime/test_event_router.cpp`,
     `tests/scoring_ui/test_scoring_ui.cpp`
   - `tools/gameplay/fix12a_agent16_overkill_busted_audit.py`
2. This report + verification evidence under
   `reports/evidence/fix12a/agent-55/` (`base_*` = owner head `91579662`;
   `patched_*` = tree at `e70f3100`; `ab_baseline_session_test.txt`,
   `base/patched_ctest_full.txt`, `patched_targeted_tests.txt`,
   `patched_parity_unittest.txt`, `regenerated_original_kismet_probe_digest.json`).

## Verification

All commands run from `C:\dgps4-a55\repo`; build directory
`C:\dgps4-a55\work\build-fix12a-a55` (incremental Ninja). Evidence logs are in
`reports/evidence/fix12a/agent-55/`.

### Baseline A/B and build

| Step | Command | Result |
| --- | --- | --- |
| Baseline build | `ninja -C ..\work\build-fix12a-a55 dg_gameplay_session_tests` after staging only agent-16's session test | build OK; test **exit=1**, `Summary: 62/63 tests passed, 7 failed checks` (log `ab_baseline_session_test.txt`) |
| Patched build | `git checkout origin/agent-16/help-fix12a -- <15 source/test/tool paths>`; `ninja -C ..\work\build-fix12a-a55` | build OK (0 warnings/errors) |
| Patched session test | `..\work\build-fix12a-a55\bin\dg_gameplay_session_tests.exe` | exit=0, `63/63 tests passed, 0 failed checks` |
| Patched scoring | `dg_scoring_tests.exe` | exit=0, `18/18 tests passed` |
| Patched event runtime | `dg_event_runtime_tests.exe` | exit=0, `96 test(s) run, 0 failed` |
| Patched scoring UI | `dg_scoring_ui_tests.exe` / `dg_scoring_ui_p16_agent29_tests.exe` | exit=0, `11/11` / `10/10` |
| Patched bridge/runtime | `dg_fix12_agent51_overkill_bridge_tests`, `dg_fix12_agent9_saved_progress_bridge_tests`, `dg_ps4_runtime_engine_tests`, `dg_p16_agent47_scoring_facade_tests` | exit=0, PASS, all passed, PASS, 8/8 |
| Full ctest baseline `91579662` | `ctest --test-dir ..\work\build-fix12a-a55 --output-on-failure -j 4` | `100% tests passed out of 205`, 28.32 s, exit 0 (`base_ctest_full.txt`) |
| Full ctest patched | same | `100% tests passed out of 205`, 27.58 s, exit 0 (`patched_ctest_full.txt`) |

### Trace pins (generated from the patched binaries)

| Artifact | Bytes / records | sha256 | Hash / tail |
| --- | --- | --- | --- |
| r15 `full_round` patched (`dg_gameplay_session_trace.exe full_round`) | 37580 B, 598 entries | `4417b1ab7c413e494a58e9f52f5be95bf6a094f9b80d6d9c3bed40472ee91ec2` | `ticks=153`, `hash=84d8b725fc947348` |
| r15 `--seed 12345` patched | 37580 B, 598 entries | `d59f5e2cc99778fd3d9f5a42b578ef79e88f9a3e6d6e83a159b00206c901ea9b` | `hash=e8295db5d337a882` |
| p20 `dg_playthrough.exe` patched | 106429 B, 770 records / 768 body | `a079ce1b51189c0b977fe4e5133f6faf527a3a66a65227db30c38b8b19928f77` | `ok=1 ... final_tick=2795 final_screen=load` |
| Committed `analysis/gameplay/r15_full_round_trace.txt` | 37580 B | `4417b1ab...` (match) | `hash=84d8b725fc947348` |
| Committed `analysis/parity/p20_full_playthrough.trace.jsonl` | 106429 B | `a079ce1b...` (match) | golden sha256 `7e396fa5...` |

`p20_trace_tool.py validate` PASS; `check-golden` PASS (`trace_sha256=a079ce1b...`);
`p20_agent47_scoring_flow_audit.py --trace ..\work\a55_patch\p20_trace.jsonl
--session-trace-hash 84d8b725fc947348` → PASS.

### Independent audits re-run on patched tree (identical results on baseline `91579662` unless noted)

| Audit | Result |
| --- | --- |
| `fix12_pin_consistency_audit.py --repo-root . --build-dir ..\work\build-fix12a-a55` | verdict PASS; r15/p20/summary pins `40 checked, 0 stale/missing`; 10 advisory legacy literals inspected (comments/negative fixtures/tool constants) |
| `fix12a_agent16_overkill_busted_audit.py --repo . --exe <orig>` | **40/40 PASS**, 0 failed (exe PE anchors, call targets, vectors V125/V128, source + test presence, CheerState ordering) |
| `fix12a_agent52_polarity_bridge_audit.py --repo-root . --original-root C:\dgps4-cache\original` | 42/42 PASS (identical output before/after) |
| `fix12_agent53_f2_markfamwon_polarity_audit.py --repo . --exe <orig>` | 36/36 PASS, 0 skipped (identical) |
| `fix12a_agent56_restart_audit.py --repo . --exe <orig>` | checks 26/26 PASS (identical) |
| `fix12_agent57_overkill_branch_audit.py` | PASS (identical) |
| `fix12_condition_default_probe.py --repo . --exe <orig>` | 11/11 offline + 7/7 exe PASS; sha256 `d2069d3e...` (identical) |
| `par03_boundary_audit.py` (`dg_p16_agent5_scoring_conformance.exe`, patched) | 171/171 vectors, 178 checks, 7/7 defect probes fixed, `BOUNDARY_PASS` |
| `par03_independent_exe_audit.py` | 216/216 checks PASS, 0 failed |
| `fix12_agent9_save_load_f2_f7_audit.py --build-dir ..\work\build-fix12a-a55` | `pass=1 checks=26/26 skipped=0 errors=0` (identical) |
| `fix12a_agent19_result_command_audit.py --trace ..\work\a55_patch\r15_full_round.txt` | `PASS: 1 result-script run(s), 7 checks, 0 mismatches (trace hash 84d8b725fc947348)` (only trace path metadata differs) |
| `fix12_agent6_coin_flow_order_audit.py --repo .` | `PASS: 93/93 checks` (only source sha metadata differs) |
| `p20_agent9_host_integration_check.py` (patched exes, `dg_boot_harness_cli.exe`) | PASS, checks=10, failed=[], gaps=[], trace `a079ce1b...`, 770 records |
| `fix12a_agent28_abort_callback_audit.py` | PASS; abort callbacks remain 7-arg + explicit `ScriptDone{}` (line numbers shifted by +8/+5 from the fix) |
| `fix12_script_command_spec.py --repo .` | `81 script checks, 7 exe checks` PASS; generated JSON 386660 B sha256 `c8fca01ea3700adcdd0fce3654a292f392524a62d7c49844ae10a0364b96cf97` (identical baseline/patched) |
| `p20_agent21_reference_flow\run_reference_flow.py --runs 2` | oracle 63/63 checks PASS; 818 records / 146463 B; sha256 `e11f4bbe267915424eb89d1c14a4680f7038263a9c75ea1d4ee381728bae0219`; deterministic; identical baseline/patched |
| `python -X utf8 -m unittest discover -s tests\parity -p "test_*.py"` | exit 0; `Ran 407 tests in 191.490s`, `OK (skipped=4)` |
| `fix12a_agent47_original_kismet_probe.py` on freshly generated `state_probe` output (5/5 assets) | 22/22 PASS, same check IDs/results as agent-47 digest |

Failures encountered during verification: (1) the intentional baseline A/B
failure above; (2) `par03_independent_exe_audit.py` first failed with
`No module named 'capstone'` — fixed by `pip install capstone` (5.0.7), then
216/216 PASS; (3) first `p20_agent9_host_integration_check.py` run reported
`playthrough or boot harness executable not found` because I passed
`dg_boot_harness.exe` instead of the real CLI name `dg_boot_harness_cli.exe`;
re-run passed 10/10. No unresolved test or audit failures.

## Handoff / Next steps

1. **Integrate the fix:** merge/cherry-pick `agent-55/help-fix12a` commit
   `e70f3100` (same source/tests/tool as `agent-16/help-fix12a @ 1a51af47`) into
   the fix12a integration / main. Owner `fix12a` was already marked done at
   `91579662`; that head contains the confirmed +0x120 defect above, so the
   release gate should not treat `91579662` as final without this fix.
2. Re-run the release-gate checks on the merged tree (`ctest` 205+ tests, pin
   consistency with `--refresh` only if pins legitimately change, release
   package build). No pin refresh is needed for `e70f3100` — all trace/golden
   hashes above are unchanged.
3. Remaining non-host gate: PS4 console boot/playthrough of the final package
   (host-only verification here; no console evidence).
4. Optional follow-ups (not blocking this fix): add a reference-trace scenario
   that reaches `BustBoth` with Fam overflow >= 10 so the overkill-suppression
   path is also covered by r15/p20-style traces; and add a host test scanning
   for hardcoded `byte_0x120 = 0` in scoring paths to prevent regression.
