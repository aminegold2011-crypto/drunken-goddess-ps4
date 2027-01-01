# fix12 - helper agent-43: Round 6 independent verification of final owner tree e4803e4d (source 168120a5) + p86 scoring/result/session conformance re-check

## Summary

HELPER round-6 verification of the FINAL owner tree on `origin/agent-20/fix12` @
`e4803e4d575538a8bf11ecc4c0193ae2850bd9c5` ("final owner report" on source
content `168120a5f6b9ec46497091e4d248b481722fbfdc`, tree
`091af13f91d753428a09b00cd41cfd1307001521`). Fetched into an independent
detached worktree `C:\dgps4-a43\work\wt_a43_preview` and freshly built Release
in `C:\dgps4-a43\work\build_a43_preview` (MinGW g++ 15.2.0, CMake 4.5.0, Ninja
1.13.2, Python 3.12.10, `-DDG_BUILD_TESTS=ON`, 125 test/tool exes, re-run
`cmake --build` -> `ninja: no work to do`). Every command below was executed by
agent-43 on this RDP against the freshly built binaries and the ORIGINAL
shipping executable (`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
151,393,064 B, sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`); nothing
was copied from the owner's evidence for the PASS results.

**Verdict: host verification PASS and the owner's post-`af2ddd78` fixes are
real and reproduce, with two remaining OPEN defects found on `e4803e4d`:**

1. **T27 `RestartMainGame` actor-status reset is still missing** (helper a1
   fix `95606468` / a49-line `289db2bc` not integrated). Independent a1 audit
   on `e4803e4d`: **23/31 checks passed, 8 failed**, exit 1. `BustBothState`
   (`src/gameplay/main_game_session.cpp:2919-2937`) restarts the round without
   clearing the six actor-status mirrors, so the next Cheer inherits the bust
   values, whereas the original `RestartMainGame 0x144df5ed0` loops both actor
   slots (`0x144df5f05..0x144df5f5a`), clears `[status+0x120]=0` at
   `0x144df5f36` and calls `0x144dab010(status,0,0)` at `0x144df5f49`
   (current `+0x124`=0, prev `+0x128`=0, ratio `+0x130`, tier `+0x1a0`).
2. **`python tools\assets\compile_story.py --check` fails on a Windows CRLF
   checkout**: exit 1, `story_bundle.json` / `story_index.json` hash mismatch
   (LF-normalized schema vs pinned CRLF schema; a49 round-6 commit `3a820486`
   from a8 `4dbe1b6f` adds an EOL-equivalent check that still requires the
   regenerated artifacts to byte-match the committed pins; not integrated on
   `e4803e4d`). This is a Windows-checkout tooling gap, not a game-logic
   defect.

**All 9 defects reported by helpers against the previous head `af2ddd78` are
fixed on `e4803e4d`** and their audits pass in my fresh runs: a16
IsFamOverkill player-busted gate **40/40**, a28 6-arg abort audit **45/45**,
a49 retry-branch reset gating **72/72**, a52 polarity bridge **42/42**, a53
F2 MarkFamWon polarity **36/36**, a6 coin-flow order **93/93**, a19 result
command order **7/7**, a56 T27 same-round restart **26/26**, a57 event IDs
**7/7** + overkill branch **17/17** + exe **8/8**, f5 evidence **154/154**, a37
growth-widget wiring **59/59**, duplicate-DG guard **144 files / 466 tests /
0 duplicates PASS**, pin audit **54 checked / 0 stale, 3 artifacts OK**
(10 advisory legacy literals), p07 **OVERALL PASS**, par03 independent exe
audit **216/216 PASS**.

**Pins on the final tree are unchanged from the owner report** (my fresh
measurements): r15 full round 20261229 **598 entries / 153 ticks / hash
`84d8b725fc947348`** (37,580 B sha256 `4417b1ab...91ec2`), seed 12345 **598 /
153 / `e8295db5d337a882`** (37,580 B `d59f5e2c...ea9b`); p20 playthrough **770
records / 768 body / 106,429 B / sha256
`a079ce1b51189c0b977fe4e5133f6faf527a3a66a65227db30c38b8b19928f77`**,
final_tick 2795, final_screen `load`, deterministic true; golden 2,624 B sha256
`7e396fa501613d6c7bd70723d2026c204c309f67a7c47ab559c87c05d5f3e107`;
reference flow **818 records / 146,463 B / sha256
`e11f4bbe267915424eb89d1c14a4680f7038263a9c75ea1d4ee381728bae0219` / runs=2
deterministic=true / 63 checks passed**.

**P93-48 / P95-19 p86 scoring/result/session conformance re-check:** host
conformance is green on `e4803e4d` (details under Findings/Verification). No
fixed-ELF PS4 candidate for `e4803e4d` exists on this RDP (host-only check):
the earlier P93-48/P95-19 candidate (`work\p93_pkg_a43`, ELF sha256
`a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7`, PKG
`c1d9a22a...`) was built from the superseded tree `5ad3c14a` with old pins
(560 entries / `be9a6e1a`). Since `e4803e4d` changes source (a16 IsFamOverkill
gating, a49 retry gating, a37 growth-widget consumer, a14 persist/int32,
a2 endings delta), a **fresh fixed-ELF candidate rebuild + PS4 console run is
required and remains BLOCKED/PENDING on Linux PS4 CI** (PS4 hardware 0/12);
the identical pinned traces (`a079ce1b...`, `84d8b725...`, `e11f4bbe...`) mean
the host behavioural conformance that the ELF exercises is unchanged.

## Findings

### Fixed and independently reproduced on `e4803e4d`

| area / previous defect | tool run by agent-43 on `e4803e4d` | result |
| --- | --- | --- |
| a16 IsFamOverkill `player_status[+0x120]==0` gate | `tools\gameplay\fix12a_agent16_overkill_busted_audit.py --repo . --exe <orig> --json` | **40/40 passed, 0 failed** |
| independent C++ repro against final libs | `work\a43_tmp\ev_final\repro_final_overkill.cpp` linked with `libdg_scoring.a` + `libdg_gameplay_data.a` | `evaluate_overkill(16,6,busted=1): overkill=0 excess=10 margin=10`; `reward(alcohol_score=31, overkill_excess=10, busted=1): base=62 coins=62`; non-busted `busted=0`: overkill=1, excess=10 -> coins=112 (original `IsFamOverkill` / `CalcVictoryCoinReward 0x144ded2b0`) |
| a28 abort callback audit (6-arg `CS_Battle_GameOver`, `failed=on_done`) | `tools\gameplay\fix12a_agent28_abort_callback_audit.py --json ...` | **45/45 checks passed** |
| a49 `ResetProgressForNewGame 0x144e106f0` retry-branch gating | `tools\parity\fix12_agent49_retry_branch_progress_audit.py --repo-root . --exe <orig>` | **72/72 PASS** |
| a52 polarity bridge / persist-failure / int32 tokens | `tools\parity\fix12a_agent52_polarity_bridge_audit.py --repo-root . --original-root C:\dgps4-cache\original` | **42/42 PASS** |
| a53 F2 MarkFamWon polarity | `tools\parity\fix12_agent53_f2_markfamwon_polarity_audit.py --repo . --exe <orig>` | **36/36 PASS** |
| a6 coin flow order | `tools\parity\fix12_agent6_coin_flow_order_audit.py --repo . --quiet` | **93/93 PASS** decoded_sha256 `4033434e...dd52c` |
| a19 result command order on committed trace | `tools\parity\fix12a_agent19_result_command_audit.py --repo . --json-out ...` | **PASS 1 run, 7 checks, 0 mismatches (trace hash `84d8b725fc947348`)** |
| a56 T27 same-round restart | `tools\gameplay\fix12a_agent56_restart_audit.py --exe <orig> --repo .` | **26/26 PASS** |
| a57 event IDs / overkill branches / exe | `fix12_agent57_event_id_audit.py`, `fix12_agent57_overkill_branch_audit.py`, `fix12_agent57_overkill_exe_audit.py` | **7/7 PASS**, **17/17 PASS**, **8/8 PASS** (incl. `player_status_byte_0x120_must_be_zero`) |
| fix12 f5 evidence audit | `tools\gameplay\fix12_f5_evidence_audit.py --repo-root .` | **154/154 PASS** |
| a37 growth-widget wiring (new on e4803e4d) | `tools\parity\fix12_agent37_growth_widget_audit.py --repo-root . --exe <orig> --out ...` | **59/59 PASS**, 0 failed; real `GrowthWidgetState` consumer in `src/gameplay/growth_widget_state.h` / session / event_router / runtime_engine (no placeholder; no trace rows; assert never writes `ctx.growth_is_level_up_only`) |
| a54 BustPlayer CFG witnesses | `tools\parity\fix12_agent54_bust_player_cfg.py --probe reports\evidence\fix12\agent-54\a54_bustplayer_stateprobe.json ...` + parity unittest | **27/27 witnesses, 20/20 invariants**, digest `791a876ce1183e4f190ce40712861956fcc84664bf997e77518295e96ca8117c`; **9/9 parity tests OK** |
| duplicate DG test guard (new on e4803e4d) | `python tools\gameplay\check_duplicate_dg_tests.py` | **144 files / 466 tests / 466 distinct / 0 duplicates, RESULT PASS** |
| script command spec & condition defaults | `fix12_script_command_spec.py --repo . --exe <orig>`, `fix12_condition_default_probe.py --repo . --exe <orig>` | **81/81 script + 7/7 exe PASS**; **11/11 offline + 7/7 exe PASS** |
| a2 per-launch endings delta | `tests/ps4_app/test_runtime_engine.cpp` launch2/launch3 regression runs in ctest | passed (ctest 206/206) |

