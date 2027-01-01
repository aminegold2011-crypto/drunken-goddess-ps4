# fix12b — helper agent-51 evidence (independent verification on owner head `40c8da8b`)

Independent evidence produced by helper agent-51 on branch
`agent-51/help-fix12b` for board task `fix12b` (owner a13).
Target verified: `origin/agent-13/fix12b` @
`40c8da8bf3f1548e02076b4cd139afc46f1b2d5f`
(`15b513af` a21 integration + `40c8da8b` F3/F4/F5 fixes, on base `c73d1677`).
The helper branch starts at `40c8da8b` and adds exactly one source change:
removal of the duplicate `fix12_f5_gameover_missing_script_runs_on_failed_shared_completion`
test definition in `tests/gameplay/test_story_script_runner.cpp` (46 lines)
that breaks the build of the committed owner head. See
`reports/helpers/fix12b-agent-51.md`.

Original-game provenance (this RDP, `C:\dgps4-cache\original`):
`PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` 151,393,064 B SHA-256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`.
Fresh `state_probe` (CUE4Parse 1.2.2.202612, net10.0) raw outputs:
9 lifecycle assets SHA-256
`c264f49a15ead9d09f1f466b89c5d71ae4a90159835b866fbcaf7bfed6c5c2ed`,
`WB_GameOver_Gauge.uasset` SHA-256
`d696a9418054827ff7844ea1a79e3f49df556eaca726d8600661dcc5bb719550`.
Fresh a23 extractor run (`extract_original_kismet_evidence.py`) produced
114,635 B SHA-256
`b6fbd56c3db9b3a9004ad55144d5b852f48427fb52652720d73775e2b282fdae`,
byte-identical to `reports/evidence/fix12/agent-23/original_kismet_lifecycle_evidence.json`
(142 pinned statements, 23 function entries, 9 assets, 0 failed).
`HASHES.sha256` lists SHA-256 and byte size of every file here.

## Files

| File | Content |
| --- | --- |
| `independent_original_checks.json` + `independent_original_check.py` | agent-51's own checker (independent of a21/a23 builders): **108/108 checks pass** covering F5 GA_MainGameState_GameOver `@108/@192/@215/@256/@279/@320/@343/@384/@407/@489/@508/@561/@603/@636`, WB_GameOver 43 offsets, WB_GameOver_Gauge entries `SkipToEnd=4088`, `Start Update=271`, `Init=182`, `Construct=15`, BustPlayer 41 offsets (`@863/@893/@943/@977/@1089/@1169/@1233/@1297/@1361/@1425/...`, `OnFailed_6F6C@349 -> K2_EndAbility@368`, `OnFailed_8DE@41` no-op, `RemainLife=GetLP @1542`, `RandomBool@3285`, `WaitDelay 2.0@3466`, etc.), decoded scripts (`cs_battle_gameover` 19 cmds with `Wait`/`WaitNext` and no growth commands; `cs_battle_lose` 19 top-level cmds/38 commands/3 conditions incl. RemainLife 2/3; `cs_event_020_00` 63 Wait/WaitNext commands). |
| `original_f3_f4_bustplayer_kismet_evidence.json` + `build_f3_f4_evidence.py` | Fresh a21-builder rerun on this RDP against the fresh raw probe: **41/41** checks. Semantically identical to the committed `reports/evidence/fix12b/agent-21/original_f3_f4_bustplayer_kismet_evidence.json` (verified by a recursive JSON diff: 0 value differences); only JSON whitespace differs (fresh 25,380 B SHA-256 `f54e103b...`, committed a21 24,934 B SHA-256 `2ac0389f...`). |
| `original_f5_kismet_evidence.json` + `build_f5_evidence.py` | Fresh a21-builder rerun: **67/67** checks (20 GameOver + 43 WB_GameOver + 4 Gauge entries). Recursive JSON diff vs committed a21 F5 evidence (42,620 B SHA-256 `69c4644b...`) shows one value difference: `a23_compact_evidence_reproduction.compact_evidence_sha256` records this RDP's fresh canonical extractor output `b6fbd56c...` instead of a21's earlier `d9a11519...`; JSON whitespace also differs (43,354 B). |
| `build_failure_duplicate_test_excerpt.txt` | Real g++ compile of `git show 40c8da8b:tests/gameplay/test_story_script_runner.cpp` with the trace target flags: `error: redefinition of 'dg::test::Registrar dg_test_registrar_fix12_f5_gameover_missing_script_runs_on_failed_shared_completion'` at line 604, previously declared at line 559 (the committed owner head does not compile). |
| `lifecycle_probe_v2_owner_head.json` | agent-23 lifecycle probe v2 (from `tools/gameplay/fix12_lifecycle_probe/`) run against the final helper build of `40c8da8b` + duplicate-test deletion: **61/61 PASS** (f5_gameover 8/8, f7_ending_01 6/6, f1_f7_bustboth_t27 11/11, f2_bustbartender_t26 18/18, f2_bustbartender_t26_fam_already_won 18/18), 31,950 B SHA-256 `69ce2103...`, byte-identical to owner's committed `reports/evidence/fix12/agent-13/lifecycle_probe_v2_fix12b.json`. |
| `f5_evidence_audit_owner_head.json` | `python -X utf8 tools/gameplay/fix12_f5_evidence_audit.py --repo-root . --json ...`: **154/154 passed** (66/66 + 49/49 + 33/33 + 6/6), SHA-256 `01952e64...`, byte-identical to owner's committed evidence. |
| `a54_bust_player_cfg_owner_head.json` | `tools/parity/fix12_agent54_bust_player_cfg.py` rerun: witnesses **27/27**, invariants **20/20**, dead `[851, 862, 3661, 3672]`, digest `791a876ce1183e4f190ce40712861956fcc84664bf997e77518295e96ca8117c`, byte-identical (100,606 B, SHA-256 `13541e09...`) to `reports/evidence/fix12/agent-54/fix12_agent54_bust_player_cfg.json`. |
| `ctest_owner_head_after_dup_fix.txt` | `ctest --test-dir work\a51_fix12b_build --output-on-failure -j 4` on final tree: **100% tests passed out of 201** (27.00 s). |
| `session_tests_owner_head_after_dup_fix.txt` | `dg_gameplay_session_tests.exe` on final tree: **53/53 tests passed, 0 failed checks** (includes the new F5 missing-script/OnFailed tests and all 4 F3/F4 BustPlayer tests). |
| `r15_full_round_trace_fresh.txt` | Fresh `dg_gameplay_session_trace.exe full_round --story-bundle analysis/gameplay/story_bundle.json` raw stdout: 37,533 B, 597 entries, 153 ticks, SHA-256 `162868c6aa1799742baa4dbeb8f8048dc503aab3677f6fff164ceae44257bc8c`, identical to committed `analysis/gameplay/r15_full_round_trace.txt`. `--seed 12345` gives hash `d0bde3b8aeb579cc`, SHA-256 `31bed1b2a89c1ed233031a3157d4bb1f371b03e001bf6e4945a8f60d306b4bcf`. |
| `p20_full_playthrough_trace_fresh.jsonl` | Fresh `dg_playthrough.exe --repo-root repo --out work\a51_p20_out --trace ... --summary ...`: ok=1 records=769 body_records=767 final_tick=2795 final_screen=load, 106,311 B SHA-256 `a419bbc5c4e0046e30c4cab21078041a25fc5af0b9642301750ffc682f8e8dd7`; `p20_trace_tool.py validate`, `check-golden`, `p20_agent47_scoring_flow_audit.py` all PASS (79/79). |
| `negative_control_main_game_reverted.txt` | Temporary revert of both `main_game_session.cpp` fix hunks on the owner tree: session tests **51/53** with 4 failed checks, exactly the 2 new missing/faulted-script tests (`trace_has script_failed` / `!trace_has script_aborted`); `fix12_f5_gameover_deferred_completion_pause_window` still passes without the completion-tick anchor (behavior-neutral under the current pump-between-steps ordering, as owner/a21 stated). |
| `negative_control_scoring_reverted_scoring_tests.txt` | Temporary revert of the a44 scoring hunk (`add_or_update(category, 0, row.value)`): `dg_scoring_tests` **17/18**, `growth_transition_initial_level_params_old_equals_new` fails 8 checks (old 0 vs 15, arrow/new visible, 2 equal rows vs 4, `StatusUpChanged` present). |
| `negative_control_scoring_reverted_session_tests.txt` | Same scoring revert: `dg_gameplay_session_tests` still 53/53 and the `full_round` trace text/hash is byte-identical (`d4693f732f73531a`): the GameOver trace `status_up_item` rows come from `main_game_session.cpp`'s own loop (`evaluate_status_up_update(row.value, row.value)`), not from `simulate_growth_transition().status_items`; the scoring fix is exercised through the scoring library / `src/scoring_ui/scoring_ui.cpp:417 bind_status_rows` and its unit test. |

## Reproduction commands (helper RDP)

```powershell
cd C:\dgps4-a51
cmake -S repo -B work\a51_fix12b_build -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe
cmake --build work\a51_fix12b_build --parallel 4
ctest --test-dir work\a51_fix12b_build --output-on-failure -j 4
.\work\a51_fix12b_build\bin\dg_gameplay_session_tests.exe
.\work\a51_fix12b_build\bin\dg_scoring_tests.exe
.\work\a51_fix12b_build\bin\dg_story_tests.exe
powershell -NoProfile -ExecutionPolicy Bypass -File repo\tools\gameplay\fix12_lifecycle_probe\run_probe.ps1 -BuildDir C:\dgps4-a51\work\a51_fix12b_build -CandidateRoot C:\dgps4-a51\repo -OutJson C:\dgps4-a51\work\a51_final_probe.json -WorkDir C:\dgps4-a51\work\a51_probe_final
```

Note: with `cmake --build` at `40c8da8b` unmodified the build stops with
`FAILED: tests/gameplay/CMakeFiles/dg_gameplay_session_tests.dir/test_story_script_runner.cpp.obj`
and the redefinition error captured in `build_failure_duplicate_test_excerpt.txt`.
All artifacts above were produced after deleting the duplicate block (the only
helper change to the owner tree).
