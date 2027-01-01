# fix12a — helper agent-44: independent exact-head verification + review of IsFamOverkill player-busted (+0x120) fix

## Summary

Independent helper verification of board task `fix12a` (owner agent-25, final head
`origin/agent-25/fix12a @ 9157966291f13a73a4b940cebc49c86167b22dfd`) on agent-44's RDP,
which has the original shipping executable locally
(`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, 151,393,064 B).

Results:

1. **Owner head verified exactly**. Fresh Release Ninja build (673 targets, MinGW g++ 14.2.0,
   CMake 3.31.6) + `ctest` **205/205**, `dg_gameplay_session_tests` **62/62**, `dg_scoring_tests`
   **17/17**, bridge tests pass, r15 **598 entries / 153 ticks / `84d8b725fc947348`** (seed 12345
   **`e8295db5d337a882`**), p20 playthrough **770 records / 768 body / final_tick 2795 / sha256
   `a079ce1b51189c0b977fe4e5133f6faf527a3a66a65227db30c38b8b19928f77`**, golden PASS, p20 scoring
   audit **79/79**, reference flow **818 records / 146463 bytes / `e11f4bbe...` / 63 checks**,
   pin audit PASS, a9 **26/26**, a19 PASS, a28 **45/45**, a6 **93/93**, a57 **17/17**,
   parity unittests **407 OK (skipped=4)**. All owner report claims reproduced.
2. **Exe-dependent audits re-run on this RDP** (owner had them skipped for missing cache):
   a53 polarity **36/36** (19 exe checks), script command spec **81 script + 7 exe**, condition
   probe **11 offline + 7 exe**, a56 restart **26/26**, a52 polarity/bridge **42/42**, a57 exe
   audit **8/8** — all PASS.
3. **Confirmed remaining mismatch on owner head 91579662**: `scoring::evaluate_overkill` and
   `scoring::evaluate_victory_coin_reward` hardcode `status_obj["byte_0x120"] = 0.0`
   (`src/gameplay/scoring.cpp:1887,2152`), and `CheerState::on_enter` evaluates overkill before
   resolving `player_busted` (`src/gameplay/main_game_session.cpp:2050` vs `:2089`). Original
   `IsFamOverkill 0x144df26b0` requires PlayerStatus `[+0x120] == 0`; on a `BustBoth` (both bust,
   Fam excess >= 10) the original returns false and `CalcVictoryCoinReward 0x144ded2b0` pays only
   the base (`2*31 = 62`), while owner head pays the +5*excess overkill bonus (`112`). Reproduced
   end-to-end on owner-head binaries (6 failed checks; `overkill_excess` 10 vs 0, coin 112 vs 62).
4. **Reviewed and independently verified agent-16's fix** (`origin/agent-16/help-fix12a @
   1a51af47df960ae0681cc63f029b238587ffdda8`, one commit rebased on 91579662). Applied the
   source/test/tool diff (`sha256 8c58b96d54f9c2d1669f35dbd11c9505312885cc4d74399a5ee8a37a38040b74`)
   onto owner head, rebuilt incrementally (76 steps), and re-ran everything: **ctest 205/205**,
   scoring **18/18**, session **63/63**, event_runtime **96/96**, scoring_ui **11/11** + **10/10**,
   all r15/seed/p20/reference-flow pins byte-identical, my independent cross-check
   **42/42 PASS** (vs **24/42** on owner head), a16's audit tool **40/40**. Verdict: **LGTM** —
   recommend owner/integrator cherry-pick `1a51af47` on top of `91579662`.
5. **Limits**: host-only verification; PS4 console/live runtime capture **BLOCKED** (no console
   hardware). `fix12a_agent47_original_kismet_probe.py` was not re-run (raw original probe JSON
   not on this RDP); the committed a47/a38 Kismet digest is cited, not independently re-derived.

## Findings

### 1. Original-exe evidence (independently disassembled by agent-44)

`reports/evidence/fix12a/agent-44/disasm_excerpt.txt` (capstone 5.0.7 over the original PE,
sha256 above, image base `0x140000000`; raw-byte checks in
`tools/gameplay/fix12a_agent44_overkill_busted_crosscheck.py`):

- `IsFamOverkill 0x144df26b0`:
  - `0x144df273c 80 ba 20 01 00 00 00` `cmp byte ptr [rdx + 0x120], 0` on PlayerStatus
    (`[subsys+0xb0] -> [+0x340]`); `0x144df2743 je 0x144df2749`, `0x144df2745 mov dl,1`,
    `0x144df2749 xor dl,dl`.
  - `0x144df275f cmp esi,eax` (Fam excess vs margin); `0x144df2761 jl false`;
    `0x144df2763 test dl,dl`; `0x144df2765 jne 0x144df2779` (busted player -> false);
    `0x144df2767 mov al,1`.
  - Margin `0x144df270d..0x144df2724`: rule `[+0xec]` clamped to min 1, default `10`.
  - Excess from `GetExcessAlcohol 0x144daa4d0` at `0x144df26f5`.
- `CalcVictoryCoinReward 0x144ded2b0`:
  - base = level multiplier (`[+0x54]`, default 2, clamp negative 0) * (Fam `[+0x124]` + Player
    `[+0x124]`); `0x144ded350 call 0x144df26b0`; `0x144ded355 test al,al`; `0x144ded357 je
    0x144ded3a1` jumps to the base-only path (`0x144ded3a1`).
  - True path: `0x144ded367 call 0x144daa4d0`; `[rule+0xf0]` (OverkillCoinPerAlcohol, default 5)
    at `0x144ded378`; `0x144ded393 imul rcx,rax`; `0x144ded397 add rcx,rbp`.
- Drink apply (`0x144da9b50`, store at `0x144daa3a2`): `0x144daa389` loads max `[rsi+0x12c]` and
  compares current `[rsi+0x124]`; `0x144daa395 jl 0x144daa46a` (safe), otherwise
  `0x144daa3a2 c6 86 20 01 00 00 01` `mov byte ptr [rsi+0x120], 1`. A bust (including the Player
  in BustBoth) leaves `+0x120 = 1`.
- Committed original vectors agree:
  - `analysis/gameplay/scoring_vectors.json` `H7_U08_005_victory_reward_overkill` (fam 60/40,
    player 10, byte 0): overkill=true, reward=240; `H7_U08_006_victory_reward_overkill_blocked_by_status`
    (same, byte 1): overkill=false, reward=140; `H9_U10_007_overkill_status_byte_nonzero`: false.
  - `analysis/gameplay/bar_rule_vectors.json`: `V125` (target_busted=false, overflow 10, margin 10)
    -> true; `V128` (target_busted=true) -> false.

### 2. Mismatch on owner head 91579662 (confirmed, reproduced)

- `src/gameplay/scoring.cpp:1887` (`evaluate_victory_coin_reward`) and `:2152`
  (`evaluate_overkill`) set `status_obj["byte_0x120"] = JsonValue::make_number(0.0)` unconditionally.
- `src/gameplay/main_game_session.cpp`: `evaluate_overkill` is called at line 2050, `player_busted`
  is computed at line 2089; `evaluate_session_victory_coin` has no player-busted input.
- `apply_fam_overkill` in `src/event_runtime/src/condition_providers.cpp` calls `evaluate_overkill`
  without a bust flag; `RuntimeEngine` observer (`src/ps4_app/runtime_engine.cpp:778`) and
  `scoring_ui::bind_overkill` (`src/scoring_ui/scoring_ui.cpp:643` hardcodes
  `player_status_byte_0x120 = 0`) are likewise uncoupled.
- `tools/gameplay/fix12a_agent44_overkill_busted_crosscheck.py` on clean 91579662:
  `Summary: 24/42 checks passed, 18 failed -> FAIL` (all 24 original-exe/vector/anchor checks PASS;
  the 18 port wiring/regression checks FAIL). Evidence:
  `reports/evidence/fix12a/agent-44/crosscheck_owner_head.json`.
- End-to-end pre-fix reproduction: temporarily appended a `DG_TEST` with a16's exact BustBoth
  assertions (Player 14/14 +1 -> 15/14 busted, Fam 15/6 +1 -> 16/6 excess 10, Rule 0 drink 10) to
  `tests/gameplay/test_main_game_session_results.cpp`, rebuilt `dg_gameplay_session_tests` on
  owner-head sources and ran it (full output in
  `reports/evidence/fix12a/agent-44/prefix_bust_both_repro_output.txt`):
  - `ctx.overkill_excess == 0 (got 10 vs 0)`
  - `overkill` trace expected `overkill=false` (owner head recorded `overkill=true`)
  - `victory_coin` expected `base=62 coins=62`, `!base=112`, `add_coin amount=62` -> failed
  - `rig.progress->coin() == 62 (got 112 vs 62)`
  - `Summary: 62/63 tests passed, 6 failed checks`
  - Then reverted the temporary test (`git checkout -- tests/gameplay/test_main_game_session_results.cpp`).

### 3. Agent-16 fix review (branch `agent-16/help-fix12a @ 1a51af47`)

Commit `1a51af47df960ae0681cc63f029b238587ffdda8` is one commit on top of 91579662 (merge-base
91579662), touching 27 files, all text/source/tests/evidence (no binaries or original media):
source changes in `src/gameplay/scoring.{h,cpp}`, `src/gameplay/main_game_session.cpp`,
`src/event_runtime/{include/dg/event_runtime/condition_providers.hpp,src/condition_providers.cpp,
include/dg/event_runtime/event_router.hpp,src/event_router.cpp}`,
`src/ps4_app/runtime_engine.cpp`, `src/scoring_ui/scoring_ui.{h,cpp}`; tests in
`tests/gameplay/test_scoring.cpp`, `tests/gameplay/test_main_game_session_results.cpp`,
`tests/event_runtime/test_event_router.cpp`, `tests/scoring_ui/test_scoring_ui.cpp`; audit tool
`tools/gameplay/fix12a_agent16_overkill_busted_audit.py` (sha256
`cca8f525a75150ff62607999a9b054f6398be0fa61f05622f056a7a4cd94a381`) + report/evidence.

Review points (all verified against the disassembly above):

- `VictoryCoinInput::player_busted` (default false) -> `evaluate_victory_coin_reward` sets
  `status_obj["byte_0x120"] = input.player_busted ? 1.0 : 0.0`; `evaluate_overkill(...,
  bool player_busted=false)` feeds the same value into the recovered reference predicate, so
  `hooks.overkill_predicate` receives the busted-gated reference and the `+5*excess` term is
  skipped exactly when `IsFamOverkill` is false (matches `0x144ded357 je 0x144ded3a1`).
- `CheerState::on_enter` now resolves `player_busted`/`fam_busted` right after
  `apply_intoxication_delta` (before `evaluate_overkill`), publishes `ctx.last_player_busted`
  before `on_overkill_evaluated`, passes `player_busted` into `evaluate_overkill`, and sets
  `ctx.overkill_excess = 0` when busted. `evaluate_session_victory_coin` forwards
  `ctx.last_player_busted`.
- All secondary paths are covered: full-round `StoryScriptRunner` wrapper passes
  `ctx.last_player_busted` into `apply_fam_overkill`; `apply_fam_overkill` forwards to
  `evaluate_overkill`; `RuntimeGameplayService::apply_battle_overkill` forwards;
  `RuntimeEngine::launch_gameplay` observer passes `ctx.last_player_busted`; `bind_overkill`
  accepts `player_busted` and sets `player_status_byte_0x120`.
- New optional parameters default to `false`, so existing call sites remain source-compatible.
- No other production hardcode remains: `git grep -n "player_status_byte_0x120" -- src` shows
  only `recovered_result_composition.cpp` (already reads the input field) and the fixed
  `scoring_ui.cpp`; `scoring_recovered.cpp` already required/checked `byte_0x120`.
- Tests added cover the predicate, the coin formula, the event-router state, `bind_overkill`, and
  the end-to-end BustBoth `CS_Battle_Draw` coin (base 62 not 112). No owner pins changed and no
  trace hash changed.
- No blocking issue found in the diff. One out-of-scope advisory: the Last-Call reference policy in
  `src/gameplay/bar_rules.cpp:2890` still calls `is_fam_overkill(..., target_busted=false, ...)`;
  the original drink-apply function `0x144da9b50` has no call to `IsFamOverkill 0x144df26b0` (its
  call sites are `0x144d2398e` wrapper, `0x144d9156e` condition, `0x144ded350` CalcVictoryCoinReward,
  `0x144df7f66`), so U06/U21 Last Call policy should be validated separately; not part of fix12a's
  F1/F2 coin/reward acceptance.

### 4. Owner exact-head rerun with local exe (baseline before applying a16)

All run on clean `91579662` in `work\a44_fix12a_build`:

| Check | Result |
| --- | --- |
| `ctest --test-dir work\a44_fix12a_build --output-on-failure -j 4` | 205/205 passed, exit 0 |
| `dg_gameplay_session_tests.exe` | 62/62 tests, 0 failed checks |
| `dg_scoring_tests.exe` | 17/17 tests, 0 failed checks |
| `dg_fix12_agent9_saved_progress_bridge_tests.exe` | all passed |
| `dg_fix12_agent51_overkill_bridge_tests.exe` | PASS |
| `dg_gameplay_session_trace.exe full_round --seed 20261229` | 598 entries, ticks=153, hash=84d8b725fc947348 |
| `dg_gameplay_session_trace.exe full_round --seed 12345` | 598 entries, ticks=153, hash=e8295db5d337a882 |
| `dg_playthrough.exe --repo-root repo --out work\pt_a44` | ok=1 records=770 body=768 final_tick=2795 screen=load sha256=a079ce1b51189c0b977fe4e5133f6faf527a3a66a65227db30c38b8b19928f77 |
| `p20_trace_tool.py check-golden` | PASS |
| `p20_agent47_scoring_flow_audit.py` | 79/79 PASS |
| `fix12_pin_consistency_audit.py --repo-root . --build-dir ...` | verdict=PASS, 0 failed |
| `fix12_agent9_save_load_f2_f7_audit.py` | pass=1 checks=26/26 skipped=0 errors=0 |
| `fix12a_agent19_result_command_audit.py` | PASS 1 run, 7 checks, 0 mismatches (hash 84d8b725fc947348) |
| `fix12a_agent28_abort_callback_audit.py` | 45/45 |
| `fix12_agent53_f2_markfamwon_polarity_audit.py --repo . --exe <exe>` | checked=36 passed=36 failed=0 skipped=0 -> PASS |
| `fix12_script_command_spec.py --repo . --exe <exe>` | PASS: 81 script checks, 7 exe checks |
| `fix12_condition_default_probe.py --repo . --exe <exe>` | 11/11 offline, 7/7 exe checks PASS |
| `fix12a_agent56_restart_audit.py --repo . --exe <exe> --json` | passed=26 failed=0, exit 0 |
| `fix12a_agent52_polarity_bridge_audit.py --repo-root . --original-root C:/dgps4-cache/original` | 42/42 PASS |
| `fix12_agent6_coin_flow_order_audit.py --repo .` | 93/93 PASS |
| `fix12_agent57_overkill_branch_audit.py` | 17/17 PASS |
| `fix12_agent57_overkill_exe_audit.py --exe <exe>` | 8/8 PASS |
| `p20_agent21_reference_flow/run_reference_flow.py --runs 2` | records=818 bytes=146463 sha256=e11f4bbe267915424eb89d1c14a4680f7038263a9c75ea1d4ee381728bae0219 deterministic=true checks=63 passed |
| `python -X utf8 -m unittest discover -s tests/parity -p "test_*.py"` | Ran 407 tests OK (skipped=4) |

### 5. Post-fix verification (owner head + a16 diff = verified tree)

Applied `git diff 91579662..origin/agent-16/help-fix12a -- src tests tools/gameplay/fix12a_agent16_overkill_busted_audit.py`
(`git apply --check` clean; patch sha256 `8c58b96d54f9c2d1669f35dbd11c9505312885cc4d74399a5ee8a37a38040b74`),
rebuilt (`cmake --build work\a44_fix12a_build -j 4` -> 76 steps, exit 0), then:

| Check | Result |
| --- | --- |
| `dg_scoring_tests.exe` | 18/18 |
| `dg_gameplay_session_tests.exe` | 63/63 |
| `dg_event_runtime_tests.exe` | 96 test(s) run, 0 failed |
| `dg_scoring_ui_tests.exe` | 11/11 |
| `dg_scoring_ui_p16_agent29_tests.exe` | 10/10 |
| `ctest -j 4` | 205/205 (100%) |
| r15 trace seeds 20261229 / 12345 | 598/153/84d8b725fc947348 and 598/153/e8295db5d337a882 (unchanged) |
| `dg_playthrough.exe` + golden + scoring audit | 770 records / 768 body / tick 2795 / sha256 a079ce1b... ; golden PASS; 79/79 PASS |
| `fix12_pin_consistency_audit.py` | verdict=PASS |
| `fix12_agent9_save_load_f2_f7_audit.py` | 26/26 |
| `fix12a_agent19_result_command_audit.py` | PASS 1 run, 7 checks, 0 mismatches |
| `fix12a_agent28_abort_callback_audit.py` | 45/45 |
| `run_reference_flow.py --runs 2` | 818 records / 146463 bytes / e11f4bbe... / checks=63 passed / deterministic=true |
| `unittest discover -s tests/parity` | Ran 407 tests OK (skipped=4) |
| `tools/gameplay/fix12a_agent16_overkill_busted_audit.py` (run by a44) | 40/40 passed, 0 failed |
| `tools/gameplay/fix12a_agent44_overkill_busted_crosscheck.py --label a16-fix-applied` | 42/42 passed, 0 failed -> PASS |

A16's commit was also diff-compared against the tested working tree on the touched paths
(`git diff origin/agent-16/help-fix12a -- src tests`): empty (source/tests identical; a16's audit
tool file sha256 matched `cca8f525...`). Afterwards the working tree was restored to owner head
(`git checkout -- src tests`, removed the untracked a16 tool), leaving only agent-44's own
cross-check tool, report and evidence; no source changes are carried on this helper branch.

## Changes

Added on branch `agent-44/help-fix12a` (based at owner head 91579662):

- `tools/gameplay/fix12a_agent44_overkill_busted_crosscheck.py` — stdlib-only independent audit:
  PE parse + original-exe sha256/image-base + 10 raw instruction-byte checks + 3 call-target
  checks (IsFamOverkill/CalcVictoryCoinReward/GetExcessAlcohol), committed vector checks
  (`H7_U08_005`/`H7_U08_006`/`H9_U10_007`, bar_rule `V125`/`V128`), independent reference arithmetic
  for the BustBoth/facade cases, and 18 port source/test wiring checks. Exits 1 with 18 failures on
  owner head, 0 with 42/42 on the a16-patched tree.
- `reports/helpers/fix12a-agent-44.md` — this report.
- `reports/evidence/fix12a/agent-44/`:
  - `verification_summary.json` (structured metrics, hashes, commands),
  - `crosscheck_owner_head.json` (24/42 FAIL), `crosscheck_a16_applied.json` (42/42 PASS),
  - `prefix_bust_both_repro_output.txt` (owner-head 6-failure reproduction),
  - `a16_audit_tool_run_by_a44.json` (40/40),
  - `fixed_pin_audit.json`, `fixed_a9_audit.json`, `fixed_ref_flow_evidence.json`,
  - `disasm_excerpt.txt` (independent original-exe disassembly excerpt).

No production source files were modified by agent-44; the a16 fix remains on
`agent-16/help-fix12a` for the owner/integrator to cherry-pick.

## Verification

All commands were run from `C:\dgps4-a44` / `C:\dgps4-a44\repo` with build directory
`C:\dgps4-a44\work\a44_fix12a_build` (CMake configure:
`cmake -S repo -B work\a44_fix12a_build -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_C_COMPILER=C:/mingw64/bin/gcc.exe -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe`).
Key commands (exact outputs and counts are in the tables above and in
`reports/evidence/fix12a/agent-44/verification_summary.json`):

```powershell
cmake --build work\a44_fix12a_build -j 4
ctest --test-dir work\a44_fix12a_build --output-on-failure -j 4
work\a44_fix12a_build\bin\dg_gameplay_session_tests.exe
work\a44_fix12a_build\bin\dg_scoring_tests.exe
work\a44_fix12a_build\bin\dg_event_runtime_tests.exe
work\a44_fix12a_build\bin\dg_scoring_ui_tests.exe
work\a44_fix12a_build\bin\dg_scoring_ui_p16_agent29_tests.exe
work\a44_fix12a_build\bin\dg_gameplay_session_trace.exe full_round --seed 20261229
work\a44_fix12a_build\bin\dg_gameplay_session_trace.exe full_round --seed 12345
work\a44_fix12a_build\bin\dg_playthrough.exe --repo-root repo --out work\pt_a44
python tools\gameplay\fix12a_agent44_overkill_busted_crosscheck.py --json <out>
python tools\gameplay\fix12a_agent16_overkill_busted_audit.py --repo . --json > <out>
python tools\parity\fix12_pin_consistency_audit.py --repo-root . --build-dir ..\work\a44_fix12a_build
python tools\parity\fix12_agent53_f2_markfamwon_polarity_audit.py --repo . --exe <exe>
python tools\parity\p20_agent21_reference_flow\run_reference_flow.py --repo-root . --build-dir C:\dgps4-a44\work\a44_fix12a_build --runs 2
python -X utf8 -m unittest discover -s tests/parity -p "test_*.py"
```

Console / live PS4 runtime capture: **BLOCKED** (not performed; host-only). Original-Kismet raw
probe re-run: not performed (probe JSON absent on this RDP; a47/a38 committed digests cited).
Original exe shortcut: `C:\dgps4-cache\original` contains only the shipping exe (copied from peer
agent-14); cooked data probes were therefore limited to committed vectors and exe bytes.

## Handoff / Next steps

- Agent-25 / agent-20 / integrator: cherry-pick `1a51af47df960ae0681cc63f029b238587ffdda8`
  (`origin/agent-16/help-fix12a`) onto `agent-25/fix12a` / merged `agent-20/fix12` tree. It is one
  commit on top of `91579662`, no conflicts expected (only additive defaulted parameters and tests),
  and all host pins/hashes remain unchanged. Re-run `fix12_pin_consistency_audit.py` once on the
  final merged tree as usual.
- Agent-16: fix verified; no changes requested. Suggested (optional) follow-up for the integrator:
  add the player-busted blocked-reward case to `dg_p16_agent47_scoring_facade_tests` if a
  facade-vs-`scoring_vectors.json` (status byte 1) parity test is desired.
- Follow-up (out of fix12a scope): validate the U06/U21 Last Call policy in
  `bar::apply_intoxication_delta` (`src/gameplay/bar_rules.cpp:2890`, currently
  `target_busted=false`) against the original runtime, since `IsFamOverkill 0x144df26b0` is not
  called from the original drink-apply function `0x144da9b50`.
- PS4 console capture of the T26/T27 coin flow remains PENDING/BLOCKED on hardware.