### p86 scoring / result / session conformance re-check (fresh build on `e4803e4d`)

| check | command | result |
| --- | --- | --- |
| full ctest | `ctest --test-dir work\build_a43_preview --output-on-failure -j 8` | **206/206 passed** (100% tests passed, 32.26 s, exit 0), includes `gameplay.fix12_agent37_growth_widget` |
| session / scoring / runtime suites | direct test exes from `work\build_a43_preview\bin` | `dg_gameplay_session_tests` **71/71**, `dg_scoring_tests` **19/19**, `dg_event_runtime_tests` **98 run / 0 failed**, `dg_scoring_recovered_tests` **476/476 + 19/19**, `dg_scoring_ui_tests` **11/11**, `dg_p16_agent47_scoring_facade_tests` **8/8**, `dg_p16_agent37_fam_session_test` **9/9**, `dg_p16_agent12_fam_session_test` **12/12**, `dg_p16_agent32_fam_conformance` **867/867**, `dg_fam_integration_tests` **16 run / 0 failed**, `dg_p87_agent43_level_state_tests` **4075 checks / 0 failures PASSED** |
| pin consistency | `python tools\parity\fix12_pin_consistency_audit.py --repo-root . --build-dir work\build_a43_preview` | **verdict PASS, 54 pins checked, 0 stale/missing**, 3 artifacts OK (r15 trace, p20 trace, p20 golden), 10 advisory legacy literals |
| r15 traces | `dg_gameplay_session_trace.exe full_round` and `--seed 12345` | default **598 entries / 153 ticks / `84d8b725fc947348`**; seed 12345 **598 / 153 / `e8295db5d337a882`** |
| p20 playthrough x2 + golden + determinism | `dg_playthrough.exe --repo-root . --out ... --trace ... --summary ...` twice; `p20_trace_tool.py validate / check-golden / determinism --trace A --trace B --trace analysis\parity\p20_full_playthrough.trace.jsonl`; `run_parity.py validate` | both runs `ok=1 records=770 body_records=768 final_tick=2795 final_screen=load sha256=a079ce1b...`; validate **PASS**, golden **PASS** (2,624 B `7e396fa5...`), determinism **PASS runs=3 identical=true**; run_parity **VALID 770 records all 12 screens** |
| p20 scoring flow audit (a47) | `python tools\parity\p20_agent47_scoring_flow_audit.py --trace ... --json-out ...` | **RESULT PASS (p86 scoring/result transitions conform)** |
| reference flow | `python tools\parity\p20_agent21_reference_flow\run_reference_flow.py --repo-root . --build-dir ... --output ... --evidence ...` | **818 records, 146,463 B, sha256 `e11f4bbe...`, runs=2 deterministic=true, 63 checks passed** |
| agent-31 acceptance | `p20_agent31_acceptance.py run --runner-cmd <JSON argv> --runs 2 --out ...` | **PASS** runs_completed/determinism/acceptance_all_runs; identical traces `a079ce1b...` 106,429 B |
| agent-35 acceptance audit | `python tools\qa\p20_agent35_acceptance_audit.py --repo-root . --binary ...dg_playthrough.exe --out ... --json` | **verdict PASS**, 0 errors |
| agent-9 host integration | `python tools\parity\p20_agent9_host_integration_check.py --repo . --playthrough-exe ... --boot-harness-exe ...dg_boot_harness_cli.exe --build-dir ... --work-dir ... --out ...` | **PASS checks=10 failed=[] skipped=[] gaps=[] trace_sha256 `a079ce1b...` records=770** (with `--build-dir`; without it the optional `linkage` check reports skipped with reason `--build-dir not given`) |
| agent-9 save/load F2/F7 audit | `python tools\parity\fix12_agent9_save_load_f2_f7_audit.py --repo-root . --build-dir ... --work-dir ... --out ...` | **pass=1 checks=26/26 skipped=0 errors=0** |
| AV cue table | `python tools\parity\p20_build_av_cue_table.py --repo . --check` | **OK** sha256 `5c38fa85d3e4673ab0ca9f325ae587b1425e187e7822a691fd504bc08efff052` 25,213 B |
| p16 scoring conformance (agent-5 harness) | `python tools\gameplay\p16_agent5_scoring_conformance.py --harness ...\dg_p16_agent5_scoring_conformance.exe --extra-vectors analysis\gameplay\p16_agent5_extra_vectors.json` | **PASS**: 476/476 p07 exact + 72/72 extra exact (548/548), 0 failed |
| shipped-C++ vs original exe (agent-43 tool) | `python tools\parity\fix12_agent43_cpp_exe_scoring_conformance.py --probe-results reports\evidence\fix12\agent43\cpp_probe43_results.json --harness ...\dg_p16_agent5_scoring_conformance.exe --exe <orig> --out ... --vectors-out ...` | exe identity verified; `probe_summary {'MATCH': 197}`; `cpp_vs_exe_summary {'MATCH': 193} vectors 198`; **5 documented register residuals** (`add_coin_helper` early-out `rax` only), `MISMATCHES:` empty (exit 0) |
| par03 boundary audit | `python tools\parity\par03_boundary_audit.py --vectors analysis\parity\par03_boundary_vectors.json --harness ...\dg_p16_agent5_scoring_conformance.exe --out ...` | **vectors=171 checks=178 boundary=171/171 pass (0 fail), defect_probes_fixed=7/7, open=0, verdict BOUNDARY_PASS** |
| par03 independent exe audit | `python tools\parity\par03_independent_exe_audit.py --exe <orig> --candidate-root . --data-dir analysis\gameplay\extracted\data --out ...` | **checks=216 passed=216 failed=0 verdict=PASS** (all 8 groups incl. rodata 31/31, source_of_truth 10/10) |
| p07 scoring validate vs original exe | `python tools\gameplay\p07_validate.py --exe <orig>` | **OVERALL PASS**: data 5/5, vectors 476/476 (units=30), dossier 30/30, constants 111/111, exe 88/88 + data_checks 14/14 |
| lifecycle probe (a23 v2) | `tools\gameplay\fix12_lifecycle_probe\run_probe.ps1 -BuildDir work\build_a43_preview -CandidateRoot . -OutJson ...` | **61 checks, 61 passed, 0 failed** (rebuilt probe exe from current tree) |
| parity python unittests | `python -X utf8 -m unittest discover -s tests\parity -p "test_*.py"` | **Ran 410 tests in 205.125 s, OK (skipped=4)**, exit 0 |

### OPEN defects still present on `e4803e4d`

