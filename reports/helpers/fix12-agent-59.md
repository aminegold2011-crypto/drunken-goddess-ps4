# fix12 helper agent-59 — independent verification of owner final head + integration of pending verified fixes

## Summary

Independent helper verification of the `fix12` final integration owner head
`origin/agent-20/fix12` @ `af2ddd78458ae5eb3d7feb75f4518c10e05eeb44` (unchanged
during verification; fetched 2027-01-01) for the Drunken Goddess Reflux faithful
PS4 port (Wave 5). The owner head is functionally green on all existing gates,
but it still contains three confirmed, already-verified helper defects/fixes
plus one missing guard/report correction. This branch (`agent-59/help-fix12`)
integrates those four pending fixes on top of `af2ddd78` and re-verifies the
combined tree from a clean Release Ninja build on the original shipping exe
`C:\dgps4-cache\original\...\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
(sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
151,393,064 bytes).

Result on combined head `2cba7575ee6d45699150cca39239e741e80bb2da`:
**ctest 205/205, all targeted tests/audits PASS, pins unchanged (r15 598/153/
`84d8b725fc947348`, p20 770/768/106,429 B `a079ce1b...`, reference flow 818/
146,463 B `e11f4bbe...`)**. PS4 console verification remains **0/12 BLOCKED**
(no console); `B_RUNTIME_CAPTURE`, `B_BP_BYTECODE`, `B_RETRY_OPTION_BYTES` stay
blocked exactly as documented by the owner.

## Findings

1. **IsFamOverkill player-busted (`+0x120`) bug confirmed on owner `af2ddd78`.**
   Own Capstone disassembly of the original exe (`reports/evidence/fix12/
   agent-59/original_exe_overkill_disasm_agent59.txt`):
   - `IsFamOverkill` `0x144df26b0`: `0x144df273c cmp byte ptr [rdx+0x120],0` →
     `0x144df2745 mov dl,1` → `0x144df2763 test dl,dl; jne 0x144df2779` (return
     false). Player status `[rcx+0x340]` is the live DrinkerStatus; busted player
     suppresses Fam overkill.
   - `CalcVictoryCoinReward` `0x144ded2b0`: `0x144ded350 call IsFamOverkill`,
     `0x144ded355 test al,al; 0x144ded357 je 0x144ded3a1` skips the
     `+5 * excess` bonus branch; direct `E8` callers of IsFamOverkill are
     `0x144d2398e`, `0x144d9156e`, `0x144ded350`, `0x144df7f66`.
   - On `af2ddd78`, `src/gameplay/scoring.cpp:1887` and `:2152` hardcode
     `status_obj["byte_0x120"] = JsonValue::make_number(0.0);` and
     `evaluate_overkill` was called before `player_busted` was computed, so
     BustBoth over-awarded the Fam overkill bonus (known 112 vs 62/68 coin
     mismatch). Fixed lines now emit `input.player_busted ? 1.0 : 0.0`.
2. **a28 abort audit drift on owner `af2ddd78`.** `fix12a_agent28_abort_callback_
   audit.py` was 44/45 on owner because it still expected the older 5-arg
   `CS_Battle_GameOver` callback while final tree has the 6-arg signature.
   With agent-33's fix: **45/45**.
3. **a14 ending token / persist-failure truthfulness.** Original `AchieveEnding`
   `0x144e051a0`: entry `test edx,edx; je ret` ignores only id `0`; subsystem
   array `[rbx+0x3d8]+0x168` dedupes with raw int32 compare `cmp dword ptr
   [rdx], edi` (`0x144e05310`) and appends raw int32 `mov dword ptr
   [rax+rcx*4], edi` (`0x144e05340`) with no non-negative filter. SearchRuntime
   must round-trip the same int32 contract; persist failure must not be reported
   as written back. Decoded scripts use positive IDs 1, 2, 11, so no content
   mismatch, but the contract is now faithfully int32.
4. **a13 duplicate-test guard + corrected `fix12b.md` missing from owner.**
   Taken as-is (`check_duplicate_dg_tests.py`: 460 scanned, 460 distinct, 0
   duplicates, PASS). `reports/tasks/fix12b.md` conflict resolved to the
   `2d999c83` version (corrected a45/a42 summary); `docs/parity_playthrough.md`
   legacy row not touched (pin audit reports it only as advisory LEGACY).
5. **Not missed per review:** `bar_rules.cpp` `is_fam_overkill(..., false, ...)`
   is the bar-rule reference path (no player status in that API); recovered
   `calc_victory_coin_reward` already keys off `status.byte_0x120` and is
   independent. `event_router.cpp:621` / `main_game_session.cpp:752` keep `>0`
   gates on event/callback ending ids, while decoded scripts only carry positive
   IDs; noted as harmless legacy narrowing, not a live mismatch.

## Changes

Commits on `agent-59/help-fix12` on top of owner `af2ddd78`:

| Commit | Origin | Content |
| --- | --- | --- |
| `ef083141` | agent-21 `9480e9de` | IsFamOverkill player-busted (`+0x120`) fix in scoring/hooks/Cheer/event-runtime/scoring_ui + tests + evidence |
| `d10a929d` | agent-14 `5c0b84ec` | SearchRuntime int32 ending token round-trip + persist-failure writeback truthfulness + bridge test + a52 audit update |
| `73b00cc0` | agent-33 `433895ca` | a28 abort audit accepts final 6-arg `CS_Battle_GameOver` callback |
| `2cba7575` | a13 `2d999c83` | `tools/gameplay/check_duplicate_dg_tests.py` + corrected `reports/tasks/fix12b.md` |

Added by this helper: `reports/evidence/fix12/agent-59/` (own Capstone
disassembly of IsFamOverkill / CalcVictoryCoinReward / AchieveEnding, overkill
probe rerun, copied audit JSONs, `verification_summary_agent59.json`) and this
report. No source code was modified beyond the four cherry-picked helper fixes.
Diff vs owner: 35 files, +3667/−79.

## Verification

All commands run fresh on the combined tree (build dir
`C:\dgps4-a59\work\a59_fix12\build`, Release Ninja, `g++` mingw64):

| Check | Command | Result |
| --- | --- | --- |
| Build | `cmake --build work\a59_fix12\build -j 8` | 673/673 steps OK |
| CTest | `ctest --test-dir work\a59_fix12\build --output-on-failure -j 8` | **205/205 passed**, 0 failed (27.87 s) |
| Session | `dg_gameplay_session_tests.exe` | **70/70** |
| Scoring | `dg_scoring_tests.exe` / `dg_scoring_recovered_tests.exe` | 18/18; 476/476 + 19/19 |
| Event runtime | `dg_event_runtime_tests.exe` | 98 run, 0 failed |
| Scoring UI | `dg_scoring_ui_tests.exe` / recovered | 11/11; 2/2 |
| Bridges | agent51 overkill bridge / agent9 saved progress / story event | PASS; all passed (incl. new int32 + persist-fail tests); 6/6 |
| Playthrough x2 | `dg_playthrough.exe --repo-root repo --out runN.json --trace runN.trace.jsonl` | 770 records/768 body/final_tick 2795, 106,429 B, sha256 `a079ce1b51189c0b977fe4e5133f6faf527a3a66a65227db30c38b8b19928f77` both runs identical |
| p20 trace/golden | `p20_trace_tool.py validate` / `check-golden` / `run_parity.py validate` | PASS / PASS / VALID, 12 screens |
| p20 scoring flow | `p20_agent47_scoring_flow_audit.py --trace run1...` | 79/79 PASS |
| Pin consistency | `fix12_pin_consistency_audit.py --repo-root . --build-dir ...` | **PASS 40 checked, 0 stale/missing**, 3 artifacts OK |
| par03 boundary | `par03_boundary_audit.py --vectors ... --harness ...` | 171/171 + 7/7 defect probes, BOUNDARY_PASS |
| par03 independent exe | `par03_independent_exe_audit.py --exe <orig> --candidate-root . --data-dir analysis\gameplay\extracted\data` | **216/216**, verdict PASS |
| p07 vectors vs exe | `p07_validate.py --exe <orig>` | 476/476, 111/111, 88/88 + 14/14, **OVERALL PASS** |
| abort audit | `fix12a_agent28_abort_callback_audit.py --json ...` | **45/45** |
| duplicate tests | `check_duplicate_dg_tests.py --tests-dir tests` | 460 tests, 460 distinct, **0 duplicates, PASS** |
| overkill audits | `fix12_agent57_overkill_exe_audit.py` / `_branch_audit.py` | 8/8 PASS (incl. `+0x120` anchor); 17/17 PASS |
| polarity/coin/script/cond | a53 / a6 coin flow / script spec / condition default probe | 36/36; 93/93; 81+7; 11+7 PASS |
| result command | `fix12a_agent19_result_command_audit.py` | 7 checks, 0 mismatches, trace `84d8b725fc947348` |
| polarity bridge (a14) | `fix12a_agent52_polarity_bridge_audit.py` | 42/42 PASS |
| save/load f2/f7 | `fix12_agent9_save_load_f2_f7_audit.py --build-dir ... --repo-root .` | 26/26, pass=1 |
| reference flow | `p20_agent21_reference_flow\run_reference_flow.py --build-dir ... --runs 2` | 818 records, 146,463 B, sha256 `e11f4bbe267915424eb89d1c14a4680f7038263a9c75ea1d4ee381728bae0219`, 63/63 checks |
| A/B overkill probe | Compiled `reports/evidence/fix12/agent-21/overkill_player_busted_probe.cpp` against combined libs and ran | **23/23 PASS, 0 FAIL**: BustBoth player_busted → overkill=false, coins 5→73 (not over-awarded); BustBartender control coins 5→96; recovered model `byte_0x120=0` → 94, `=1` → 44; bridge `apply_fam_overkill(busted=true)` → false |
| Kismet probe | `fix12a_agent47_original_kismet_probe.py --probe-json <committed digest>` | **0/6 locally** — requires fresh `state_probe` dump of original `.uassets` (not committed); not counted as pass. a47 committed digest from its own original-cache RDP remains Kismet evidence |

Original-exe checks use the verified hash above. Evidence:
`reports/evidence/fix12/agent-59/verification_summary_agent59.json` plus raw
disassembly/probe/audit files.

## Handoff / Next steps

- **Owner a20:** merge/cherry-pick `agent-59/help-fix12` @ `2cba7575` (or the
  four source commits `ef083141`, `d10a929d`, `73b00cc0`, `2cba7575`) into
  `agent-20/fix12`; no pin refresh is required (pins and playthrough hashes are
  byte-identical to owner `af2ddd78`), only the single already-applied pin
  refresh on the final merge remains as owner documented.
- `af2ddd78` should **not** be declared final closure without these four
  commits: it still over-awards BustBoth coins, fails the a28 audit 44/45, and
  lacks the int32 ending contract, duplicate guard, and corrected fix12b report.
- **Still BLOCKED / not verified here:** PS4 hardware/console run and live
  original runtime capture (0/12 console tests), `B_RUNTIME_CAPTURE`,
  `B_BP_BYTECODE`, `B_RETRY_OPTION_BYTES`, and the Kismet probe rerun (needs a
  fresh original-asset `state_probe` dump). Owner residual items (Ending_02
  `CS_EVENT_100_00`, `B_SHOW_GROWTH_LEFT`/ShowGrowthScreen unhandled,
  WB_Ending_Kari Delay(5.0) tick collapse, docs `docs/parity_playthrough.md`
  769-vs-770 stale row) remain open and are not claimed fixed.
