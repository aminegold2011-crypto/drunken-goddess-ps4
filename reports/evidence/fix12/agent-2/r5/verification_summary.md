# fix12 agent-2 round 5 evidence summary

Owner tree: `origin/agent-20/fix12` @ `af2ddd78` (content tree `5cb71c28`),
adopted as `e7997e22` on `agent-2/help-fix12`.
Branch head: `dad6dbbf` (F7 `bf01ef18`, a16 F2-busted `d7139bf0`, a49 retry
gating `dad6dbbf`).
Original exe: `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
151,393,064 B, sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`.

## Files

| File | What it proves |
|---|---|
| `ctest_af2ddd78_plus_f7.txt` | fresh Release build ctest 205/205 on af2ddd78 + F7 |
| `runtime_engine_tests_af2ddd78_plus_f7.txt` | F7 per-launch endings: second launch=0, third launch=0, PASS |
| `pin_audit_af2ddd78_plus_f7.txt` | pin audit PASS 40/40, r15 598/153/84d8b725fc947348, seed12345 e8295db5d337a882, p20 770/768/106429/a079ce1b... |
| `par03_boundary_af2ddd78_plus_f7.txt` | 171/171 vectors, 7/7 defect probes, BOUNDARY_PASS |
| `p20_validate.txt`, `p20_check_golden.txt`, `p20_determinism.txt` | p20 validate/golden PASS; 3 runs identical a079ce1b... |
| `a31_acceptance.txt` | p20 a31 acceptance run 2 runs PASS incl golden |
| `a9_host_integration.txt` | p20 a9 host integration PASS 10/10 |
| `a47_scoring_flow.txt`, `a47_scoring_flow_final.txt` | p20 scoring/result audit 79/79 PASS |
| `reference_flow.txt` | reference flow 818/146463/e11f4bbe... 63/63 PASS |
| `unittest_parity.txt` | parity unittests 407 OK (skipped=4) |
| `check_duplicate_dg_tests.txt` | duplicate DG_TEST guard (from 2d999c83) 143 files/459 tests/0 dups PASS |
| `overkill_original_exe_disasm.txt`, `dis_overkill.py` | independent capstone disasm of IsFamOverkill 0x144df26b0 (cmp byte [rdx+0x120],0; mov dl,1; test dl,dl; jne false) and CalcVictoryCoinReward call 0x144ded350 / je 0x144ded3a1 |
| `a16_overkill_busted_audit_on_af2ddd78.json` | a16 audit on af2ddd78: 26/40 (14 FAIL) |
| `a16_overkill_busted_audit_after_fix.json` | a16 audit after `d7139bf0`: 40/40 PASS |
| `a49_retry_branch_audit_on_af2ddd78.txt` | a49 audit on af2ddd78: 66/69 VERDICT FAIL |
| `a49_retry_branch_audit_after_fix.json` | a49 audit after `dad6dbbf`: 72/72 PASS |
| `a28_abort_audit_on_af2ddd78.txt` | a28 abort audit on af2ddd78: 44/45, gameover_callbacks_shared_completion FAIL (6-arg vs 5-arg check) |
| `ctest_all_fixes.txt`, `ctest_thread_flaky_rerun.txt` | final branch head ctest 205/205; flaky dg_test_thread passes alone |
| `session_all_fixes.txt` | final branch head dg_gameplay_session_tests 71/71 |
| `pin_audit_all_fixes.txt` | final branch head pin audit PASS 40/40 (pins unchanged) |
| `par03_boundary_final.txt`, `p20_validate_final.txt`, `p20_check_golden_final.txt` | final branch head par03 boundary + p20 validate/golden PASS |

Additional original-exe audit results on `af2ddd78` (logs in
`C:\dgps4-a2\work\r5\` on agent-2 RDP): a49 ending fade/dedup 22/22; par03
independent exe audit 216/216; p07 --exe OVERALL PASS (vectors 476/476, exe
88/88+14/14); script command spec 81/81+7/7; condition defaults 11/11+7/7;
p15 ending closure exe=verified; agent6 retry state probe PASS; agent6 coin
flow order 93/93; agent53 polarity 36/36; agent57 overkill branch/exe PASS;
agent19 result order 7 checks; agent52 polarity bridge 42/42; agent22 retry
options PASS; agent40 retry writers PASS.