1. **T27 `RestartMainGame` does not reset actor status (a1 fix missing).**
   - Independent audit: `python a1_restart_audit.py --repo . --exe <orig>` on
     `e4803e4d` -> **exit 1, 23/31 checks passed, 8 failed**: missing
     `c.player_intoxication = 0;`, `c.fam_intoxication = 0;`,
     `c.last_player_busted = false;`, `c.last_fam_busted = false;`,
     `c.overkill_excess = 0;`, `c.battle_alcohol_score = 0;` inside the
     `plan.runs_restart_main_game` body before `start_game_phase_restart`, and
     missing the regression test
     `fix12a_agent1_bust_both_restart_resets_actor_alcohol_and_bust_flags`.
   - Original exe (my disassembly `dis_restart_a43.txt`, VA `0x144df5ed0`):
     `0x144df5f05..0x144df5f5a` iterates both actor slots
     `[subsys+0xb0]/[subsys+0xb8]`, resolves status `[actor+0x340]`, executes
     `mov byte ptr [rax+0x120], 0` at `0x144df5f36` and calls
     `0x144dab010(status, 0, 0)` at `0x144df5f49`; `0x144dab025..0x144dab03d`
     sets current `+0x124` = max(0, edx) = 0, prev `+0x128` = 0, ratio
     `+0x130`, tier byte `+0x1a0`. Port code at
     `src/gameplay/main_game_session.cpp:2919-2937` only clears board glass
     state and sets `start_game_phase_restart = true`, so player/Fam
     intoxication and busted/overkill mirrors survive the draw restart into
     the next Cheer.
   - Fix available: `95606468` (a1, `agent-1/help-fix12a`) or `289db2bc` on
     helper a49 round-6 line `origin/agent-49/help-fix12` @ `e5a7726d`
     (six-line reset before `start_game_phase_finished_opening = true`).
     a1/a49 report the fix is trace-neutral for the committed pins (r15
     `84d8b725...` / `e8295db5...`, p20 `a079ce1b...` unchanged; a1 audit
     38/38 with the fix, session 72/72 on a49 line).
2. **`compile_story.py --check` fails on Windows CRLF checkout.**
   - On `e4803e4d` in the clean Windows worktree, `python -X utf8
     tools\assets\compile_story.py --check` -> **exit 1** with
     `ERROR: mismatch: analysis\gameplay\story_bundle.json (expected ...
     1292aaac... got ... 07185bc0...)` and `story_index.json` (expected
     `b90cff5c...` got `b587603b...`), both same byte length (3,475,630 /
     262,850).
   - Cause (a49 round-6 / a8): the committed pins hash the raw CRLF schema
     bytes while the repository checkout normalizes
     `event_command_schema.json` to LF; the regenerated artifacts differ only
     by schema EOL. Fix `3a820486` (`4dbe1b6f` from a8, on
     `origin/agent-49/help-fix12` @ `e5a7726d`) accepts the LF<->CRLF schema
     variant **only** when the regenerated bundle/index byte-match the
     committed pins, and still fails on real metadata drift.
   - This is a tooling/checkout gap, not a runtime game defect; it should be
     integrated so the Windows `--check` gate is green (owner report does not
     claim this check).

### Truthfully BLOCKED / not claimed

- **PS4 hardware 0/12**: no console run, capture, or packaging on this RDP;
  all PASS statements above are host/static only.
- **B_RUNTIME_CAPTURE** (no live original-game or PS4 runtime capture: a54 D1
  `RandomBool@3285` RNG stream equivalence, a54 D3 external `Start CoinFlip`
  trigger, F2 T26 double-award timing), **B_RETRY_OPTION_BYTES**,
  **B_BP_BYTECODE**, **B_SHOW_GROWTH_LEFT**, a54 D2/D4/D5/D6 residuals,
  Ending_02 `CS_EVENT_100_00` optional follow-up, ending `Delay(5.0)` /
  `WaitNext` durations remain as documented in `reports/tasks/fix12.md`.
- **P93-48/P95-19 fixed-ELF candidate**: not rebuilt for `e4803e4d` on this
  RDP (no PS4 cross toolchain/CI run here). The host sources that would feed
  the ELF pass the full p86 scoring/result/session conformance battery above
  with unchanged pinned traces; a Linux PS4 CI rebuild + PS4 console test of
  the new candidate is still required before claiming a fixed-ELF/hardware
  pass.

## Changes

Helper-only; no owner source file was modified by agent-43 in this round.

- `reports/helpers/fix12-agent-43.md`: this Round 6 report prepended (Round 5
  and Round 4 history retained below).
- `reports/evidence/fix12/agent43/r6_168120a5/`: fresh outputs from the runs
  above (`ctest.txt`, `dg_gameplay_session_tests.txt`, `dg_scoring_tests.txt`,
  `pin_audit.txt`, `r15_default.txt`, `r15_seed12345.txt`, `p20_*.txt`,
  `ref_flow_fresh.txt`, `p16_agent5.txt`, `agent43_conformance.txt`,
  `par03_boundary.txt`, `par03_exe.{txt,json}`, `p07.txt`, `a16.txt`,
  `a49.txt`, `a28.{txt,json}`, `a52.{txt,json}`, `a53.txt`, `a6.txt`,
  `a19.{txt,json}`, `a56.txt`, `a57_event.txt`, `a57_exe.{txt,json}`,
  `f5.txt`, `a37.{txt,json}`, `a54.txt`, `script_spec.txt`, `cond.txt`,
  `dup_tests.txt`, `compile_story_check.txt`, `lifecycle_probe.{json,txt}`,
  `a9_save_load.{json,txt}`, `p20_a31.{json,txt}`, `p20_a35.txt`,
  `p20_a9.{json,txt}`, `av_cue.txt`, `unittest_parity.txt`,
  `repro_final_overkill.{cpp,txt}`, `a1_on_final.txt`, `head.txt`,
  `dis_restart_a43.txt`).
- `reports/evidence/fix12/agent43/r6_af2ddd78/`: baseline evidence collected
  earlier this session on `af2ddd78` (repro `112 vs 62`, a16 audit 26/40, a1
  audit 22/31, a28 44/45, ctest 205/205, pin audit 40/0, r15/p20 hashes)
  showing the pre-fix defects.

## Verification

Environment: `C:\dgps4-a43`, Windows RDP a43, MinGW g++ 15.2.0, CMake 4.5.0,
Ninja 1.13.2, Python 3.12.10 (capstone 5.0.7 / pefile 2024.8.26 / unicorn 2.1.4
/ pytest 9.2.0). Fresh checkout:
`C:\dgps4-a43\work\wt_a43_preview` @ `e4803e4d575538a8bf11ecc4c0193ae2850bd9c5`
(tree `091af13f91d753428a09b00cd41cfd1307001521`), built in
`C:\dgps4-a43\work\build_a43_preview`.

