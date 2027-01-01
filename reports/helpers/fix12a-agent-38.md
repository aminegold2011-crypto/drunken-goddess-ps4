# fix12a — agent-38 helper: independent original-exe and Kismet re-verification of the final owner tree (91579662)

## Summary

Independent helper verification of fix12a owner agent-25's final integration
commit `91579662` (branch `origin/agent-25/fix12a`), merged onto my branch
`agent-38/help-fix12a` (merge HEAD `f3015057`; parent merges `75f639dc`,
`441f7bce`). The owner RDP did not have `C:\dgps4-cache\original`, so the
owner report left the original-exe and original-Kismet re-probes as explicit
handoff items. This RDP has the extracted original shipping build
(`C:\dgps4-cache\original`, exe sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
151,393,064 B), and I re-ran all of those checks plus a fresh
`tools/gameplay/state_probe` dump of the five original assets.

Result: **no port-vs-original mismatch found and no production source/test
changes were needed.** On the final owner tree: fresh Ninja Release build
exit 0, ctest **205/205 passed**; all owner handoff original-exe audits pass
(a52 **42/42**, a53 **36/36** incl. 19 exe checks, a56 **26/26**, script spec
**81+7**, condition probe **11+7**); fresh original-Kismet probe digest
**22/22** (all check entries identical to a47's committed digest); a9
**26/26**, a28 **45/45**, a6 **93/93**, a19 **7 checks / 0 mismatches**,
a57 **17/17**; p20 playthrough golden **770 records, sha a079ce1b...** and
scoring-flow audit **79/79**; reference flow **818 records, sha e11f4bbe...**,
2 runs byte-identical, **63/63**; parity unittest suite **407 tests OK
(skipped=4)**.

Honest limits: console / live PS4 runtime capture remains **BLOCKED** (no PS4
hardware in this host task; no hardware PASS is claimed). No original game
files or original-derived probe JSON were committed; only the deterministic
digest and small audit outputs are committed.

## Findings

1. **Owner handoff original-exe items now closed (all PASS on this RDP).**
   - `tools\parity\fix12a_agent52_polarity_bridge_audit.py --repo-root .
     --original-root C:\dgps4-cache\original --out ...` -> **42/42 checks,
     pass** (sections `exe`, `kismet`, `port`). Evidence:
     `reports/evidence/fix12a/agent-38/a52_polarity_bridge_audit.json`.
   - `tools\parity\fix12_agent53_f2_markfamwon_polarity_audit.py --repo .
     --exe <original exe> --json-out ...` -> `checked=36 passed=36 failed=0
     skipped=0 -> PASS` (19 `exe.*` checks confirm the original
     `MarkFamWon` 0x144e0d530 returns true iff `bHasWonAgainstFam` +0x1b8
     transitions 0->1 and reset 0x144e106f0 clears it). Evidence:
     `a53_polarity_audit.json` + `.txt`.
   - `tools\gameplay\fix12a_agent56_restart_audit.py --exe <original exe>
     --repo . --json` -> **26 passed, 0 failed** (RestartMainGame
     0x144df5ed0 / +0x459 restart flag, T27 restart behavior). Evidence:
     `a56_restart_audit.json`.
   - `tools\parity\fix12_script_command_spec.py --repo . --exe <original exe>`
     -> `script_checks=81/81 exe_checks=7/7`, canonical sha256
     `9aeead55b88c626f33c6e59b1e382f674469ee595e47ebed338554c2ca670dc3`,
     `PASS: 81 script checks, 7 exe checks` (`script_spec_exe.txt`).
   - `tools\parity\fix12_condition_default_probe.py --repo . --exe <original
     exe>` -> `offline_checks=11/11 exe_checks=7/7`, canonical sha256
     `4fc6828c3d9d18619e6ead4e68ff7af77f9abe50a0816fea8645dab7a75aed44`,
     `PASS: 11/11 offline checks, 7/7 exe checks` (`condition_probe_exe.txt`).
   - Params: `--exe` was
     `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`.

2. **Fresh original-Kismet state_probe (independent of a47's probe file).**
   Built `tools/gameplay/state_probe` (CUE4Parse 1.2.2.202612, `GAME_UE5_8`,
   .NET SDK 10.0.x) and probed the 5 shipping packages
   (`Bacchus/EventScript/Battle/CS_Battle_Draw.uasset`,
   `Bacchus/EventScript/Battle/CS_Battle_Win.uasset`,
   `Bacchus/EventScript/Event/EVENT_010/CS_EVENT_010_00.uasset`,
   `Bacchus/Gameplay/MainGame/State/GA_MainGameState_BustBartender.uasset`,
   `Bacchus/Gameplay/MainGame/State/GA_MainGameState_BustBoth.uasset`):
   loaded 5/5 assets, 0 failed, probe JSON 541,462 B, sha256
   `b1433771e950574f9f104c182da95d6c39a566f457e8cbc10fd3dc5a89aa7ac0`
   (kept out of git in `work\a38_evidence\state_probe_a38.json`).
   `tools\parity\fix12a_agent47_original_kismet_probe.py` on this fresh probe
   -> **22/22 PASS**. Every check object is identical to the committed a47
   digest (`reports/evidence/fix12a/agent-47/original_kismet_probe_digest.json`);
   the only differing field is `probe.probe_sha256` (a47 probe sha
   `8f53290c...`, my fresh probe sha `b1433771...`; usmap sha256
   `d43af4f5...` identical, 1,651,197 B). My digest is committed as
   `original_kismet_probe_digest_a38.json`.

3. **Code review of the final result-flow handlers against decoded Kismet
   (no mismatch found).** Reviewed `src/gameplay/main_game_session.cpp`
   (`apply_battle_result_script_commands`, `BustBartenderState`,
   `BustBothState`, `run_script` 7-arg calls) and
   `src/gameplay/scoring.cpp` (`plan_battle_coin_flow`,
   `battle_coin_flow_runs_add_coin`) against
   `analysis/gameplay/event_scripts_decoded.json` (sha
   `4033434e...`):
   - `CS_Battle_Win`: top-level order AddCoinBattleWin@26, HideCoinUI@53,
     HideOverkillBonus@54, ShowLevelUp@60, StartSearchMode@66; nested
     `If_9` (export 237) gates ShowOverkillBonus@66 behind FamOverkill and
     sits at top-level 25 (immediately before AddCoin@26). Port runs
     ShowOverkillBonus first (only when `overkill_excess > 0`), then the same
     sequence with 1 HideCoinUI.
   - `CS_EVENT_010_00`: If@7 (ShowOverkillBonus) before AddCoin@8,
     HideCoinUI@20, HideOverkillBonus@21, HideCoinUI@41, ShowLevelUp@44,
     StartSearchMode@46. Port plan has count=2 with 1 occurrence after
     HideOverkillBonus, matching the decoded interleave.
   - `CS_Battle_Draw`: AddCoinBattleWin@26, HideCoinUI@30,
     RestartMainGame@45; port executes these inside `run_script` body before
     `script_completed`, then `OnCompleted` transitions to Start (T27).
   - `CS_EVENT_110_00`: only ShowOverkillBonus@39 and AddCoinBattleWin@40,
     both on the FamOverkill true branch (If_1 true -> Jump@76 -> Label_2;
     false -> Jump@22 -> Label_3). Port sets
     `add_coin_battle_win_requires_overkill` and gates ShowOverkillBonus on
     `overkill_excess > 0`. (Script not dispatched in the deterministic full
     round.)
   - `BustBartender` abort/fail callbacks share one no-op recorder matching
     the original `OnFailed @4239` / `OnAborted @4259` store+PopExecutionFlow
     stubs; `BustBoth` abort/fail record `K2_EndAbility @10` with no script
     effects. `on_failed` is `ScriptDone{}` at both call sites (the earlier
     a47 defect is fixed on `91579662`).
   - Saved-progress F2/F7 bridge: launch seeds `fam_won`/achieved endings from
     the save; New Game clears `has_won_against_fam`; a17 write-back persists
     post-round progress (confirmed by a9 26/26 and bridge tests).

4. **Verification of pinned traces/goldens on my own build.**
   `dg_gameplay_session_trace full_round --seed 20261229` -> 598 entries,
   153 ticks, hash `84d8b725fc947348`; `--seed 12345` -> 598 entries, 153
   ticks, hash `e8295db5d337a882`. p20 host playthrough from my ctest build
   (`work\fix12a_a38_build\tests\playthrough\cli_out\trace.jsonl`) -> 770
   records (768 body), 106,429 B, sha256
   `a079ce1b51189c0b977fe4e5133f6faf527a3a66a65227db30c38b8b19928f77`;
   `p20_trace_tool.py check-golden` PASS; `p20_agent47_scoring_flow_audit.py`
   **79/79 PASS**. Reference flow
   (`p20_agent21_reference_flow\run_reference_flow.py --runs 2`) -> 818
   records, 146,463 B, sha256
   `e11f4bbe267915424eb89d1c14a4680f7038263a9c75ea1d4ee381728bae0219`,
   `deterministic=true checks=63 passed`.

5. **Environment issue (not a port defect):** on this RDP the parity unittest
   initially failed 1/407 in the writer_scan test because Python `capstone`
   was missing (`No module named 'capstone'`, probe canonical sha mismatch).
   After `pip install capstone pefile` (`capstone 5.0.7`, `pefile 2024.8.26`)
   the full suite is **Ran 407 tests in 147.228s, OK (skipped=4)**. Owner's
   RDP reported 407 OK with skipped=8 (different skip count reflects local
   environment/tool availability only). Fresh parity RDPs need capstone and
   pefile installed before running this suite.

## Changes

No production source, test, or tool changes were required: all audited port
behavior already matches the original evidence on the final owner head.

Added on branch `agent-38/help-fix12a` (commit after `f3015057`):

- `reports/helpers/fix12a-agent-38.md` (this report).
- `reports/evidence/fix12a/agent-38/` (100,627 B total, derived evidence only,
  no original game files):
  - `original_kismet_probe_digest_a38.json` — fresh state_probe digest
    (22/22).
  - `a52_polarity_bridge_audit.json` — 42/42 with original root.
  - `a53_polarity_audit.json` / `.txt` — 36/36 with original exe.
  - `a56_restart_audit.json` — 26/26 with original exe.
  - `script_spec_exe.txt` — 81 script + 7 exe checks PASS.
  - `condition_probe_exe.txt` — 11 offline + 7 exe checks PASS.
  - `a9_save_load_audit.json` / `.txt` — 26/26 PASS with my build dir.
  - `a19_result_command_audit.json`, `a28_abort_audit.json`,
    `a57_overkill_branch_audit.json`.
  - `p20_scoring_flow_audit.json`, `reference_flow_evidence.json`.
  - `parity_unittests.txt` — 407 tests OK (skipped=4).

## Verification

Environment: Windows RDP `C:\dgps4-a38`, MinGW g++ 14.2.0, CMake 3.31.6,
Ninja, Python 3.12.10 (+ `capstone 5.0.7`, `pefile 2024.8.26`), .NET SDK
10.0.x. Original cache present at `C:\dgps4-cache\original`.

```powershell
# Fresh build of final owner tree merged into agent-38/help-fix12a (f3015057)
cmake -S repo -B work\fix12a_a38_build -G Ninja -DCMAKE_BUILD_TYPE=Release `
  -DDG_BUILD_TESTS=ON -DCMAKE_C_COMPILER=C:/mingw64/bin/gcc.exe `
  -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe
cmake --build work\fix12a_a38_build -j 8                   # exit 0
ctest --test-dir work\fix12a_a38_build --output-on-failure -j 4
  # 100% tests passed, 0 tests failed out of 205
work\fix12a_a38_build\bin\dg_gameplay_session_tests.exe    # Summary: 62/62 tests passed
work\fix12a_a38_build\bin\dg_scoring_tests.exe             # Summary: 17/17 tests passed
work\fix12a_a38_build\bin\dg_fix12_agent9_saved_progress_bridge_tests.exe  # all passed
work\fix12a_a38_build\bin\dg_fix12_agent51_overkill_bridge_tests.exe       # PASS

# Original-exe / original-asset audits (exe sha256 9c657b78...)
python tools\parity\fix12a_agent52_polarity_bridge_audit.py --repo-root . `
  --original-root C:\dgps4-cache\original --out work\a38_evidence\a52_audit.json        # 42/42 PASS
python tools\parity\fix12_agent53_f2_markfamwon_polarity_audit.py --repo . `
  --exe <orig exe> --json-out work\a38_evidence\a53_audit.json                          # 36/36 PASS
python tools\gameplay\fix12a_agent56_restart_audit.py --exe <orig exe> --repo . --json  # 26 passed, 0 failed
python tools\parity\fix12_script_command_spec.py --repo . --exe <orig exe> --quiet      # 81/81 script, 7/7 exe PASS
python tools\parity\fix12_condition_default_probe.py --repo . --exe <orig exe>          # 11/11 offline, 7/7 exe PASS

dotnet build tools\gameplay\state_probe\StateProbe.csproj -c Release
dotnet run --project tools\gameplay\state_probe -c Release --no-build -- `
  --out work\a38_evidence\state_probe_a38.json --assets "@work\a38_assets.txt"
  # loaded=5 failed=0, 541462 B, sha256 b1433771e950574f9f104c182da95d6c39a566f457e8cbc10fd3dc5a89aa7ac0
python tools\parity\fix12a_agent47_original_kismet_probe.py `
  --probe-json work\a38_evidence\state_probe_a38.json `
  --out work\a38_evidence\a47_probe_digest_a38.json                                      # 22/22 PASS

# Port/audit re-runs on the final tree and my build
python tools\parity\fix12_agent9_save_load_f2_f7_audit.py --repo-root . `
  --build-dir work\fix12a_a38_build --out work\a38_evidence\a9_audit.json      # pass=1 checks=26/26
python tools\gameplay\fix12a_agent28_abort_callback_audit.py --json work\a38_evidence\a28_audit.json  # 45/45
python tools\parity\fix12_agent6_coin_flow_order_audit.py --repo . --quiet     # PASS 93/93
python tools\parity\fix12_agent57_overkill_branch_audit.py --json-out work\a38_evidence\a57_audit.json # 17/17 PASS
python tools\parity\fix12a_agent19_result_command_audit.py --repo . `
  --json-out work\a38_evidence\a19_audit.json --quiet   # PASS 1 run, 7 checks, 0 mismatches, hash 84d8b725fc947348
python tools\parity\fix12_pin_consistency_audit.py --repo-root . `
  --build-dir work\fix12a_a38_build                                      # PASS 40 checked, 0 stale/missing
python tools\parity\p20_agent47_scoring_flow_audit.py `
  --trace work\fix12a_a38_build\tests\playthrough\cli_out\trace.jsonl    # checks 79/79 PASS
python tools\parity\p20_trace_tool.py check-golden --trace <same trace> `
  --golden analysis\parity\p20_trace_golden.json                         # PASS sha a079ce1b... 770 records
python tools\parity\p20_agent21_reference_flow\run_reference_flow.py --repo-root . `
  --build-dir work\fix12a_a38_build --work-dir work\ref_flow_a38 --runs 2 `
  --output work\ref_flow_trace_a38.jsonl --evidence work\a38_evidence\ref_flow_evidence_a38.json
  # records=818 bytes=146463 sha256=e11f4bbe... runs=2 deterministic=true checks=63 passed
python -X utf8 -m unittest discover -s tests/parity -p "test_*.py"
  # Ran 407 tests in 147.228s, OK (skipped=4)
```

Failures/limits observed honestly:

- First parity unittest run (before installing capstone) had 1 failure
  (`writer_scan` missing `capstone`); fixed by installing `capstone 5.0.7` and
  `pefile 2024.8.26` — not a repo change; full suite green afterwards.
- Console / live PS4 runtime capture: **BLOCKED** (host-only task, no PS4
  hardware access). T26/T27 runtime rendering/audio presentation on hardware
  is not verified here; the host MemoryPresentationService/PresentationService
  calls (`out_coin_ui`, `pop_coin_ui`, `WB_OverkillBonus`, etc.) are checked
  against decoded script commands and audit tools only.
- Original-derived probe JSON (`work\a38_evidence\state_probe_a38.json`) and
  work build trees stay uncommitted per repository rules.

## Handoff / Next steps

- Integrator (a20): fix12a owner tip `91579662` is independently verified on
  a machine with the original shipping build; the owner's Handoff original-exe
  checklist is now closed (a52 42/42, a53 36/36, a56 26/26, spec 81+7,
  condition 11+7, fresh Kismet probe 22/22). My branch adds only evidence and
  this report on top of `f3015057`; no code delta to cherry-pick unless the
  report/evidence bundle is wanted on main.
- Console verification remains for the PS4/CI lane: run the PS4 build on
  hardware and capture T26 `CS_EVENT_010_00` / `CS_Battle_Win` and T27
  `CS_Battle_Draw` coin flow (PopCoinUI/OutCoinUI, WB_OverkillBonus,
  RestartMainGame -> Start). Not performed in this host task (BLOCKED).
- Any fresh parity RDP running `tests/parity` needs
  `python -m pip install capstone pefile` first (writer_scan).