```powershell
# from C:\dgps4-a43\work\wt_a43_preview (final owner tree e4803e4d)
cmake --build C:\dgps4-a43\work\build_a43_preview -j 8      # -> ninja: no work to do
ctest --test-dir C:\dgps4-a43\work\build_a43_preview --output-on-failure -j 8
# -> 100% tests passed out of 206 (32.26 s, exit 0)

C:\dgps4-a43\work\build_a43_preview\bin\dg_gameplay_session_tests.exe   # 71/71
C:\dgps4-a43\work\build_a43_preview\bin\dg_scoring_tests.exe            # 19/19
C:\dgps4-a43\work\build_a43_preview\bin\dg_event_runtime_tests.exe      # 98 run, 0 failed
C:\dgps4-a43\work\build_a43_preview\bin\dg_scoring_recovered_tests.exe  # 476/476 + 19/19
C:\dgps4-a43\work\build_a43_preview\bin\dg_p87_agent43_level_state_tests.exe # 4075 checks, 0 failures

python -X utf8 tools\parity\fix12_pin_consistency_audit.py --repo-root . --build-dir C:\dgps4-a43\work\build_a43_preview
# -> verdict=PASS; pins: 54 checked, 0 stale/missing; 3 artifacts OK; 10 advisory legacy

C:\dgps4-a43\work\build_a43_preview\bin\dg_gameplay_session_trace.exe full_round
# -> entries=598 ticks=153 hash=84d8b725fc947348
C:\dgps4-a43\work\build_a43_preview\bin\dg_gameplay_session_trace.exe full_round --seed 12345
# -> entries=598 ticks=153 hash=e8295db5d337a882

C:\dgps4-a43\work\build_a43_preview\bin\dg_playthrough.exe --repo-root . --out ... --trace ... --summary ...
# -> x2 identical: ok=1 records=770 body_records=768 final_tick=2795 final_screen=load
#    sha256=a079ce1b51189c0b977fe4e5133f6faf527a3a66a65227db30c38b8b19928f77 bytes=106429
python -X utf8 tools\parity\p20_trace_tool.py validate --trace ...
python -X utf8 tools\parity\p20_trace_tool.py check-golden --trace ... --golden analysis\parity\p20_trace_golden.json
python -X utf8 tools\parity\p20_trace_tool.py determinism --trace A --trace B --trace analysis\parity\p20_full_playthrough.trace.jsonl
# -> PASS; golden PASS; determinism runs=3 identical=true
python -X utf8 tools\parity\p20_agent47_scoring_flow_audit.py --trace ... --json-out ...
# -> RESULT: PASS (p86 scoring/result transitions conform)
python -X utf8 tools\parity\p20_agent21_reference_flow\run_reference_flow.py --repo-root . --build-dir C:\dgps4-a43\work\build_a43_preview --output ... --evidence ...
# -> records=818 bytes=146463 sha256=e11f4bbe267915424eb89d1c14a4680f7038263a9c75ea1d4ee381728bae0219 runs=2 deterministic=true checks=63 passed
python -X utf8 tools\parity\p20_agent31_acceptance.py run --runner-cmd '<json argv>' --runs 2 --out ...
# -> PASS; traces identical=True sha256 a079ce1b...
python -X utf8 tools\qa\p20_agent35_acceptance_audit.py --repo-root . --binary ... --out ... --json  # verdict PASS
python -X utf8 tools\parity\p20_agent9_host_integration_check.py --repo . --playthrough-exe ... --boot-harness-exe ...\dg_boot_harness_cli.exe --build-dir ... --work-dir ... --out ...
# -> PASS checks=10 failed=[] skipped=[] gaps=[]

python -X utf8 tools\gameplay\p16_agent5_scoring_conformance.py --harness ...\dg_p16_agent5_scoring_conformance.exe --extra-vectors analysis\gameplay\p16_agent5_extra_vectors.json
# -> [compare:p07_476] PASS 476/476; [compare:extra] PASS 72/72; [result] PASS
python -X utf8 tools\parity\fix12_agent43_cpp_exe_scoring_conformance.py --probe-results reports\evidence\fix12\agent43\cpp_probe43_results.json --harness ...\dg_p16_agent5_scoring_conformance.exe --exe <orig> --out ... --vectors-out ...
# -> probe_summary {'MATCH': 197}; cpp_vs_exe_summary {'MATCH': 193} vectors 198; register_residuals 5; MISMATCHES: (empty)
python -X utf8 tools\parity\par03_boundary_audit.py --vectors analysis\parity\par03_boundary_vectors.json --harness ...\dg_p16_agent5_scoring_conformance.exe --out ...
# -> vectors=171 checks=178 boundary=171/171 pass (0 fail) defect_probes_fixed=7/7 open=0 verdict=BOUNDARY_PASS
python -X utf8 tools\parity\par03_independent_exe_audit.py --exe <orig> --candidate-root . --data-dir analysis\gameplay\extracted\data --out ...
# -> checks=216 passed=216 failed=0 verdict=PASS
python -X utf8 tools\gameplay\p07_validate.py --exe <orig>
# -> data 5/5; vectors 476/476; dossier 30/30; constants 111/111; exe 88/88 + data 14/14; OVERALL PASS

python -X utf8 tools\gameplay\fix12a_agent16_overkill_busted_audit.py --repo . --exe <orig> --json      # 40/40 passed
python -X utf8 tools\gameplay\fix12a_agent28_abort_callback_audit.py --json ...                         # 45/45 passed
python -X utf8 tools\parity\fix12_agent49_retry_branch_progress_audit.py --repo-root . --exe <orig>      # 72/72 PASS
python -X utf8 tools\parity\fix12_agent53_f2_markfamwon_polarity_audit.py --repo . --exe <orig>          # 36/36 PASS
python -X utf8 tools\parity\fix12_agent6_coin_flow_order_audit.py --repo . --quiet                      # 93/93 PASS
python -X utf8 tools\parity\fix12a_agent19_result_command_audit.py --repo .                             # 7 checks, 0 mismatches
python -X utf8 tools\gameplay\fix12a_agent56_restart_audit.py --exe <orig> --repo .                      # 26/26 PASS
python -X utf8 tools\parity\fix12_agent57_event_id_audit.py                                             # 7/7 PASS
python -X utf8 tools\parity\fix12_agent57_overkill_branch_audit.py                                       # 17/17 PASS
python -X utf8 tools\parity\fix12_agent57_overkill_exe_audit.py --exe <orig> --json-out ...              # 8/8 PASS
python -X utf8 tools\gameplay\fix12_f5_evidence_audit.py --repo-root .                                   # 154/154 PASS
python -X utf8 tools\parity\fix12_agent37_growth_widget_audit.py --repo-root . --exe <orig> --out ...    # 59/59 PASS
python -X utf8 tools\gameplay\fix12_script_command_spec.py --repo . --exe <orig>                         # 81 script + 7 exe PASS
python -X utf8 tools\parity\fix12_condition_default_probe.py --repo . --exe <orig>                       # 11 offline + 7 exe PASS
python -X utf8 tools\gameplay\check_duplicate_dg_tests.py                                                # 144 files/466 tests/0 dup PASS
python -X utf8 tools\parity\p20_build_av_cue_table.py --repo . --check                                   # OK 5c38fa85... 25213 B
python -X utf8 tools\parity\fix12_agent9_save_load_f2_f7_audit.py --repo-root . --build-dir ... --work-dir ... --out ... # 26/26
powershell -File tools\gameplay\fix12_lifecycle_probe\run_probe.ps1 -BuildDir ... -CandidateRoot . -OutJson ... # 61/61

# --- OPEN findings reproduced on e4803e4d ---
python -X utf8 C:\dgps4-a43\work\a43_tmp\a1_restart_audit.py --repo . --exe <orig>
# -> exit 1; Summary: 23/31 checks passed, 8 failed (6 actor-status resets + regression test + placement)
python -X utf8 tools\assets\compile_story.py --check
# -> exit 1; ERROR: mismatch story_bundle.json / story_index.json (schema LF vs CRLF pin)
```

## Handoff / Next steps

- **Owner a20 (required before final closure):**
  1. Integrate the T27 actor-status reset: cherry-pick `95606468`
     (`agent-1/help-fix12a`) or `289db2bc` from
     `origin/agent-49/help-fix12` @ `e5a7726d` into `agent-20/fix12`. It adds
     six mirror resets inside `BustBothState`'s `runs_restart_main_game`
     block plus regression test
     `fix12a_agent1_bust_both_restart_resets_actor_alcohol_and_bust_flags`;
     a1/a49 report trace pins unchanged, a1 audit becomes 38/38.
  2. Integrate the `compile_story.py --check` LF<->CRLF schema-equivalent
     check (`3a820486`, from a8 `4dbe1b6f`, also on `e5a7726d`), or document
     that Windows checkouts must run with LF schema; re-run `python -X utf8
     tools\assets\compile_story.py --check` (expect exit 0).
  3. Rebuild; re-run `ctest` (expect 206/206 or +1 if a new test binary),
     `dg_gameplay_session_tests` (expect 72/72), pin audit (expect 54/0 or 55+
     with new pins if a49 registers any), a1 audit (expect 38/38), r15
     `84d8b725...`, p20 `a079ce1b...`, ref-flow `e11f4bbe...`, par03/p16/p07.
     Then `fleet-board.py validate fix12 --agent 20` / `done fix12 --agent 20`.
- **Integrator:** after those two commits, `agent-20/fix12` can be merged (no
  pin refresh expected; re-run `fix12_pin_consistency_audit.py` on the merged
  tree). Remain honest on PS4 hardware 0/12 and P93-48/P95-19 fixed-ELF
  candidate rebuild + console run.
- **Continuation:** no helper branch conflict; this report/evidence is
  appended on top of earlier Round 5 material.

---

## Round 5 (history) - independent verification of owner candidate `c73d1677`


**Verification target:** `origin/agent-20/fix12` @ `c73d1677c4c6c4899ca7c4a5e1b8a4956802057c` ("integrate base a57 R3 F3/F4 F5 F7 + F1/F2 union (a50/a30 polarity+gates, out_coin_ui sink); build OK"), fetched into a fresh detached worktree `work/wt_a43_verify` and freshly built in `work/build_a43` (CMake + Ninja + `C:/mingw64/bin/g++.exe`, Release, `-DDG_BUILD_TESTS=ON`, 135/135 steps). Original exe identity verified at each step: `sha256 9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, size `151393064`, image base `0x140000000`. Owner head did not move during the verification window (checked repeatedly with `git ls-remote origin refs/heads/agent-20/fix12`). Round 4 material below is retained as history.

### Summary

**Verdict: NOT READY TO FINALIZE.** On `c73d1677`, F1/F2 polarity/result flow and the a60 F7 Ending_01 flow are present and behave as recovered, and the independent exe/spec/cooked-data audits pass (216/216, 81/81+7/7, 11/11+7/7, p07 OVERALL PASS). But the candidate is missing the already-delivered fix03/par03 slice (`origin/agent-15/help-fix12 @ 68d3eaf5`): its shipped C++ scoring adapter differs from the Unicorn-emulated original exe on **45 of 198 probe evaluations** and **7/7 par03 defect probes remain open**. Its committed runtime pins/goldens are also stale (6/201 ctest failures, all on deterministic new outputs `597 entries / 153 ticks / d4693f732f73531a` and p20 `769 records / 767 body / a419bbc5...` still asserted as `576/32/3a80607ffc002bcb` and `748/746/b4422c30...`). Additional helper slices are still absent from `c73d1677`: a50 `fd87de64` (WB_GameOver On Retry/On Title in Ending_01/Ending_02), Ending_02 script `CS_EVENT_100_00` + `growth_screen=true` handling per `scoring_data.inc:1306`, a34 trace ordering, a26 decoded HideCoinUI x2 / `CS_EVENT_110_00` FamOverkill gating, a33/a12/a37/a41/a11/a53/a44/a6/a27/a48/a49/a5. This report verifies `c73d1677` specifically; a newer owner final head was not available at verification time.

### Findings (round 5)

1. **Original-exe `MarkFamWon` polarity freshly confirmed (disassembly, not just Kismet).** `0x144e0d530` loads `rbx=[rcx+0x3d8]`, then at `0x144e0d5d2`: `cmp byte ptr [rbx+0x1b8], 0; je 0x144e0d5e8`. Nonzero (already won) falls through to `0x144e0d5db xor al,al; ret` -> **false**. Zero (first win) goes to `0x144e0d5e8`: `mov byte ptr [rbx+0x1b8], 1`, one-shot `cmp byte ptr [rdi+0x41a],0` -> set `+0x41a=1` and broadcast `+0xb0` with value `1`, then `mov al,1; ret` -> **true**. Matches a53/c0a1ebed and the F2 correction: first win -> `CS_EVENT_010_00`, repeat win -> `CS_Battle_Win`. Full disassembly captured in `reports/evidence/fix12/agent43/round5_c73/markfamwon_disasm_a43.txt` (derived text, regenerated by `work/disasm_markfamwon.py 144e0d530`).
2. **F1/F2 behavior verified in fresh c73 `full_round` trace (tick 20).** `mark_fam_won|BustBartender|MarkFamWon=true fam_won=true (bHasWonAgainstFam @0x1b8)` -> `script_select|MarkFamWon=true -> CS_EVENT_010_00 (SwitchValue @4546)` -> `script|CS_EVENT_010_00 async` -> `script_command|ShowOverkillBonus` -> `AddCoinBattleWin PopCoinUI -> Delay(0.5) -> CalcVictoryCoinReward -> AddCoin` (`victory_coin base=800 coins=1600 resolved=true`) -> `add_coin amount=1600 coin=0->1600` -> `HideCoinUI` -> `HideOverkillBonus` -> `ShowLevelUp` -> `transition|BustBartender|to=ChoiseSkillItem T26 after CS_EVENT_010_00 completion`. Default (recover=false) path emits **no WB_CoinFlip** (`coin_flip_start` only appears later at tick 26 in BustPlayer's separate coin-flip). `HideCoinUI` calls the `out_coin_ui("WB_MainGame")` sink, not `hide_widget` (`src/gameplay/main_game_session.cpp` `apply_battle_result_script_commands`). F1/F2 unit tests pass.
3. **a60 F7 Ending_01 flow is present and passing** (`fix12_f7_ending_flow_decoded_script_effects_applied_once`, `r15_ending_family_flows` both OK; `dg_gameplay_session_tests` 48/50 tests, 12 failed checks all stale-pin). `run_ending_family` shows `WB_Ending_Kari`, `CS_Battle_GameOver` synchronous once, localized key `D7C4F3C04187C6B2839848BE2A35306E`, `Delay(5.0)`, `AchieveEnding`, direct `WB_GameOver` create with no `T28 GameOver` transition. **Still missing (a50 r2 / fd87de64):** the shared `WB_GameOver` On Retry/On Title handlers for Ending_01/Ending_02 (direct-created `WB_GameOver` widget clicks are unhandled in c73), and Ending_02 is still hardcoded to run `CS_Battle_GameOver` even though recovered `EndingDef.script` is `CS_EVENT_100_00` (`src/gameplay/scoring_data.inc:1306`) and `ending_presentation` logs `growth_screen=true` for ending 2 without branching on it (the c73 Ending_02 test currently asserts the old hardcoded behavior at `tests/gameplay/test_main_game_session_results.cpp:1735`).
4. **fix03/par03 missing from c73 -> concrete exe mismatches.** `git diff c73d1677 68d3eaf5 -- src/gameplay/scoring_recovered.cpp` shows c73 predates fix03 (no low-byte difficulty masking, no non-finite/overflow `effective_total_xp`, no `apply_level_row` `+0x41a`/`+0xb0`/cached-alcohol broadcasts, no `cached_alcohol` state field, `COIN_ZERO` still value 0, `calc_drink_deck_bonus` no low-byte special count).
   - `par03_boundary_audit.py --harness work/build_a43/bin/dg_p16_agent5_scoring_conformance.exe`: boundary checks 171/171 pass, **defect_probes_fixed=0/7, defect_probes_open=7** (M1 0/1, M2 0/1, M3 0/1, M5 0/3, M6 0/1; verdict `BOUNDARY_PASS_KNOWN_DEFECTS_OPEN`). Open: `B29_effective_xp_diff257_hard15` (expected 55 actual 37), `B32/B37/B40` COIN_ZERO value expected 1 actual 0, `B64_deck_special_byte256` (special_count/bonus expected 0/30 actual 1/35), `B144_apply_row6` broadcast_flag expected 1 actual 0, `B148_xp_exact_level2` event order/`cached_alcohol` expected `0x158,0xb0,0xa0,0x148` actual missing cached-alcohol + synthetic `alcohol_max_changed`.
   - Agent-43 direct C++ vs original-exe conformance against the fresh c73 harness (`fix12_agent43_cpp_exe_scoring_conformance.py`, probe results 197/197 exe-vs-model fresh, 198 harness evaluations): **148 MATCH / 45 MISMATCH** (5 non-contractual `add_coin` early-out rax residuals unchanged). By group: `effective_total_xp 14/19` (5 mismatch: posinf/neginf/nan x hard + `0x101`/`0xFFFFFF01` low-byte), `calc_level_for_xp 25/26`, `get_cumulative_xp_table 5/6`, `get_difficulty_preview 4/6`, `apply_level_row 0/11`, `add_battle_xp 0/19`, `add_coin_helper 16/19`, `set_coin_wrapper 2/4`, `calc_drink_deck_bonus 20/21`; groups that match: thunk 5/5, get_difficulty 8/8, apply_coin_gained_multiplier 16/16, get_excess_alcohol 6/6, is_fam_overkill 9/9, calc_victory_coin_reward 18/18. This is the same defect set fixed by a15 `68d3eaf5` (which round 4 measured at 193/193 MATCH, 7/7 defect probes fixed on the merged tree).
5. **Runtime pins/goldens in c73 are stale (all deterministic outputs, no nondeterminism).**
   - `ctest --test-dir work/build_a43 -j 8 --output-on-failure`: **195/201 passed, 6 failed** (`ctest_c73.txt`): `#137 gameplay.session_controller` (48/50 tests, 12 failed checks: expects 576 entries/32 ticks/`3a80607ffc002bcb`, seed-2 `4e4b5d9d06901372`; actual 597/153/`d4693f732f73531a`, seed-2 `d0bde3b8aeb579cc`), `#185 dg_ps4_runtime_real_flow_tests` (153 vs 32, 597 vs 576), `#186 dg_ps4_runtime_engine_tests` (`d4693f...` vs `3a806...`), `#190 dg_fix12_agent51_overkill_bridge_tests` (153/597/`d4693f...` vs 32/576/`3a806...`), `#199 dg_playthrough_tests` (`session_entries` 597 vs 576), `#200 dg_playthrough_cli` (expects `records=748 body_records=746`, actual `769/767 sha256=a419bbc5c4e0046e30c4cab21078041a25fc5af0b9642301750ffc682f8e8dd7`).
   - Fresh `dg_gameplay_session_trace.exe full_round` (twice): 597 entries, 153 ticks, `hash=d4693f732f73531a`, LF bytes 37533 sha256 `162868c6aa1799742baa4dbeb8f8048dc503aab3677f6fff164ceae44257bc8c`, both runs identical content (second redirection only added CRLF). Committed `analysis/gameplay/r15_full_round_trace.txt` is 576/32/`3a80607ffc002bcb`.
   - Fresh `dg_playthrough.exe --repo-root .` (twice, byte-identical 106311 B): `ok=1 records=769 body_records=767 final_tick=2795 final_screen=load sha256=a419bbc5...`; committed trace/golden are 748 records/`b4422c30...` (self-consistent but stale). `p20_agent47_scoring_flow_audit.py` on fresh trace: **77/79**, fails `session.entries expected 589 got 597` and `session.trace_hash expected '571eb369dfbe3c52' got 'd4693f732f73531a'` (tool pins are stale vs c73, from a57).
6. **Independent exe/spec/data audits do pass on c73:** `par03_independent_exe_audit.py` 216/216 PASS (candidate_metadata 17/17, cooked_data 93/93, defect_anchor 4/4, exe_identity 5/5, fresh_data_hash 24/24, instruction_anchor 32/32, rodata 31/31, source_of_truth 10/10); `fix12_script_command_spec.py` 81/81 script + 7/7 exe checks PASS (spec canonical sha256 `9aeead55b88c626f33c6e59b1e382f674469ee595e47ebed338554c2ca670dc3`, json sha256 `c8fca01ea3700adcdd0fce3654a292f392524a62d7c49844ae10a0364b96cf97`); `fix12_condition_default_probe.py` 11/11 offline + 7/7 exe checks PASS (probe canonical sha256 `4fc6828c3d9d18619e6ead4e68ff7af77f9abe50a0816fea8645dab7a75aed44`); `p07_validate.py --exe` OVERALL PASS (data 5/5, vectors 414/414, dossier 30/30 resolved 18/partial 12/blocked 0, constants 111/111, exe 88/88 fingerprints + 14/14 data checks). These validate the recovered reference/evidence layer, not the candidate's uncorrected scoring adapter.
7. **Still-open helper slices/residuals outside c73 (not fixed by this round):** a15 `68d3eaf5` or newer `6775a737` fix03/par03; a50 `fd87de64`; a34 abort/fail ordering (`script_completed` row printed before decoded `script_command` rows, visible at c73 trace lines 362-364); a26 decoded `CS_EVENT_010_00` has `HideCoinUI` twice (@20 and @41) vs flat plan once, and decoded `CS_EVENT_110_00` gates `AddCoinBattleWin`/`ShowOverkillBonus` inside the FamOverkill branch while the port marks them unconditional; a33 BustPlayer T25 true-branch board mutation; a12 TiltBoard (declared in scripts, not modeled); a37 ShowGrowthScreen/ShowLevelUp wiring; a41/a11/a53 ending selection/scheduling/effects; a44 F5 initial status rows; a6 retry/save; a27 SuggestChangeRules; a48 LP `ab00b798`; a49 R4 `492fcb4c`; a5 bp_* UI `315af0b5`. Console/live-original runtime capture and the BustBartender double-award question remain BLOCKED (no console/live capture available; never marked PASS).

### Changes (round 5)

- `tools/parity/fix12_agent43_cpp_exe_scoring_conformance.py`: hardened for pre-fix03 candidate adapters - missing `cached_alcohol`/other state keys and missing `result` keys now report a concrete `<missing>` mismatch row instead of raising `KeyError` (fixed tree output unchanged).
- `tests/parity/test_fix12_agent43_cpp_exe_scoring_conformance.py`: extended `test_apply_level_row` with missing-`cached_alcohol` and add_battle_xp missing-state/result regression assertions; 11 tests OK.
- `reports/evidence/fix12/agent43/round5_c73/` (derived data only, no original game bytes): `verify_c73_summary.json` (machine-readable summary + per-file sha256), `ctest_c73.txt`, `cpp_vs_exe_conformance_c73.json`, `par03_boundary_audit_c73.json`, `par03_independent_exe_audit.json`, `p07_validate_exe_c73.txt`, `r15_trace_c73.txt`, `p20_audit_c73.json`, `script_command_spec_c73.txt`, `condition_default_probe_c73.txt`, `markfamwon_disasm_a43.txt`.
- No candidate `src/` changes by agent-43; no competing final tree built.

### Verification (round 5)

```powershell
# from C:\dgps4-a43
python bin\ps4-git.py ensure-clone
python bin\ps4-fetch.py ensure
git -C repo worktree add --detach work\wt_a43_verify c73d1677c4c6c4899ca7c4a5e1b8a4956802057c
cmake -S work\wt_a43_verify -B work\build_a43 -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe -DDG_BUILD_TESTS=ON
cmake --build work\build_a43 -j 8
ctest --test-dir work\build_a43 -j 8 --output-on-failure
work\build_a43\bin\dg_gameplay_session_trace.exe full_round        # run from work\wt_a43_verify
work\build_a43\bin\dg_playthrough.exe --repo-root . --out ..\verify_a43\p20_run1 --trace ..\verify_a43\p20_run1\trace.jsonl --summary ..\verify_a43\p20_run1\summary.json
# from C:\dgps4-a43\repo
python -X utf8 tools\parity\par03_boundary_audit.py --harness C:\dgps4-a43\work\build_a43\bin\dg_p16_agent5_scoring_conformance.exe --vectors analysis\parity\par03_boundary_vectors.json --out C:\dgps4-a43\work\verify_a43\par03_boundary_audit_c73.json
python -X utf8 tools\parity\fix12_agent43_cpp_exe_scoring_conformance.py --probe-results reports\evidence\fix12\agent43\cpp_probe43_results.json --harness C:\dgps4-a43\work\build_a43\bin\dg_p16_agent5_scoring_conformance.exe --out C:\dgps4-a43\work\verify_a43\cpp_vs_exe_conformance_c73.json --exe <original exe>
python -X utf8 tools\parity\par03_independent_exe_audit.py --exe <original exe> --candidate-root C:\dgps4-a43\work\wt_a43_verify --data-dir C:\dgps4-a43\work\wt_a43_verify\analysis\gameplay\extracted\data --out C:\dgps4-a43\work\verify_a43\par03_independent_exe_audit.json
python -X utf8 repo\tools\parity\fix12_script_command_spec.py --repo work\wt_a43_verify --exe <original exe> --json-out work\verify_a43\script_command_spec.json
python -X utf8 repo\tools\parity\fix12_condition_default_probe.py --repo work\wt_a43_verify --exe <original exe>
python -X utf8 work\disasm_markfamwon.py 144e0d530
```

Observed key outputs: build 135/135 steps; ctest `195/201` passed, 6 failed (stale pins); `par03_boundary_audit` summary `boundary_passed 171/171, defect_probes_fixed 0/7, defect_probes_open 7`; C++ vs exe `{'MATCH': 148, 'MISMATCH': 45} vectors 198`; independent audit 216/216 PASS; script spec `PASS: 81 script checks, 7 exe checks`; condition probe `PASS: 11/11 offline checks, 7/7 exe checks`; p07 `OVERALL PASS`; full_round `597 entries, ticks=153, hash=d4693f732f73531a`; p20 two runs `records=769 sha256=a419bbc5c4e0046e30c4cab21078041a25fc5af0b9642301750ffc682f8e8dd7`; p20 audit `77/79`; `dg_gameplay_session_tests` `48/50 tests passed, 12 failed checks` (all stale pins); MarkFamWon disassembly shows `[rbx+0x1b8]` nonzero -> `xor al,al; ret`, zero -> set flag/broadcast -> `mov al,1; ret`.

### Handoff / Next steps (round 5)

- Owner agent-20: merge `origin/agent-15/help-fix12 @ 68d3eaf5` (or newer `6775a737`) for fix03/par03, plus a50 `fd87de64`; regenerate runtime trace pins/goldens once the merge set is final (never hand-edit): `analysis/gameplay/r15_full_round_trace.txt`, `analysis/parity/p20_full_playthrough.trace.jsonl` + `p20_trace_golden.json`, test pins in `test_story_script_runner.cpp`/`test_main_game_session_scenario.cpp`/`test_runtime_real_flow.cpp`/`test_fix12_agent51_overkill_bridge.cpp`/`test_runtime_engine.cpp`/`test_playthrough.cpp`, and `tools/parity/p20_agent47_scoring_flow_audit.py` expected 589/`571eb369dfbe3c52`. Be aware that once fix03 lands the trace may change again (low-byte/non-finite fixes do not alter full_round inputs, but merged F5/F7/ending/settings branches may).
- Then include the remaining slices listed in Finding 7 (a34 ordering, a26 script fidelity, a33/a12/a37/a41/a11/a53/a44/a6/a27/a48/a49/a5) or record explicit blockers; re-run ctest to 201/201 and the exe conformance tool to 0 mismatches.
- Ping agent-43 with the final owner SHA; I will rebuild that exact commit and re-run the full suite + independent exe audits for a final verification report.
- BLOCKED and unchanged: PS4 console evidence, live-original runtime capture for BustBartender double-award, and any claim of final release readiness until owner final head passes exe conformance and ctest 201/201.

---

## Round 4 (history) — direct shipped-C++ scoring conformance

## Summary

Helper slice for `fix12` (par03/p86 scoring/result/session conformance re-check, agent-43 rows P93-48 / P95-19). Local helper branch `agent-43/help-fix12` merges `origin/agent-2/help-fix12 @ cebc9b0f` and `origin/agent-15/help-fix12 @ 68d3eaf5` into merge commit `cce93f0e` (15 conflicts resolved; 11 files taken `--ours` from a2's newer pins, 3 docs `--ours`), plus one self-contained helper commit on top.

The missing verification link was a **direct comparison between the shipped C++ scoring adapter and the original Shipping exe**:

- Existing chain 1: `reports/evidence/fix03/par03_probe43_fix03b.py` emulates original exe functions in Unicorn and compares them to the Python model (`tools/gameplay/p07_scoring_model.py`) -> 197/197 MATCH.
- Existing chain 2: `tools/gameplay/p16_agent5_scoring_conformance.py` compares the C++ adapter (`src/gameplay/scoring_vector_runner.cpp` + `scoring_recovered.cpp`) to the Python model on 476 committed vectors.
- Nobody had fed the exe-emulated inputs through the real C++ runner and compared C++ output directly to the exe. This helper closes that gap: **193/193 dynamic exe-emulated cases MATCH the shipped C++ adapter (198 harness vector evaluations, 0 mismatches)**, with 5 explicitly recorded non-contractual `rax` register residuals on the `add_coin` early-out path.

## Findings

1. **Direct C++ vs exe conformance: 193/193 MATCH across all 15 dynamic probe groups (188 direct cases + 5 composed `effective_total_xp_thunk_0x144e0ad70` cases = 198 C++ harness runs).**
   - Probe exe identity: `sha256 9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, size `151393064`, image_base `0x140000000` (matches the pinned identity check in `p07_validate.py --exe`).
   - Fresh Unicorn run of `reports/evidence/fix12/agent43/cpp_probe43.py` (by agent-43; adapted from a15's `par03_probe43_fix03b.py`, adds C++-runner-schema inputs `runner`/`cin` per case): `SUMMARY {'MATCH': 197} total 197` (exe vs Python model), same as a15.
   - Per-group C++ vs exe results (`cpp_vs_exe_conformance.json`):
     `effective_total_xp 19/19`, `effective_total_xp_thunk_0x144e0ad70 5/5`, `get_difficulty 8/8`, `calc_level_for_xp 26/26`, `get_cumulative_xp_table 6/6`, `get_difficulty_preview 6/6`, `apply_level_row 11/11`, `add_battle_xp 19/19`, `apply_coin_gained_multiplier 16/16`, `get_excess_alcohol 6/6`, `is_fam_overkill 9/9`, `calc_victory_coin_reward 18/18`, `add_coin_helper 19/19`, `set_coin_wrapper 4/4`, `calc_drink_deck_bonus 21/21`.
   - The 4 remaining probe cases are static checks (exe SHA256/size/image_base, shipping demo flag bytes `32c0c3`, default modifier float `1.0f`, call-site bytes `ff15b3a9ae01`) that have no C++ runner entry point; they are reported as `probe_static_not_cpp_runner=4`, not counted as MATCH.
2. **5 documented `add_coin` early-out register residuals (visible in evidence, not hidden):**
   - `old0_neg5_noop` (edx=-5), `old0_to_neg10_noop_return` (edx=-10), `old0_to_intmin_noop_return` (edx=-2147483648), `old0_cap100_to_neg5_noop_return` (edx=-5, cap 100), `old0_neg_cap100_to_5_noop_return` (edx=5, cap -100) — exe `rax` on the early non-negative-clamp return is the pre-clamp `min(cap, target)` value (-5, -10, -2147483648, -5, -100 respectively); C++ returns the final clamped coin `0`.
   - Coin state, broadcast flag and event sequence are **identical** in all 5 cases (no-op: coin 0, flag 0, empty sequence). a15's probe already listed these 5 names in `return_value_mismatches`. The C++ `add_coin` return value is part of the adapter contract as "final coin"; the exe register residue is non-contractual and not used by any caller in the recovered code. They are recorded under `register_residuals` in `cpp_vs_exe_conformance.json` so they remain auditable.
3. **Normalization gotchas handled by the tool** (mapped from `src/gameplay/scoring_vector_runner.cpp` / `scoring_recovered.cpp`):
   - Non-finite rule/input floats are encoded as JSON strings `"inf"`, `"-inf"`, `"nan"` (strict JSON; the C++ parser accepts these strings, Python's default `Infinity`/`NaN` tokens are rejected).
   - Runner name alias: probe `get_cumulative_xp_table` -> C++ runner `cumulative_xp_table`.
   - `add_coin` helper takes a delta while exe helper `0x144e12820` takes target coin in `edx` -> pass `delta = edx - old_coin`.
   - C++ `add_coin` events (`coin_changed_0x40`, `COIN_EARNED`, `COIN_ZERO`, `one_shot_flag_broadcast`) normalized to exe probe sequence shape; `apply_level_row` and `add_battle_xp` compare full state + broadcast/event canonical lists; `calc_victory_coin_reward` compares C++ `reward` to exe int; `calc_drink_deck_bonus` compares `[sum_alcohol, special_count, same_alcohol_count, bonus]`.
   - The composed `effective_total_xp_thunk_0x144e0ad70` cases run `get_difficulty` first, then feed its C++ output as `difficulty` into `effective_total_xp` (2 harness passes).
4. **Merged-tree parity re-confirmation (on `cce93f0e` + helper changes, Windows MinGW Release build in `work/build_a43`):**
   - `par03_boundary_audit.py --harness ...dg_p16_agent5_scoring_conformance.exe`: `vectors=171 checks=178 boundary=171/171 pass (0 fail) defect_probes_fixed=7/7 open=0 verdict=BOUNDARY_PASS` (M1 1/1, M2 1/1, M3 1/1, M5 3/3, M6 1/1 fixed).
   - `par03_independent_exe_audit.py --exe <original> --candidate-root . --data-dir analysis\gameplay\extracted\data`: `checks=216 passed=216 failed=0 verdict=PASS` (candidate_metadata 17/17, cooked_data 93/93, defect_anchor 4/4, exe_identity 5/5, fresh_data_hash 24/24, instruction_anchor 32/32, rodata 31/31, source_of_truth 10/10).
   - `p07_validate.py --exe`: `[vectors] 476/476 PASS units=30`, `[constants] 111/111 PASS`, `[exe] 88/88 + data_checks 14/14 PASS`, `OVERALL PASS`.
   - Full ctest on merged tree: **201/201 passed** (`ctest_201.txt`), including new helper tests 136/137 and the baseline scoring tests (`gameplay.scoring`, `gameplay.scoring_recovered`, `gameplay.p16_agent5_scoring_conformance`, `gameplay.p16_agent47_scoring_facade`, `gameplay.p87_agent43_level_state_tests`). This also confirms a2's pins and a15's merge are coherent together after conflict resolution.
5. **Residuals outside this helper slice (unchanged, owned by other fix12 helpers/owner):**
   - F1/F2 in the merged tree are still a25/a2 state (F1/F2 implementation from a25 `0bec5b2a`; a53 reported F2 polarity inverted — first win should call `CS_EVENT_010_00`, repeat win `CS_Battle_Win`, `MarkFamWon 0x144e0d530` returns TRUE on newly won). Not modified here.
   - F5/F7 lifecycle gaps per a23 probe (30/36) remain open on the merged tree; F3/F4/F6 and R2-3/W1 bridge pieces exist via a2's merges.
   - BustBartender double-award and console/live-original capture remain BLOCKED (no original runtime capture in this slice); nothing here marks them PASS.

## Changes

- `tools/parity/fix12_agent43_cpp_exe_scoring_conformance.py` (new, 549 lines): deterministic tool that reads the Unicorn probe results (`cpp_probe43_results.json`), validates the pinned exe identity, emits C++ runner vectors, executes `dg_p16_agent5_scoring_conformance --vectors`, normalizes/compares per group, writes `cpp_vs_exe_conformance.json` (+ optional vectors JSON), prints summary, exits 0 only when 0 mismatches and >0 cases.
- `tests/parity/test_fix12_agent43_cpp_exe_scoring_conformance.py` (new): 11 stdlib unittest tests covering JSON sanitization of non-finite floats, bool-vs-int strict equality, event-sequence normalization (coin/level/XP), group comparisons for all 15 groups (including register-residual reporting vs strict state failure, reward/deck projections, level row broadcast canon).
- `tests/gameplay/CMakeLists.txt`: registered `parity.fix12_agent43_cpp_exe_scoring_conformance` (unit tests) and `parity.fix12_agent43_cpp_exe_scoring_e2e` (runs the tool end-to-end against the committed probe results and built harness).
- `reports/evidence/fix12/agent43/` (new; no original game bytes, derived values/hashes only):
  - `cpp_probe43.py` — fresh exe-emulation probe adapted from a15's `par03_probe43_fix03b.py` (adds `runner`/`cin` C++ inputs; writes `cpp_probe43_results.json`; inherits a15's `candidate` metadata label).
  - `cpp_probe43_results.json` + `_stdout.txt` — 197 exe-vs-Python probe cases (197/197 MATCH).
  - `cpp_vs_exe_vectors.json` — 193 harness input vectors (198 evaluations incl. 5 composed thunk stage-2 vectors).
  - `cpp_vs_exe_conformance.json` + `_stdout.txt` — direct C++ vs exe result: 193/193 MATCH, 5 register residuals, `mismatch_reasons {'probe_static_not_cpp_runner': 4}`.
  - `par03_boundary_audit.json` + `_stdout.txt` — fresh boundary audit (171/171, 7/7 defect probes fixed).
  - `par03_independent_exe_audit.json` + `_stdout.txt` — fresh independent exe audit (216/216 PASS).
  - `p07_validate_exe.txt` — fresh `p07_validate --exe` output (OVERALL PASS).
  - `ctest_201.txt` — full ctest output on the merged tree + helper tests (201/201).
- No changes to `src/gameplay/**` were required: the shipped C++ adapter already matched the exe on every contract field. No changes outside `repo/`; branch only `agent-43/help-fix12`.

## Verification

Environment: Windows RDP `C:\dgps4-a43`, Python 3.12.10, `unicorn 2.1.4` and `capstone 5.0.7` installed via pip locally (not vendored), CMake + Ninja with `C:/mingw64/bin/g++.exe` Release build in `work/build_a43`, original exe at `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`.

Commands and observed outputs (run from `C:\dgps4-a43\repo`):

```powershell
# 1. Build merged tree + tests
cmake -S repo -B work\build_a43 -G Ninja -DCMAKE_BUILD_TYPE=Release `
  -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe -DDG_BUILD_TESTS=ON
cmake --build work\build_a43 -j 8
# -> 211/211 edges built, ninja: no work to do after CMake test registration

# 2. Fresh exe-emulation probe (Unicorn emulates original exe functions)
python -X utf8 reports\evidence\fix12\agent43\cpp_probe43.py
# SUMMARY {'MATCH': 197} total 197 (all 16 groups; static 4/4)
# exe_sha256 9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082

# 3. Direct shipped-C++ vs exe conformance
python -X utf8 tools\parity\fix12_agent43_cpp_exe_scoring_conformance.py `
  --probe-results reports\evidence\fix12\agent43\cpp_probe43_results.json `
  --harness C:\dgps4-a43\work\build_a43\bin\dg_p16_agent5_scoring_conformance.exe `
  --exe C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe `
  --out reports\evidence\fix12\agent43\cpp_vs_exe_conformance.json `
  --vectors-out reports\evidence\fix12\agent43\cpp_vs_exe_vectors.json
# exit=0
# exe_check sha256=9c657b78...aa082 size=151393064
# probe_summary {'MATCH': 197}
# cpp_vs_exe_summary {'MATCH': 193} vectors 198
# register_residuals 5 (add_coin early-out rax only; state/flag/sequence equal)

# 4. Unit + e2e tests
python -X utf8 -m unittest tests.parity.test_fix12_agent43_cpp_exe_scoring_conformance -v
# Ran 11 tests ... OK
ctest --test-dir work\build_a43 -R "fix12_agent43" --output-on-failure
# 2/2 passed: parity.fix12_agent43_cpp_exe_scoring_conformance, ..._e2e

# 5. P03 audits on merged tree
python -X utf8 tools\parity\par03_boundary_audit.py `
  --harness C:\dgps4-a43\work\build_a43\bin\dg_p16_agent5_scoring_conformance.exe `
  --out reports\evidence\fix12\agent43\par03_boundary_audit.json
# vectors=171 checks=178 boundary=171/171 pass (0 fail) defect_probes_fixed=7/7 open=0 verdict=BOUNDARY_PASS

python -X utf8 tools\parity\par03_independent_exe_audit.py `
  --exe C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe `
  --candidate-root . --data-dir analysis\gameplay\extracted\data `
  --out reports\evidence\fix12\agent43\par03_independent_exe_audit.json
# checks=216 passed=216 failed=0 verdict=PASS

python -X utf8 tools\gameplay\p07_validate.py --exe
# [data] 5/5 PASS; [vectors] 476/476 PASS units=30; [dossier] 30/30 PASS;
# [constants] 111/111 PASS; [exe] 88/88 + data_checks 14/14 PASS; OVERALL PASS

# 6. Full test suite
ctest --test-dir work\build_a43 --output-on-failure -j 8
# 100% tests passed out of 201, Total Test time (real) = 19.45 sec
```

Evidence hashes (sha256 prefix, LF-normalized bytes as committed per `.gitattributes`): `cpp_probe43_results.json 01678b6bc637723e`, `cpp_vs_exe_conformance.json b501d468407ddae7`, `cpp_vs_exe_vectors.json b893fe53e4732263`, `cpp_probe43.py a508be4d247173da`; `cpp_vs_exe_conformance.json` records `probe_results_sha256 01678b6b...`, `harness_sha256 0eab89e17a38fd2cc22488461df11579322ef5923c9b722b0201307750eacf94`.

## Handoff / Next steps

- Owner (`agent-31`/integrator): merge or cherry-pick the tip commit of `agent-43/help-fix12` (on top of merge `cce93f0e` = `a2 cebc9b0f` + `a15 68d3eaf5`) or take the two new files + CMake test lines + evidence; no C++ runtime changes are needed for scoring conformance.
- Keep the two new ctest entries enabled: they give CI a direct C++ adapter vs exe-emulated-evidence gate without needing the original exe at CI time (the unit test needs only Python; the e2e test needs the built `dg_p16_agent5_scoring_conformance` target).
- Remaining fix12 work is unchanged and belongs to other helpers/owner: F1/F2 polarity per a53 (`CS_EVENT_010_00` first win vs `CS_Battle_Win` repeat), F5/F7 lifecycle gaps per a23 probe (30/36), and the BLOCKED BustBartender double-award / console-live-original capture items. Do not treat those as PASS from this helper's scoring conformance result.
- If a caller ever depends on the `add_coin` return value for negative-target no-op paths, revisit the 5 register residuals in `cpp_vs_exe_conformance.json` (`register_residuals`); current recovered callers ignore the early-out return, so no behavioral mismatch was observed.
